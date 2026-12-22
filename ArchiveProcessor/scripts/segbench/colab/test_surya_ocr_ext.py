#!/usr/bin/env python3
"""Unit tests for `surya_ocr_ext_run.py` and `b6-spec-surya-ethiopic.candidates.json`."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import surya_ocr_ext_run as S  # noqa: E402


class _FakePred:
    def __init__(self, text_lines):
        self.text_lines = text_lines


class TestSuryaOcrExt(unittest.TestCase):
    def test_candidates_json_valid(self) -> None:
        p = HERE.parent / "corpus" / "ext-batches" / "b6-spec-surya-ethiopic.candidates.json"
        cands = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(len(cands), 1)
        c = cands[0]
        self.assertEqual(c["key"], "surya-fidel-hhd-ethiopic")
        self.assertEqual(c["model"], "kiyam/surya-fidel-hhd-ethiopic")
        self.assertEqual(c["ref"], "8aecf271d7083c5c4011c7399707036821eb84a8")
        self.assertEqual(c["expected_sha"], c["ref"])
        self.assertEqual(c["adapter"], "surya")
        self.assertIn("surya-ocr==0.13.1", c["pip"])
        self.assertIn("transformers==4.48.3", c["pip"])

    def test_sort_and_join_lines(self) -> None:
        lines = [
            SimpleNamespace(bbox=[10, 200, 100, 220], text="second line"),
            SimpleNamespace(bbox=[50, 100, 120, 120], text="first right"),
            SimpleNamespace(bbox=[10, 100, 40, 120], text="first left"),
            SimpleNamespace(bbox=[10, 300, 100, 320], text="   "),
        ]
        raw, count = S.sort_and_join_lines(lines)
        self.assertEqual(count, 3)
        self.assertEqual(raw, "first left\nfirst right\nsecond line")

    def test_run_candidate_schema_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / "pack"
            out = root / "out"
            img_dir = pack / "images"
            img_dir.mkdir(parents=True)
            rows = []
            for idx in range(1, 5):
                img = img_dir / f"p{idx}.png"
                data = f"fake-image-{idx}".encode()
                img.write_bytes(data)
                rows.append({
                    "stratum": "N14",
                    "id": f"source__p{idx}",
                    "image": f"images/p{idx}.png",
                    "sha256": hashlib.sha256(data).hexdigest(),
                })
            (pack / "ext_manifest.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
            )
            (pack / "pilot3.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows[:3]), encoding="utf-8"
            )
            entry = {
                "key": "surya-fidel-hhd-ethiopic",
                "model": "kiyam/surya-fidel-hhd-ethiopic",
                "ref": "8aecf271d7083c5c4011c7399707036821eb84a8",
                "adapter": "surya",
                "langs": ["am"],
                "reduce": "surya-lines",
                "pilot_min_ok": 1,
            }
            calls = []

            def fake_rec(imgs, langs, det_predictor=None):
                calls.append((len(imgs), langs))
                return [_FakePred([SimpleNamespace(bbox=[0, 10, 50, 20], text="ሰላም")])]

            def factory(_entry):
                return object(), fake_rec, _entry["ref"]

            st = S.run_candidate(
                pack,
                out,
                entry,
                predictor_factory=factory,
                image_loader=lambda p: p.name,
            )
            self.assertEqual(st["state"], "COMPLETED")
            self.assertEqual(st["terminal"], 4)
            self.assertEqual(st["counts"], {"ok": 4, "error": 0})
            # Check ext_colab_score.py required keys
            self.assertEqual(st["settings"]["model"], "kiyam/surya-fidel-hhd-ethiopic")
            self.assertEqual(st["settings"]["settings"]["engine"]["max_model_len"], 1024)
            self.assertEqual(st["settings"]["settings"]["reduce"], "surya-lines")
            self.assertIn("vllm", st["settings"]["versions"])
            res_p1 = json.loads(
                (out / "ext" / entry["key"] / "results" / "ocr" / entry["key"] / "source__p1.json").read_text(encoding="utf-8")
            )
            self.assertEqual(res_p1["status"], "ok")
            self.assertEqual(res_p1["raw"], "ሰላም")
            self.assertEqual(res_p1["page_id"], "p1")
            self.assertEqual(res_p1["sha256"], rows[0]["sha256"])

            # Resume: zero new calls when re-run
            before = len(calls)
            st2 = S.run_candidate(
                pack,
                out,
                entry,
                predictor_factory=factory,
                image_loader=lambda p: p.name,
            )
            self.assertEqual(st2["state"], "COMPLETED")
            self.assertEqual(len(calls), before)

    def test_pilot_gate_fails_fast(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / "pack"
            out = root / "out"
            img_dir = pack / "images"
            img_dir.mkdir(parents=True)
            rows = []
            for idx in range(1, 5):
                img = img_dir / f"p{idx}.png"
                data = f"img-{idx}".encode()
                img.write_bytes(data)
                rows.append({
                    "stratum": "N14",
                    "page_id": f"p{idx}",
                    "image": f"images/p{idx}.png",
                    "image_sha256": hashlib.sha256(data).hexdigest(),
                })
            (pack / "ext_manifest.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            entry = {
                "key": "surya-fidel-hhd-ethiopic",
                "model": "kiyam/surya-fidel-hhd-ethiopic",
                "ref": "8aecf271d7083c5c4011c7399707036821eb84a8",
                "langs": ["am"],
                "pilot_min_ok": 1,
            }
            st = S.run_candidate(
                pack,
                out,
                entry,
                predictor_factory=lambda e: (object(), lambda imgs, langs, det_predictor=None: [_FakePred([])], e["ref"]),
                image_loader=lambda p: p.name,
            )
            self.assertEqual(st["state"], "PILOT_FAILED")
            self.assertNotIn("terminal", st)
            res_dir = out / "ext" / entry["key"] / "results" / "ocr" / entry["key"]
            self.assertEqual(list(res_dir.glob("*.json")), [])

    def test_sha_mismatch_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / "pack"
            out = root / "out"
            img_dir = pack / "images"
            img_dir.mkdir(parents=True)
            img = img_dir / "p1.png"
            img.write_bytes(b"actual-bytes")
            row = {
                "stratum": "N14",
                "id": "source__p1",
                "image": "images/p1.png",
                "sha256": "0" * 64,
            }
            (pack / "ext_manifest.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
            entry = {
                "key": "surya-fidel-hhd-ethiopic",
                "model": "kiyam/surya-fidel-hhd-ethiopic",
                "ref": "8aecf271d7083c5c4011c7399707036821eb84a8",
                "langs": ["am"],
            }
            with self.assertRaises(ValueError):
                S.run_candidate(
                    pack,
                    out,
                    entry,
                    predictor_factory=lambda e: (object(), lambda imgs, langs, det_predictor=None: [_FakePred([])], e["ref"]),
                    image_loader=lambda p: p.name,
                )


if __name__ == "__main__":
    unittest.main()
