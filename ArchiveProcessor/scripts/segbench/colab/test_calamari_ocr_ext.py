#!/usr/bin/env python3
"""Unit tests for `calamari_ocr_ext_run.py` and `b6-spec-coptic-calamari.candidates.json`."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calamari_ocr_ext_run as C  # noqa: E402


class TestCalamariOcrExt(unittest.TestCase):
    def test_candidates_json_valid(self) -> None:
        p = HERE.parent / "corpus" / "ext-batches" / "b6-spec-coptic-calamari.candidates.json"
        cands = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(len(cands), 1)
        c = cands[0]
        self.assertEqual(c["key"], "coptic-all-calamari")
        self.assertEqual(c["model"], "CopticScriptorium/OCR")
        self.assertEqual(c["ref"], "05fc2691f3cf3e889b630bc63e3a5c24ced63a42")
        self.assertEqual(c["expected_sha"], c["ref"])
        self.assertEqual(len(c["files"]), 10)
        total = sum(int(f["size"]) for f in c["files"])
        self.assertLess(total, int(c["weight_limit_bytes"]))
        self.assertIn("N26", c["card"])
        self.assertIn("Overlap note", c["card"])
        self.assertIn("calamari-ocr==2.3.1", c["pip"])
        self.assertIn("tensorflow>=2.12,<2.16", c["pip"])

    def test_git_blob_sha1_and_verify(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sample.bin"
            data = b"coptic-calamari-test"
            p.write_bytes(data)
            expected = hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()
            self.assertEqual(C.git_blob_sha1_file(p), expected)
            C.verify_model_file(p, len(data), expected)
            with self.assertRaises(RuntimeError):
                C.verify_model_file(p, len(data) + 1, expected)
            with self.assertRaises(RuntimeError):
                C.verify_model_file(p, len(data), "0" * 40)

    def test_segment_single_column_lines(self) -> None:
        from PIL import Image, ImageDraw  # noqa: PLC0415

        img = Image.new("L", (320, 140), 245)
        draw = ImageDraw.Draw(img)
        for y in (20, 56, 92):
            draw.rectangle((30, y, 280, y + 14), fill=20)
        segs = C.segment_lines_projection(img, min_line_height=8)
        self.assertEqual(len(segs), 3)
        ys = [bbox[1] for bbox, _ in segs]
        self.assertEqual(ys, sorted(ys))

    def test_dark_scan_edge_does_not_glue_lines(self) -> None:
        from PIL import Image, ImageDraw  # noqa: PLC0415

        img = Image.new("L", (320, 140), 245)
        draw = ImageDraw.Draw(img)
        for y in (20, 56, 92):
            draw.rectangle((30, y, 280, y + 14), fill=20)
        draw.rectangle((308, 0, 319, 139), fill=10)
        segs = C.segment_lines_projection(img, min_line_height=8)
        self.assertEqual(len(segs), 3)
        self.assertTrue(all(bbox[2] < 308 for bbox, _ in segs))

    def test_binarize_line_upscales_and_keeps_faint_ink(self) -> None:
        from PIL import Image, ImageDraw  # noqa: PLC0415

        crop = Image.new("L", (60, 24), 245)
        ImageDraw.Draw(crop).rectangle((10, 6, 50, 18), fill=190)
        out = C.binarize_line(crop)
        self.assertEqual(out.size, (240, 96))
        self.assertEqual({v for _, v in out.getcolors()}, {0, 255})

    def test_segment_two_column_gutter(self) -> None:
        from PIL import Image, ImageDraw  # noqa: PLC0415

        img = Image.new("L", (500, 160), 250)
        draw = ImageDraw.Draw(img)
        # Left column (x: 30..210)
        for y in (24, 62, 100):
            draw.rectangle((30, y, 210, y + 14), fill=15)
        # Clear central gutter (x: 210..290)
        # Right column (x: 290..470)
        for y in (24, 62, 100):
            draw.rectangle((290, y, 470, y + 14), fill=15)
        segs = C.segment_lines_projection(img, min_line_height=8)
        self.assertEqual(len(segs), 6)
        left_xs = [bbox[0] for bbox, _ in segs[:3]]
        right_xs = [bbox[0] for bbox, _ in segs[3:]]
        self.assertTrue(all(x < 250 for x in left_xs))
        self.assertTrue(all(x > 250 for x in right_xs))

    def test_run_candidate_schema_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = Path(td) / "pack"
            out = Path(td) / "out"
            img_dir = pack / "images"
            img_dir.mkdir(parents=True)

            rows = []
            for i in range(4):
                rel = f"images/p{i}.png"
                raw_bytes = f"fake-img-{i}".encode("utf-8")
                (pack / rel).write_bytes(raw_bytes)
                rows.append(
                    {
                        "slug": f"N26-p{i:03d}",
                        "stratum": "N26",
                        "page_id": f"p{i:03d}",
                        "image": rel,
                        "image_sha256": hashlib.sha256(raw_bytes).hexdigest(),
                    }
                )
            (pack / "pages.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            (pack / "pilots.json").write_text(json.dumps(["N26-p000", "N26-p001"]), encoding="utf-8")

            entry = {
                "key": "coptic-all-calamari",
                "model": "CopticScriptorium/OCR",
                "ref": "05fc2691f3cf3e889b630bc63e3a5c24ced63a42",
                "pilot_min_ok": 1,
            }
            calls = []

            def fake_segment(im):
                return [((0, 0, 100, 20), "crop0"), ((0, 24, 100, 44), "crop1")]

            def fake_predict(crops):
                calls.append(len(crops))
                return ["ⲁⲃⲅ", "ⲇⲉⲍ"]

            rc = C.run_candidate(
                entry,
                pack,
                out,
                segment_fn=fake_segment,
                predict_fn=fake_predict,
                image_loader=lambda p: p.name,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(calls, [2, 2, 2, 2])
            status = json.loads((out / "coptic-all-calamari" / "status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["state"], "done")
            self.assertEqual(status["counts"]["ok"], 4)
            self.assertEqual(status["counts"]["pilot_passed"], 2)
            rec = json.loads((out / "coptic-all-calamari" / "N26-p000.json").read_text(encoding="utf-8"))
            self.assertEqual(rec["raw"], "ⲁⲃⲅ\nⲇⲉⲍ")
            self.assertEqual(rec["line_crops"], 2)
            self.assertEqual(rec["tokens"], 2)

            # Resume skips all already-written pages
            calls.clear()
            rc2 = C.run_candidate(
                entry,
                pack,
                out,
                segment_fn=fake_segment,
                predict_fn=fake_predict,
                image_loader=lambda p: p.name,
            )
            self.assertEqual(rc2, 0)
            self.assertEqual(calls, [])

    def test_pilot_gate_fails_on_empty_output(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = Path(td) / "pack"
            out = Path(td) / "out"
            img_dir = pack / "images"
            img_dir.mkdir(parents=True)
            rows = []
            for i in range(3):
                rel = f"images/p{i}.png"
                raw_bytes = f"img-{i}".encode("utf-8")
                (pack / rel).write_bytes(raw_bytes)
                rows.append(
                    {
                        "slug": f"N50-p{i:03d}",
                        "stratum": "N50",
                        "page_id": f"p{i:03d}",
                        "image": rel,
                        "image_sha256": hashlib.sha256(raw_bytes).hexdigest(),
                    }
                )
            (pack / "pages.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            (pack / "pilots.json").write_text(json.dumps(["N50-p000", "N50-p001"]), encoding="utf-8")
            entry = {
                "key": "coptic-all-calamari",
                "model": "CopticScriptorium/OCR",
                "ref": "05fc2691f3cf3e889b630bc63e3a5c24ced63a42",
                "pilot_min_ok": 1,
            }
            rc = C.run_candidate(
                entry,
                pack,
                out,
                segment_fn=lambda im: [],
                predict_fn=lambda crops: [],
                image_loader=lambda p: p.name,
            )
            self.assertEqual(rc, 1)
            status = json.loads((out / "coptic-all-calamari" / "status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["state"], "failed")
            self.assertEqual(status["terminal"], 1)
            # Third non-pilot page must not have been written.
            self.assertFalse((out / "coptic-all-calamari" / "N50-p002.json").exists())

    def test_run_candidate_ext_manifest_and_pilot3_schema(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pack = Path(td) / "pack"
            out = Path(td) / "out"
            img_dir = pack / "images"
            img_dir.mkdir(parents=True)

            rows = []
            for i, (st, pid) in enumerate([("N26", "coptic-scriptorium__p003"), ("N26", "coptic-scriptorium__p037"), ("N50", "vatlib-scam-clm359__0009r")]):
                rel = f"images/{pid}.png"
                raw_bytes = f"ext-img-{i}".encode("utf-8")
                (pack / rel).write_bytes(raw_bytes)
                rows.append(
                    {
                        "id": pid,
                        "image": rel,
                        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                        "stratum": st,
                    }
                )
            (pack / "ext_manifest.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            (pack / "pilot3.jsonl").write_text("\n".join(json.dumps(r) for r in rows[1:]) + "\n", encoding="utf-8")

            entry = {
                "key": "coptic-all-calamari",
                "model": "CopticScriptorium/OCR",
                "ref": "05fc2691f3cf3e889b630bc63e3a5c24ced63a42",
                "pilot_min_ok": 1,
            }
            rc = C.run_candidate(
                entry,
                pack,
                out,
                segment_fn=lambda im: [((0, 0, 100, 20), "crop0")],
                predict_fn=lambda crops: ["ⲁⲃⲅ"],
                image_loader=lambda p: p.name,
            )
            self.assertEqual(rc, 0)
            status = json.loads((out / "coptic-all-calamari" / "status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["state"], "done")
            self.assertEqual(status["counts"]["ok"], 3)
            self.assertEqual(status["counts"]["pilot_passed"], 2)
            rec = json.loads((out / "coptic-all-calamari" / "coptic-scriptorium__p037.json").read_text(encoding="utf-8"))
            self.assertEqual(rec["slug"], "coptic-scriptorium__p037")
            self.assertEqual(rec["page_id"], "coptic-scriptorium__p037")
            self.assertEqual(rec["stratum"], "N26")
            self.assertEqual(rec["raw"], "ⲁⲃⲅ")

    def test_checkpoint_upgrade_is_isolated_from_warm_cache(self) -> None:
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pack = root / "pack"
            pack.mkdir()
            rows = [
                {"id": f"p{i}", "image": f"p{i}.png", "stratum": "N26"} for i in range(2)
            ]
            (pack / "ext_manifest.jsonl").write_text(
                "\n".join(json.dumps(row) for row in rows), encoding="utf-8"
            )
            entry = {
                "key": "test",
                "model": "example/model",
                "ref": "pinned",
                "files": [{"name": name} for name in ("0.ckpt.json", "0.ckpt.h5")],
            }
            cache = root / "cache" / "test" / "pinned"
            cache.mkdir(parents=True)
            cached_metadata = cache / "0.ckpt.json"
            cached_metadata.write_text("original", encoding="utf-8")
            cached_weights = cache / "0.ckpt.h5"
            cached_weights.write_bytes(b"weights")
            # A pre-fix pack left this converted directory in the warm cache.
            (cache / "0.ckpt").mkdir()
            invocations = []

            def fake_predict(_predict_bin, checkpoints, _crops):
                (checkpoint,) = checkpoints
                metadata = checkpoint.with_suffix(".ckpt.json")
                weights = checkpoint.with_suffix(".ckpt.h5")
                invocations.append((checkpoint, metadata.read_text(encoding="utf-8")))
                if weights.exists():
                    checkpoint.mkdir()
                    weights.unlink()
                    metadata.write_text("converted", encoding="utf-8")
                return ["synthetic reply"]

            with (
                patch.dict(C.os.environ, {"CALAMARI_MODEL_DIR": str(root / "cache")}),
                patch.object(C, "ensure_calamari_venv", return_value=Path("calamari-predict")),
                patch.object(C, "predict_crops_calamari", side_effect=fake_predict),
            ):
                for attempt in range(2):
                    rc = C.run_candidate(
                        entry, pack, root / f"result-{attempt}",
                        segment_fn=lambda _: [((0, 0, 1, 1), "crop")],
                        image_loader=lambda _: None,
                    )
                    self.assertEqual(rc, 0)

            checkpoints, states = zip(*invocations)
            self.assertEqual(states, ("original", "converted", "original", "converted"))
            self.assertEqual(checkpoints[0], checkpoints[1])
            self.assertEqual(checkpoints[2], checkpoints[3])
            self.assertNotEqual(checkpoints[0], checkpoints[2])
            self.assertTrue(all(not checkpoint.parent.exists() for checkpoint in checkpoints))
            self.assertEqual(cached_metadata.read_text(encoding="utf-8"), "original")
            self.assertEqual(cached_weights.read_bytes(), b"weights")

    def test_predict_crops_calamari_uses_v2_pred_extension_flag(self) -> None:
        from unittest.mock import patch  # noqa: PLC0415

        from PIL import Image  # noqa: PLC0415

        captured: list[str] = []

        def fake_run(cmd, **_kwargs):
            captured.extend(cmd)
            out_dir = Path(cmd[cmd.index("--output_dir") + 1])
            (out_dir / "line_0000.pred.txt").write_text("ⲁⲃⲅ\n", encoding="utf-8")

            class Proc:
                returncode = 0
                stderr = ""
                stdout = ""

            return Proc()

        with patch.object(C.subprocess, "run", side_effect=fake_run):
            lines = C.predict_crops_calamari(Path("calamari-predict"), [Path("m.ckpt")], [Image.new("L", (40, 20), 245)])

        self.assertEqual(lines, ["ⲁⲃⲅ"])
        self.assertNotIn("--pred_ext", captured)
        self.assertIn("--data.pred_extension", captured)
        self.assertEqual(captured[captured.index("--data.pred_extension") + 1], ".pred.txt")


if __name__ == "__main__":
    unittest.main()
