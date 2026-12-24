#!/usr/bin/env python3
"""Unit tests for `honkoku_ocr_ext_run.py` and `b6-spec-honkoku.candidates.json`."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import honkoku_ocr_ext_run as H  # noqa: E402


class _FakeTok:
    def decode(self, seq, skip_special_tokens=False):
        assert skip_special_tokens is False
        return "<CLS>" + str(seq) + "<SEP><PAD>"


class TestHonkokuOcrExt(unittest.TestCase):
    def test_candidates_json_valid(self) -> None:
        p = HERE.parent / "corpus" / "ext-batches" / "b6-spec-honkoku.candidates.json"
        cands = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(len(cands), 1)
        c = cands[0]
        self.assertEqual(c["key"], "honkoku-ocr")
        self.assertEqual(c["model"], "yuta1984/honkoku-ocr")
        self.assertEqual(c["ref"], "b0bc83884980826b884a2cfde5ca4275b7d911db")
        self.assertEqual(c["expected_sha"], c["ref"])
        self.assertEqual(c["detector_repo"], "nakamura196/ndl-koten-ocr-web-models")
        self.assertEqual(c["detector_ref"], "b452414d2990316ba38e137988a0754410a21e21")
        self.assertEqual(c["detector_file"], "rtmdet-s-1280x1280.onnx")
        self.assertEqual(
            c["detector_sha256"],
            "f46267754d406431f6e035f9e20b8552af8ff1ab5ca13bcac8f4b1abbd02090c",
        )
        self.assertIn("onnxruntime-gpu", c["pip"])
        self.assertEqual(c["det_input_size"], 1024)

    def test_resolve_det_input_size(self) -> None:
        # Concrete ONNX dims override a stale 1280 config (rtmdet-s-1280x1280.onnx expects 1024).
        self.assertEqual(H.resolve_det_input_size({"det_input_size": 1280}, [1, 3, 1024, 1024]), 1024)
        # Dynamic or missing ONNX dims fall back to config / default.
        self.assertEqual(H.resolve_det_input_size({"det_input_size": 1024}, [1, 3, "H", "W"]), 1024)
        self.assertEqual(H.resolve_det_input_size({}, None), H.DET_INPUT_SIZE)
        # Non-square ONNX dims fail loudly.
        with self.assertRaises(ValueError):
            H.resolve_det_input_size({"det_input_size": 1024}, [1, 3, 1024, 1280])

    def test_decode_markup_and_plain_text(self) -> None:
        tok = _FakeTok()
        markup = H.decode_markup(tok, "三崎<OKURI>ニ</OKURI>罷<ruby>越<rt>こし</rt></ruby>候<WARI>右<WARI_SEP>左</WARI>")
        self.assertEqual(markup, "三崎<OKURI>ニ</OKURI>罷<ruby>越<rt>こし</rt></ruby>候<WARI>右<WARI_SEP>左</WARI>")
        self.assertEqual(H.plain_text(markup), "三崎ニ罷越こし候右左")

    def test_nms_and_letterbox_rescale(self) -> None:
        boxes = [
            (10.0, 10.0, 50.0, 200.0, 0.9),
            (12.0, 12.0, 52.0, 198.0, 0.7),  # overlaps strongly with first
            (100.0, 10.0, 140.0, 200.0, 0.8),
        ]
        kept = H.nms_boxes(boxes, iou_thr=0.4)
        self.assertEqual(len(kept), 2)
        self.assertEqual(kept[0][4], 0.9)
        self.assertEqual(kept[1][4], 0.8)

        nw, nh, scale = H.compute_letterbox_params(2560, 1280, target=1280)
        self.assertEqual((nw, nh), (1280, 640))
        self.assertAlmostEqual(scale, 0.5)
        rb = H.rescale_and_clip_box((100.0, 50.0, 140.0, 300.0, 0.9), scale, 2560, 1280, pad_px=0)
        self.assertEqual(rb, (200.0, 100.0, 280.0, 600.0, 0.9))

    def test_sort_vertical_rtl(self) -> None:
        boxes = [
            (100.0, 300.0, 140.0, 500.0, 0.9),  # left col, bottom
            (300.0, 250.0, 340.0, 450.0, 0.9),  # right col, bottom
            (302.0, 50.0, 342.0, 230.0, 0.9),   # right col, top
            (98.0, 60.0, 138.0, 260.0, 0.9),    # left col, top
        ]
        ordered = H.sort_vertical_rtl(boxes)
        self.assertEqual(
            [b[1] for b in ordered],
            [50.0, 250.0, 60.0, 300.0],
        )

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
                data = f"fake-jpan-{idx}".encode()
                img.write_bytes(data)
                rows.append({
                    "stratum": "E13",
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
                "key": "honkoku-ocr",
                "model": "yuta1984/honkoku-ocr",
                "ref": "b0bc83884980826b884a2cfde5ca4275b7d911db",
                "adapter": "honkoku",
                "detector_repo": "nakamura196/ndl-koten-ocr-web-models",
                "detector_ref": "b452414d2990316ba38e137988a0754410a21e21",
                "detector_file": "rtmdet-s-1280x1280.onnx",
                "reduce": "honkoku-rtmdet-lines",
                "pilot_min_ok": 1,
            }
            calls: list[str] = []

            def fake_factory(_e):
                def detect(im):
                    calls.append(im)
                    return [f"{im}-line1", f"{im}-line2"]

                def recognize(crops):
                    return [f"翻刻:{c}" for c in crops]

                return detect, recognize, "b0bc83884980826b884a2cfde5ca4275b7d911db"

            rc = H.run_candidate(
                entry,
                pack,
                out,
                pipeline_factory=fake_factory,
                image_loader=lambda p: p.stem,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(len(calls), 4)
            st = json.loads((out / "ext" / "honkoku-ocr" / "status.json").read_text(encoding="utf-8"))
            self.assertEqual(st["state"], "done")
            self.assertEqual(st["counts"]["ok"], 4)
            self.assertEqual(st["counts"]["pilot_passed"], 3)
            self.assertEqual(st["settings"]["revision"], "b0bc83884980826b884a2cfde5ca4275b7d911db")
            res_path = out / "ext" / "honkoku-ocr" / "results" / "ocr" / "honkoku-ocr" / "source__p1.json"
            rec = json.loads(res_path.read_text(encoding="utf-8"))
            self.assertEqual(st["terminal"], 4)
            self.assertEqual(rec["page_id"], "p1")
            self.assertEqual(rec["sha256"], rows[0]["sha256"])
            self.assertEqual(rec["raw"], "翻刻:p1-line1\n翻刻:p1-line2")
            self.assertEqual(rec["line_crops"], 2)

            # Second run resumes and skips all 4 pages.
            calls.clear()
            rc2 = H.run_candidate(
                entry,
                pack,
                out,
                pipeline_factory=fake_factory,
                image_loader=lambda p: p.stem,
            )
            self.assertEqual(rc2, 0)
            self.assertEqual(calls, [])

            # A stale cached fingerprint cannot be reused, and changed scan bytes fail before OCR.
            rec["sha256"] = "0" * 64
            res_path.write_text(json.dumps(rec), encoding="utf-8")
            (img_dir / "p1.png").write_bytes(b"changed")
            with self.assertRaisesRegex(RuntimeError, "Image SHA-256 mismatch"):
                H.run_candidate(
                    entry, pack, out, pipeline_factory=fake_factory, image_loader=lambda p: p.stem,
                )
            self.assertEqual(calls, [])

    def test_pilot_gate_fails_on_empty_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / "pack"
            out = root / "out"
            img_dir = pack / "images"
            img_dir.mkdir(parents=True)
            rows = []
            for idx in range(1, 5):
                img = img_dir / f"p{idx}.png"
                data = f"fake-empty-{idx}".encode()
                img.write_bytes(data)
                rows.append({
                    "stratum": "E13",
                    "page_id": f"p{idx}",
                    "image": f"images/p{idx}.png",
                    "image_sha256": hashlib.sha256(data).hexdigest(),
                })
            (pack / "ext_manifest.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
            )
            (pack / "pilot3.jsonl").write_text(
                "".join(json.dumps(r) + "\n" for r in rows[:3]), encoding="utf-8"
            )
            entry = {
                "key": "honkoku-ocr",
                "model": "yuta1984/honkoku-ocr",
                "ref": "b0bc83884980826b884a2cfde5ca4275b7d911db",
                "pilot_min_ok": 1,
            }
            calls: list[str] = []

            def empty_factory(_e):
                def detect(im):
                    calls.append(im)
                    return []

                return detect, lambda _c: [], "b0bc83884980826b884a2cfde5ca4275b7d911db"

            rc = H.run_candidate(
                entry,
                pack,
                out,
                pipeline_factory=empty_factory,
                image_loader=lambda p: p.stem,
            )
            self.assertEqual(rc, 1)
            self.assertEqual(len(calls), 3)
            st = json.loads((out / "ext" / "honkoku-ocr" / "status.json").read_text(encoding="utf-8"))
            self.assertEqual(st["state"], "failed")
            self.assertEqual(st["terminal"], 1)

            # Cached blank pilot replies still stop the rerun before it attempts the fourth page.
            calls.clear()
            self.assertEqual(H.run_candidate(
                entry, pack, out, pipeline_factory=empty_factory, image_loader=lambda p: p.stem,
            ), 1)
            self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
