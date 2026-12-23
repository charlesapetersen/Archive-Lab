import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import weekly_vllm as W


def make_pack(colab, queue, name, key="ovisocr3", adapter="vllm", extra_pip=None):
    pack = colab / "packs" / name
    (pack / "images").mkdir(parents=True)
    (pack / "colab_support").mkdir()
    (pack / "images/a.jpg").write_bytes(b"x")
    (pack / "ext_manifest.jsonl").write_text('{"id": "a", "image": "images/a.jpg"}\n')
    (pack / "pack-type.json").write_text(json.dumps({"pack_type": "vllm-ocr-ext", "extra_pip": extra_pip}))
    (pack / "candidates.json").write_text(json.dumps([{"key": key, "adapter": adapter}]))
    (pack / "colab-pack.json").write_text('{"source": "a Mac path"}')
    (queue / (name + ".json")).write_text(json.dumps(
        {"id": "job-" + name, "item": W.ITEM, "argv": ["python3", "cli.py", "run", name, "--gpu", "T4"]}))


class Bundle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.colab, self.queue = self.tmp / "colab", self.tmp / "q/queue"
        self.queue.mkdir(parents=True)
        make_pack(self.colab, self.queue, "ov")
        make_pack(self.colab, self.queue, "lo", key="lightonocr3-4b")
        make_pack(self.colab, self.queue, "paddle", key="paddleocr-vl")
        make_pack(self.colab, self.queue, "qari", adapter="transformers")
        make_pack(self.colab, self.queue, "pip", extra_pip=["x"])
        self.bundle = self.tmp / "bundle"
        W.build(self.bundle, self.colab, self.queue)

    def submit(self, *args):
        return subprocess.run(
            ["bash", str(self.bundle / "support/sherlock/weekly-vllm/submit.sh"), str(self.bundle), *args],
            capture_output=True, text=True, env=dict(os.environ, ARCHIVE_UNATTENDED="1"))

    def state(self, folder, state):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "run_status.json").write_text(json.dumps({"state": state}))

    def test_build_takes_only_vllm_packs_and_no_colab_metadata(self):
        packs = json.loads((self.bundle / "bundle.json").read_text())["packs"]
        self.assertEqual([(p["pack"], p["group"]) for p in packs], [("lo", "lighton"), ("ov", "ovis")])
        self.assertFalse((self.bundle / "packs/ov/colab-pack.json").exists())
        self.assertTrue((self.bundle / "support/sherlock/weekly-vllm/run_pack_remote.py").is_file())

    def test_dry_run_prints_three_jobs(self):
        p = self.submit("--dry-run")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr.count("sbatch"), 3)

    def test_unattended_submit_is_refused(self):
        self.assertEqual(self.submit().returncode, 2)

    def test_run_skips_completed_and_listed_and_goes_past_a_failure(self):
        make_pack(self.colab, self.queue, "ov2")
        make_pack(self.colab, self.queue, "ov3")
        bundle = self.tmp / "b2"
        W.build(bundle, self.colab, self.queue)
        root, res, seen = self.tmp / "root", self.tmp / "res", []
        (bundle / "skip.txt").write_text("ov3\n")

        def runner(pack, out):
            seen.append(pack.name)
            if pack.name == "ov":
                raise RuntimeError("boom")
            self.state(out, "COMPLETED")

        self.assertEqual(W.run_group(bundle, root, res, "ovis", runner), 1)
        self.assertEqual(seen, ["ov", "ov2"])
        self.assertTrue((res / "results/ov2/run_status.json").is_file())
        seen.clear()
        W.run_group(bundle, root, res, "ovis", runner)
        self.assertEqual(seen, ["ov"])

    def test_importing_colab_runner_keeps_the_jobs_model_cache(self):
        code = ("import os, sys, weekly_vllm as W; os.environ['HF_HOME']='/mine'; os.environ.pop('XDG_CACHE_HOME', None);"
                "W.HERE = W.HERE.parents[1] / 'colab'; W.colab_runner('/r');"
                "print(os.environ['HF_HOME'], 'XDG_CACHE_HOME' in os.environ, os.environ['RUNNERS_ROOT'])")
        p = subprocess.run(["python3", "-c", code], capture_output=True, text=True, cwd=str(W.HERE))
        self.assertEqual(p.stdout.split(), ["/mine", "False", "/r"], p.stderr)

    def test_presubmit_skips_finished(self):
        self.state(self.colab / "results/ov", "COMPLETED")
        W.presubmit(self.bundle, self.colab, self.queue)
        self.assertEqual((self.bundle / "skip.txt").read_text(), "ov\n")

    def test_import_moves_partial_aside(self):
        self.state(self.bundle / "results/ov", "COMPLETED")
        self.state(self.colab / "results/ov", "RUNNING")
        W.import_results(self.bundle, self.colab)
        self.assertEqual(W.run_state(self.colab / "results/ov"), "COMPLETED")
        self.assertEqual(W.run_state(self.colab / "results/ov.colab-partial"), "RUNNING")


if __name__ == "__main__":
    unittest.main()
