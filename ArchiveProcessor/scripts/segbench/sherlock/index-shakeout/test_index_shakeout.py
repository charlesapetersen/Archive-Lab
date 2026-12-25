import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SHERLOCK_DIR = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(SHERLOCK_DIR) not in sys.path:
    sys.path.insert(0, str(SHERLOCK_DIR))

import batch  # noqa: E402
import shakeout as S  # noqa: E402
sys.path.insert(0, str(S.DEV_HARNESS))


class TestIndexShakeout(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.pack = self.tmp / "index-vllm-shakeout-20261223-dev"
        self.dev_root = self.tmp / "pinned"
        self.dev_root.mkdir()
        self.harness = self.tmp / "harness"
        self.harness.mkdir()
        shutil.copy2(S.DEV_HARNESS / "canonical_prompts.json", self.harness)
        dev = json.loads((S.DEV_HARNESS / "dev_manifest.json").read_text())
        for cat in dev["categories"].values():
            src = cat["sources"][0]
            sid = src["source_id"]
            payload = sid.encode()
            name = "mock.jpg"
            evidence = {
                "source_id": sid,
                "pages": [{"page_id": src["page_ids"][0],
                           "files": {name: {"sha256": S.digest(payload), "bytes": len(payload)}}}],
            }
            archive = self.dev_root / f"{sid}.tar.gz"
            with tarfile.open(archive, "w:gz") as tf:
                for member, data in (("source.json", json.dumps(evidence).encode()), (name, payload)):
                    info = tarfile.TarInfo(f"{sid}/{member}")
                    info.size = len(data)
                    tf.addfile(info, io.BytesIO(data))
            src["sha256"] = S.digest(archive.read_bytes())
        (self.harness / "dev_manifest.json").write_text(json.dumps(dev))
        S.stage_pack(self.pack, self.dev_root, self.harness)

    def submit(self, *args):
        return subprocess.run(
            ["bash", str(self.pack / "support/sherlock/index-shakeout/submit.sh"), str(self.pack), *args],
            capture_output=True,
            text=True,
            env=dict(os.environ, ARCHIVE_UNATTENDED="1"),
        )

    def test_manifest_covers_all_six_categories(self):
        data = json.loads((self.pack / "shakeout.json").read_text(encoding="utf-8"))
        self.assertEqual(data["page_count"], 6)
        cats = {p["category"] for p in data["pages"]}
        self.assertEqual(len(cats), 6)
        cat3 = [p for p in data["pages"] if p["category"] == "3_tables_ledgers"][0]
        self.assertEqual(cat3["prompt_mode"], "html_table")
        self.assertEqual(cat3["image_license"], "CC-BY-4.0")
        self.assertEqual((self.pack / cat3["image"]).read_bytes(), cat3["source_id"].encode())

    def test_tampered_image_refuses_dry_run(self):
        manifest = S.check_pack(self.pack)
        (self.pack / manifest["pages"][0]["image"]).write_bytes(b"different image")
        p = self.submit("--dry-run")
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn("sbatch", p.stderr)

    def test_tampered_source_archive_leaves_no_pack(self):
        next(self.dev_root.glob("*.tar.gz")).write_bytes(b"different archive")
        unstaged = self.tmp / "missing"
        with self.assertRaisesRegex(ValueError, "does not match its pin"):
            S.stage_pack(unstaged, self.dev_root, self.harness)
        self.assertFalse(unstaged.exists())

    def test_dry_run_emits_four_jobs(self):
        p = self.submit("--dry-run")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr.count("sbatch"), 4)
        self.assertIn("GPU_MEM:48GB", p.stderr)
        self.assertIn("GPU_MEM:80GB", p.stderr)

    def test_four_card_job_stays_on_one_node(self):
        lines = [l for l in self.submit("--dry-run").stderr.splitlines() if "-G 4" in l]
        self.assertEqual(len(lines), 1)
        self.assertIn("-N 1 ", lines[0])

    def test_skip_prepare_submits_the_gpu_jobs_alone(self):
        p = subprocess.run(["bash", str(self.pack / "support/sherlock/index-shakeout/submit.sh"), str(self.pack),
                            "--dry-run"], capture_output=True, text=True,
                           env=dict(os.environ, ARCHIVE_UNATTENDED="1", SKIP_PREPARE="1"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr.count("sbatch"), 3)
        self.assertNotIn("dependency", p.stderr)

    def test_a_ready_server_is_sent_every_page_and_its_log_is_kept(self):
        class Fake:
            pid = 0

            def poll(self):
                return None

        class Reply(io.BytesIO):
            status = 200

        sent = []

        def urlopen(req, timeout):
            if isinstance(req, str):
                return Reply(json.dumps({"data": [{"id": c["repo_id"]} for c in S.CANDIDATES]}).encode())
            sent.append(json.loads(req.data))
            if len(sent) == 2:
                raise OSError("boom")
            table = len(sent) == 3
            content = "<table><tr><td>123</td></tr></table>" if table else "text"
            return Reply(json.dumps({
                "choices": [{"message": {"content": content}, "finish_reason": "length" if table else "stop"}],
            }).encode())

        pages = json.loads((self.pack / "shakeout.json").read_text())["pages"]
        log = self.tmp / "server.log"
        with mock.patch.dict(sys.modules, {"vllm": mock.Mock(__version__="x")}), \
                mock.patch.object(S.subprocess, "Popen", return_value=Fake()), \
                mock.patch.object(S, "stop_server"), \
                mock.patch("urllib.request.urlopen", urlopen):
            rec = S._run_one_model(S.CANDIDATES[0], pages, self.tmp / "out.json", log, self.pack)
        self.assertEqual(rec["status"], "server_ready")
        self.assertEqual((len(sent), rec["pages_answered"]), (6, 5))
        self.assertIn("boom", rec["pages"][1]["error"])
        self.assertTrue(log.is_file())
        table = rec["pages"][2]
        self.assertTrue(table["has_html_table"])
        self.assertEqual(table["table_output"], "<table><tr><td>123</td></tr></table>")
        self.assertEqual(rec["pages_capped"], 1)
        self.assertEqual(table["max_tokens"], 2048)
        self.assertGreaterEqual(table["seconds"], 0)
        image_url = sent[2]["messages"][0]["content"][0]["image_url"]["url"]
        self.assertEqual(image_url, "data:image/jpeg;base64," +
                         S.base64.b64encode(pages[2]["source_id"].encode()).decode())

    def test_every_group_runs_from_the_command_line_entry_to_its_summary(self):
        class Fake:
            pid = 0

            def poll(self):
                return None

        class Reply(io.BytesIO):
            status = 200

        def urlopen(req, timeout):
            if isinstance(req, str):
                return Reply(json.dumps({"data": [{"id": c["repo_id"]} for c in S.CANDIDATES]}).encode())
            return Reply(json.dumps({
                "choices": [{"message": {"content": "text"}, "finish_reason": "stop"}]}).encode())

        root, res = self.tmp / "root", self.tmp / "res"
        for group in ("l40s-1x", "h100-1x", "h100-4x"):
            with mock.patch.dict(sys.modules, {"vllm": mock.Mock(__version__="x")}), \
                    mock.patch.object(S.subprocess, "Popen", return_value=Fake()), \
                    mock.patch.object(S, "stop_server"), \
                    mock.patch("urllib.request.urlopen", urlopen):
                self.assertEqual(S.main(["run", str(self.pack), str(root), str(res), group]), 0)
            results = json.loads((res / "shakeout" / f"summary-{group}.json").read_text())["results"]
            expected = [c["model_id"] for c in S.CANDIDATES if c["group"] == group]
            self.assertEqual([r["model_id"] for r in results], expected)
            self.assertEqual({r["pages_answered"] for r in results}, {6})
            self.assertEqual({r["status"] for r in results}, {"server_ready"})

    def test_real_submit_does_not_need_the_login_nodes_python(self):
        fake = self.tmp / "bin"
        fake.mkdir()
        for name, body in (("python3", "exit 1"), ("sbatch", "echo 123")):
            (fake / name).write_text("#!/bin/bash\n%s\n" % body)
            (fake / name).chmod(0o755)
        env = dict(os.environ, PATH="%s:%s" % (fake, os.environ["PATH"]), SCRATCH=str(self.tmp / "scratch"),
                   GROUP_HOME=str(self.tmp / "home"), USER="u")
        env.pop("ARCHIVE_UNATTENDED", None)
        env.pop("SKIP_PREPARE", None)
        p = subprocess.run(["bash", str(self.pack / "support/sherlock/index-shakeout/submit.sh"), str(self.pack)],
                           capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        jobs = self.tmp / "scratch/fs-ocr" / self.pack.name / "jobs.tsv"
        self.assertEqual(len(jobs.read_text().splitlines()), 4)

    def test_prepare_refuses_a_tampered_image_before_any_download(self):
        manifest = S.check_pack(self.pack)
        (self.pack / manifest["pages"][0]["image"]).write_bytes(b"different image")
        hub = mock.Mock()
        with mock.patch.dict(sys.modules, {"huggingface_hub": hub}):
            with self.assertRaisesRegex(ValueError, "does not match its pin"):
                S.cmd_prepare(self.pack, self.tmp / "root", ["l40s-1x"])
        hub.snapshot_download.assert_not_called()

    def test_unattended_submit_is_refused(self):
        p = self.submit()
        self.assertEqual(p.returncode, 2)

    def test_batch_check_pack_passes(self):
        man_path = SHERLOCK_DIR / "packs" / "W52.bench-index-vllm-shakeout.json"
        man = json.loads(man_path.read_text(encoding="utf-8"))
        man["dir"] = str(self.pack)
        problems = batch.check_pack(man)
        self.assertEqual(problems, [], f"batch.check_pack reported problems: {problems}")


if __name__ == "__main__":
    unittest.main()
