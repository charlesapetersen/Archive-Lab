#!/usr/bin/env python3
"""Unit tests for W52.colab-sherlock-g4-a100-fallback (g4_fallback_pack.py & corpus-phase2/submit.sh)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


def load_mod():
    spec = importlib.util.spec_from_file_location("g4_fallback_pack", HERE / "g4_fallback_pack.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def make_fixture_pack(root: Path, name: str, *, with_adapter: bool = False) -> Path:
    pack = root / name
    (pack / "images").mkdir(parents=True)
    (pack / "images" / "p001.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    cs = pack / "segbench" / "institutional-compute" / "cluster_seg.py"
    cs.parent.mkdir(parents=True)
    cs.write_text("# stub\n", encoding="utf-8")

    cand: dict = {
        "key": "cand-a",
        "model": "cand-a-model" if with_adapter else "Qwen/Qwen3.6-27B-FP8",
        "max_model_len": 32768,
        "concurrency": 8,
        "args": ["--gpu-memory-utilization", "0.90"],
    }
    if with_adapter:
        adapter_dir = pack / "adapters" / "a"
        adapter_dir.mkdir(parents=True)
        cfg = adapter_dir / "adapter_config.json"
        cfg.write_text('{"peft_version": "0.21.2"}\n', encoding="utf-8")
        cand["adapter_rel"] = "adapters/a"
        cand["base_model"] = "Qwen/Qwen3.5-2B"
        cand["base_revision"] = "15852e8c16360a2fea060d615a32b45270f8a8fc"
        cand["adapter_sha256"] = {
            "adapter_config.json": hashlib.sha256(cfg.read_bytes()).hexdigest(),
        }

    (pack / "pack-type.json").write_text(
        json.dumps({"pack_type": "vllm-seg", "tag": "W-test", "candidates": [cand]}, indent=2) + "\n",
        encoding="utf-8",
    )
    cdir = pack / "cand-a"
    cdir.mkdir(parents=True)
    (cdir / "pack.json").write_text(json.dumps({"key": "cand-a", "windows": 2}) + "\n", encoding="utf-8")
    (cdir / "windows.jsonl").write_text('{"id": 1}\n{"id": 2}\n', encoding="utf-8")
    return pack


class TestG4FallbackPack(unittest.TestCase):
    def test_build_and_verify_roundtrip(self) -> None:
        mod = load_mod()
        with tempfile.TemporaryDirectory() as tmp_s:
            tmp = Path(tmp_s)
            p1 = make_fixture_pack(tmp, "seg-scale-96win-test", with_adapter=True)
            p2 = make_fixture_pack(tmp, "seg-2c2-teacher-test", with_adapter=False)
            out = tmp / "kit"
            rc = subprocess.run(
                ["python3", str(HERE / "g4_fallback_pack.py"), "build", "--out", str(out),
                 "--pack", str(p1), "--pack", str(p2)],
                capture_output=True, text=True, check=True,
            )
            res = json.loads(rc.stdout)
            self.assertTrue(res["ok"])
            manifest = json.loads((out / "g4-fallback.json").read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["packs"]), 2)
            self.assertEqual(len(manifest["models"]), 2)
            report = mod.verify_kit_dir(out)
            self.assertTrue(report["ok"])
            self.assertEqual(report["problems"], [])

            # Tamper a tarball byte -> verify must fail.
            tar_path = out / manifest["packs"][0]["tar"]
            with tar_path.open("rb+") as f:
                f.seek(-1, os.SEEK_END)
                f.write(b"X")
            bad = mod.verify_kit_dir(out)
            self.assertFalse(bad["ok"])
            self.assertEqual(len(bad["problems"]), 1)

    def test_refuses_bad_adapter_sha_and_window_mismatch(self) -> None:
        mod = load_mod()
        with tempfile.TemporaryDirectory() as tmp_s:
            tmp = Path(tmp_s)
            p = make_fixture_pack(tmp, "bad-sha", with_adapter=True)
            (p / "adapters" / "a" / "adapter_config.json").write_text('{"peft_version": "0.99.0"}\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                mod._verify_pack(p)

            p2 = make_fixture_pack(tmp, "bad-win", with_adapter=False)
            (p2 / "cand-a" / "windows.jsonl").write_text('{"id": 1}\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "windows.jsonl has 1 rows, pack.json says 2"):
                mod._verify_pack(p2)

            p3 = make_fixture_pack(tmp, "bad-dup", with_adapter=False)
            meta = json.loads((p3 / "pack-type.json").read_text(encoding="utf-8"))
            meta["candidates"].append(dict(meta["candidates"][0]))
            (p3 / "pack-type.json").write_text(json.dumps(meta) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate candidate key"):
                mod._verify_pack(p3)

            with self.assertRaisesRegex(ValueError, "unsafe candidate key"):
                mod.safe_component("../escape", "candidate key")

    def test_submit_dry_run_with_and_without_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_s:
            tmp = Path(tmp_s)
            pack = tmp / "w49-pack"
            support = pack / "support" / "corpus-phase2"
            shutil.copytree(HERE, support)
            (pack / "code" / "institutional-compute").mkdir(parents=True)
            (pack / "code" / "institutional-compute" / "cluster_ocr.py").write_text("# stub\n", encoding="utf-8")
            (pack / "kit.json").write_text(json.dumps({
                "shards": [{"tar": "pages-000.tar", "sha256": "abc"}],
                "members": 1,
                "pages": 1,
            }) + "\n", encoding="utf-8")
            (pack / "pages-000.jsonl").write_text('{"id": 1}\n', encoding="utf-8")

            env_off = {**os.environ, "ARCHIVE_UNATTENDED": "1", "W49_SHARDS": "2", "W49_G4_FALLBACK": "0"}
            r_off = subprocess.run(["bash", str(support / "submit.sh"), str(pack), "--dry-run"],
                                   env=env_off, capture_output=True, text=True, check=True)
            self.assertNotIn("g4-fallback-stage", r_off.stderr)

            env_on = {**os.environ, "ARCHIVE_UNATTENDED": "1", "W49_SHARDS": "2", "W49_G4_FALLBACK": "1"}
            r_on = subprocess.run(["bash", str(support / "submit.sh"), str(pack), "--dry-run"],
                                  env=env_on, capture_output=True, text=True, check=True)
            self.assertIn("g4-fallback-stage", r_on.stderr)
            self.assertIn("g4-fallback-seg-scale", r_on.stderr)
            self.assertIn("g4-fallback-2c2", r_on.stderr)
            self.assertIn("g4-fallback-results", r_on.stderr)
            self.assertIn("seg-scale-96win-20261217", r_on.stderr)
            self.assertIn("seg-2c2-teacher-20261217", r_on.stderr)


if __name__ == "__main__":
    unittest.main()
