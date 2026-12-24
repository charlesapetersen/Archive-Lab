import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import ovis_max_pixels_probe as P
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


class Probe(unittest.TestCase):
    def test_draw_cycles_strata_before_reusing_one(self):
        pages = [
            dict(stratum="B", sha256="4", id="b2"),
            dict(stratum="A", sha256="2", id="a2"),
            dict(stratum="A", sha256="1", id="a1"),
            dict(stratum="B", sha256="3", id="b1"),
        ]
        self.assertEqual([p["id"] for p in P.round_robin(pages, 3)], ["a1", "b1", "a2"])

    def test_summary_bootstraps_paired_differences_and_keeps_errors(self):
        pairs = [("error", "ok", 0.0, 0.75, None, 8), ("ok", "cap", 1.0, 0.75, 10, 7)]
        summary = P.summarize(pairs, lambda deltas: [min(deltas), max(deltas)])
        self.assertEqual(summary["baseline_counts"], {"error": 1, "ok": 1})
        self.assertEqual(summary["limited_counts"], {"ok": 1, "cap": 1})
        self.assertEqual(summary["delta_nes"], 0.25)
        self.assertEqual(summary["delta_ci95"], [-0.25, 0.75])
        self.assertEqual(summary["median_prompt_token_delta"], -3)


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

    def test_adds_an_explicit_probe_without_a_colab_job(self):
        make_pack(self.colab, self.queue, "probe")
        (self.queue / "probe.json").unlink()
        probe = self.colab / "packs/probe"
        bundle = self.tmp / "with-probe"
        W.main(["build", str(bundle), "--colab", str(self.colab), "--queue", str(self.queue),
                "--include-pack", str(probe)])
        entries = json.loads((bundle / "bundle.json").read_text())["packs"]
        self.assertIn({"pack": "probe", "job": None, "group": "ovis", "pages": 1, "keys": ["ovisocr3"]},
                      entries)
        self.assertEqual((bundle / "packs/probe/images/a.jpg").read_bytes(), b"x")

    def test_rejects_duplicate_or_ineligible_explicit_packs(self):
        for name in ("ov", "paddle", "does-not-exist"):
            with self.subTest(name=name), self.assertRaises(SystemExit):
                W.build(self.tmp / "rejected", self.colab, self.queue, [self.colab / "packs" / name])
        self.assertFalse((self.tmp / "rejected").exists())

    def test_dry_run_prints_three_jobs(self):
        p = self.submit("--dry-run")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr.count("sbatch"), 3)

    def test_group_with_no_pack_gets_no_gpu_job(self):
        only = self.tmp / "only"
        (only / "q/queue").mkdir(parents=True)
        make_pack(only / "colab", only / "q/queue", "ov")
        self.bundle = only / "bundle"
        W.build(self.bundle, only / "colab", only / "q/queue")
        p = self.submit("--dry-run")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr.count("sbatch"), 2)
        self.assertIn("weekly-ovis", p.stderr)
        self.assertNotIn("weekly-lighton", p.stderr)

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

    def test_rerun_sets_the_failed_record_aside_and_reads_without_the_gate(self):
        root, res = self.tmp / "root", self.tmp / "res"
        for folder in (root / "results/ov", res / "results/ov", root / "results/lo"):
            self.state(folder, "FAILED")
        made = []

        def prepare_one(pack, ext, r):
            made.append((pack.parent.name, json.loads((pack / "candidates.json").read_text())[0].get("pilot_min_ok")))
            return True

        self.assertEqual(W.rerun_prepare(self.bundle, root, res, ["ov:no-gate", "lo"], prepare_one), 0)
        self.assertEqual(made, [("rerun-packs", 0), ("packs", None)])
        self.assertEqual(W.run_state(root / "failed/ov"), "FAILED")
        self.assertEqual(W.run_state(res / "failed/ov"), "FAILED")
        self.assertIsNone(json.loads((self.bundle / "packs/ov/candidates.json").read_text())[0].get("pilot_min_ok"))
        self.state(root / "results/ov", "FAILED")
        W.set_aside(root / "results/ov", root / "failed/ov")
        self.assertTrue((root / "failed/ov.2").is_dir())
        seen = []

        def runner(pack, out):
            seen.append(pack.parent.name)
            self.state(out, "COMPLETED")

        self.assertEqual(W.rerun(self.bundle, root, res, ["ov:no-gate", "lo"], runner), 0)
        self.assertEqual(seen, ["rerun-packs", "packs"])
        self.assertEqual(W.run_state(res / "results/ov"), "COMPLETED")

    def test_processor_patch_changes_only_the_signature_and_survives_as_the_snapshot(self):
        name, old, new = W.PROCESSOR_PATCHES["bandit-ocr"]
        snap = self.tmp / "snap"
        snap.mkdir()
        (snap / name).write_text("def __init__(self, %s, **kwargs):" % old)
        (snap / "weights.safetensors").write_bytes(b"w")
        pack, ext, root = self.tmp / "p", self.tmp / "ext", self.tmp / "root"
        pack.mkdir()
        ext.mkdir()
        (pack / "candidates.json").write_text(json.dumps([{"key": "bandit-ocr", "ref": "576c6217c9"}]))
        ran = []

        def call(cmd):
            ran.append(json.loads(Path(cmd[-2]).read_text())[0]["check_processor"])
            (ext / "bandit-ocr").mkdir(exist_ok=True)
            (ext / "bandit-ocr/prepared.json").write_text(json.dumps({"state": "ready", "snapshot": str(snap)}))
            return 0

        self.assertTrue(W.prepare_pack(pack, ext, root, check=lambda d: None, call=call))
        rec = json.loads((ext / "bandit-ocr/prepared.json").read_text())
        dest = Path(rec["snapshot"])
        self.assertEqual(ran, [False])
        self.assertIn("processor-patch", dest.name)
        self.assertEqual((dest / name).read_text(), "def __init__(self, %s, **kwargs):" % new)
        self.assertEqual((dest / "weights.safetensors").read_bytes(), b"w")
        self.assertIn(old, (snap / name).read_text())
        (snap / name).write_text("changed upstream")
        with self.assertRaises(ValueError):
            W.patch_snapshot("bandit-ocr", snap, root / "other")

    def test_rerun_script_dry_run_prints_two_jobs_and_refuses_unattended(self):
        script = str(self.bundle / "support/sherlock/weekly-vllm/rerun.sh")
        env = dict(os.environ, ARCHIVE_UNATTENDED="1")
        p = subprocess.run(["bash", script, str(self.bundle), "--dry-run", "ov:no-gate"],
                           capture_output=True, text=True, env=env)
        self.assertEqual((p.returncode, p.stderr.count("sbatch")), (0, 2), p.stderr)
        p = subprocess.run(["bash", script, str(self.bundle), "ov"], capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 2)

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
