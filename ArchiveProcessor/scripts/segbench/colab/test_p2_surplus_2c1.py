"""Unit tests for W52.colab-jan15-p2-surplus (2C-1) staging, HTML reduction, and offline scoring."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import p2_surplus_2c1 as m
import p2_surplus_2c1_remote as remote


class P2Surplus2C1Tests(unittest.TestCase):
    def test_strip_uocr2_markup(self):
        raw = "<PAGE><BLOCK>header[262, 77, 366, 94]<FORK>SEPTEMBER\n<BLOCK>text[87, 147, 501, 295]<FORK>Line one\n<BLOCK>image[1, 2, 3, 4]<FORK>"
        got = m.strip_uocr2_markup(raw)
        self.assertEqual(got, "SEPTEMBER\n\nLine one")
        self.assertNotIn("<BLOCK>", got)
        self.assertNotIn("<FORK>", got)
        self.assertNotIn("<PAGE>", got)

    def test_html_to_plain_text(self):
        html = "<h1>Title</h1><p>Line one<br>Line two</p><table><tr><td>A</td><td>B</td></tr></table>"
        got = remote.html_to_plain_text(html)
        self.assertIn("Title", got)
        self.assertIn("Line one", got)
        self.assertIn("Line two", got)
        self.assertIn("A B", got)
        self.assertNotIn("<", got)

    def test_paired_bootstrap_ci(self):
        diff, lo, hi = m.paired_bootstrap_ci([90.0, 80.0, 70.0, 85.0], [80.0, 75.0, 70.0, 80.0], draws=500, seed=7)
        self.assertAlmostEqual(diff, 5.0, places=4)
        self.assertLessEqual(lo, diff)
        self.assertGreaterEqual(hi, diff)

    def test_load_incumbent_scores_matches_page_id(self):
        with tempfile.TemporaryDirectory() as td:
            csv_path = Path(td) / "pages.csv"
            csv_path.write_text(
                "set,route,page,nes\n"
                "public895,lightonocr3-0.8b,btp__mss154040426-56,0.8016\n"
                "public895,lightonocr3-4b,btp__mss154040426-56,0.8276\n",
                encoding="utf-8",
            )
            missing_p18 = Path(td) / "missing.json"
            screen_rows = [{"id": "btp__mss154040426-56", "source": "loc", "page_id": "123"}]
            got = m.load_incumbent_scores(screen_rows, csv_path=csv_path, paddle18_path=missing_p18)
            self.assertAlmostEqual(got["lightonocr3-0.8b"]["btp__mss154040426-56"], 80.16, places=4)
            self.assertAlmostEqual(got["lightonocr3-4b"]["btp__mss154040426-56"], 82.76, places=4)

    def test_select_pages_and_stage_pack_on_frozen_corpus(self):
        if not (m.FROZEN_CORPUS / "index.jsonl").is_file():
            self.skipTest("bench-corpus-frozen not present")
        pilot = m.select_pages("pilot")
        screen = m.select_pages("screen")
        self.assertEqual(len(pilot), 6)
        self.assertEqual(len(screen), 30)
        self.assertEqual(len({r["id"] for r in pilot} & {r["id"] for r in screen}), 0)
        self.assertEqual({r["stratum"] for r in screen}, set(m.STRATA))

        with tempfile.TemporaryDirectory() as td:
            pack_dir = Path(td) / "p2-surplus-2c1-test"
            freeze = m.stage_pack(pack_dir)
            self.assertEqual(freeze["pilot_count"], 6)
            self.assertEqual(freeze["screen_count"], 30)
            self.assertEqual(freeze["pack_type"], "p2-surplus-2c1")
            self.assertTrue((pack_dir / "p2_surplus_2c1_remote.py").is_file())
            self.assertTrue((pack_dir / "pack-type.json").is_file())
            self.assertTrue((pack_dir / "freeze.json").is_file())
            # Ensure zero truth text files were copied into the pack
            self.assertEqual(list(pack_dir.rglob("*.txt")), [])
            pages = m.read_jsonl(pack_dir / "pages.jsonl")
            self.assertEqual(len(pages), 36)
            for p in pages:
                self.assertNotIn("truth", p)
                self.assertTrue((pack_dir / p["image_rel"]).is_file())


if __name__ == "__main__":
    unittest.main()
