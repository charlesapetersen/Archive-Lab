import io
import json
import os
import subprocess
import sys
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


class TestIndexShakeout(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.pack = self.tmp / "index-vllm-shakeout-20261223"
        S.stage_pack(self.pack)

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
                return Reply()
            sent.append(json.loads(req.data))
            if len(sent) == 2:
                raise OSError("boom")
            return Reply(json.dumps({"choices": [{"message": {"content": "text"}, "finish_reason": "stop"}]}).encode())

        pages = json.loads((self.pack / "shakeout.json").read_text())["pages"]
        log = self.tmp / "server.log"
        with mock.patch.dict(sys.modules, {"vllm": mock.Mock(__version__="x")}), \
                mock.patch.object(S.subprocess, "Popen", return_value=Fake()), \
                mock.patch.object(S, "stop_server"), mock.patch.object(S, "smoke_image", return_value=b"png"), \
                mock.patch("urllib.request.urlopen", urlopen):
            rec = S._run_one_model(S.CANDIDATES[0], pages, self.tmp / "out.json", log)
        self.assertEqual(rec["status"], "server_ready")
        self.assertEqual((len(sent), rec["pages_answered"]), (6, 5))
        self.assertIn("boom", rec["pages"][1]["error"])
        self.assertTrue(log.is_file())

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
