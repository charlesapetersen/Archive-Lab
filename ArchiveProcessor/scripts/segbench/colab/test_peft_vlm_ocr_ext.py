#!/usr/bin/env python3
"""Unit tests for peft_vlm_ocr_ext_run.py and b6-spec-urdu-nastaliq.candidates.json."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

COLAB_DIR = Path(__file__).resolve().parent
EXT_BATCHES = COLAB_DIR.parent / "corpus" / "ext-batches"
if str(COLAB_DIR) not in sys.path:
    sys.path.insert(0, str(COLAB_DIR))

import peft_vlm_ocr_ext_run as runner  # noqa: E402


def _make_pack(root: Path, *, rows_count: int = 2) -> tuple[Path, list[dict]]:
    pack = root / "pack"
    img_dir = pack / "images"
    img_dir.mkdir(parents=True)
    rows = []
    for i in range(rows_count):
        p = img_dir / f"p{i}.png"
        data = f"fake-image-bytes-{i}".encode("utf-8")
        p.write_bytes(data)
        rows.append(
            {
                "slug": f"N10-p{i}",
                "stratum": "N10",
                "page_id": f"p{i}",
                "image": f"images/p{i}.png",
                "image_sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    (pack / "ext_manifest.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n",
        encoding="utf-8",
    )
    (pack / "pilot3.jsonl").write_text(json.dumps(rows[0]) + "\n", encoding="utf-8")
    return pack, rows


def _entry() -> dict:
    return {
        "key": "urdu-nastaliq",
        "model": "OmgItsAmmer/urdu-nastaliq-ocr-qwen3vl-2b-GGUF",
        "ref": "09159ffbbd0d5b0efb63d832651136ea8d6ee3fd",
        "base_model": "Qwen/Qwen3-VL-2B-Instruct",
        "base_ref": "89644892e4d85e24eaac8bacfd4f463576704203",
        "adapter_subfolder": "lora-adapter",
        "adapter": "peft-vlm",
        "prompt": "Read all the Urdu text in this image exactly as written.",
        "max_new_tokens": 2048,
        "reduce": "plain",
        "pilot_min_ok": 1,
    }


class TestPeftVlmOcrExt(unittest.TestCase):
    def test_candidate_config_valid(self) -> None:
        cfg_path = EXT_BATCHES / "b6-spec-urdu-nastaliq.candidates.json"
        cands = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.assertEqual(len(cands), 1)
        c = cands[0]
        self.assertEqual(c["key"], "urdu-nastaliq")
        self.assertEqual(c["model"], "OmgItsAmmer/urdu-nastaliq-ocr-qwen3vl-2b-GGUF")
        self.assertEqual(len(c["ref"]), 40)
        self.assertEqual(c["ref"], c["expected_sha"])
        self.assertEqual(c["base_model"], "Qwen/Qwen3-VL-2B-Instruct")
        self.assertEqual(len(c["base_ref"]), 40)
        self.assertEqual(c["adapter_subfolder"], "lora-adapter")
        self.assertEqual(c["licence"], "Apache-2.0")
        self.assertIn("peft>=0.15", c["pip"])

    def test_completed_schema_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack, rows = _make_pack(root, rows_count=2)
            out = root / "out"
            calls = []

            def fake_factory(entry):
                return object(), object(), entry["ref"], entry["base_ref"]

            def fake_loader(path, min_long_edge):
                return f"img:{path.name}"

            def fake_gen(model, proc, img, prompt, max_new_tokens):
                calls.append(img)
                return "یہ اردو متن ہے", 12, "stop"

            status = runner.run_candidate(
                pack,
                out,
                _entry(),
                model_factory=fake_factory,
                image_loader=fake_loader,
                generate_fn=fake_gen,
            )
            self.assertEqual(status["state"], "COMPLETED")
            self.assertEqual(status["counts"], {"ok": 2, "cap": 0, "error": 0})
            self.assertEqual(status["terminal"], 2)
            self.assertEqual(status["settings"]["revision"], _entry()["ref"])
            self.assertEqual(status["settings"]["base_revision"], _entry()["base_ref"])

            res_dir = out / "ext" / "urdu-nastaliq" / "results" / "ocr" / "urdu-nastaliq"
            for r in rows:
                data = json.loads((res_dir / f"{r['slug']}.json").read_text(encoding="utf-8"))
                self.assertEqual(data["status"], "ok")
                self.assertEqual(data["raw"], "یہ اردو متن ہے")
                self.assertEqual(data["sha256"], r["image_sha256"])

            # Resume should skip already-completed pilot and full pages.
            calls.clear()
            status2 = runner.run_candidate(
                pack,
                out,
                _entry(),
                model_factory=fake_factory,
                image_loader=fake_loader,
                generate_fn=fake_gen,
            )
            self.assertEqual(status2["state"], "COMPLETED")
            self.assertEqual(calls, [])

    def test_pilot_gate_fails_fast(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack, _ = _make_pack(root, rows_count=2)
            out = root / "out"
            calls = []

            def fake_gen(model, proc, img, prompt, max_new_tokens):
                calls.append(img)
                return "   ", 1, "stop"

            status = runner.run_candidate(
                pack,
                out,
                _entry(),
                model_factory=lambda e: (object(), object(), e["ref"], e["base_ref"]),
                image_loader=lambda p, m: p.name,
                generate_fn=fake_gen,
            )
            self.assertEqual(status["state"], "PILOT_FAILED")
            self.assertEqual(status["counts"]["pilot_ok"], 0)
            self.assertEqual(calls, ["p0.png"])

    def test_sha256_mismatch_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack, _ = _make_pack(root, rows_count=1)
            (pack / "images" / "p0.png").write_bytes(b"corrupted")
            out = root / "out"
            with self.assertRaises(ValueError):
                runner.run_candidate(
                    pack,
                    out,
                    _entry(),
                    model_factory=lambda e: (object(), object(), e["ref"], e["base_ref"]),
                    image_loader=lambda p, m: p.name,
                    generate_fn=lambda *a: ("text", 4, "stop"),
                )

    def test_cap_status_on_length_finish(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack, _ = _make_pack(root, rows_count=1)
            out = root / "out"
            status = runner.run_candidate(
                pack,
                out,
                _entry(),
                model_factory=lambda e: (object(), object(), e["ref"], e["base_ref"]),
                image_loader=lambda p, m: p.name,
                generate_fn=lambda *a: ("اردو", 2048, "length"),
            )
            self.assertEqual(status["state"], "COMPLETED")
            self.assertEqual(status["counts"], {"ok": 0, "cap": 1, "error": 0})


if __name__ == "__main__":
    unittest.main()
