#!/usr/bin/env python3
"""Unit tests for the N133 Pop Punčov Sbornik (1796) Bulgarian staging script."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import n133_bg_punco as mod


class PopPuncoTests(unittest.TestCase):
    def test_parse_strips_ext_and_helpers_and_maps_latin_a(self) -> None:
        sample = (
            "<img alt=facsimile src=https://digilib.nationallibrary.bg/SLR_DOCS/SR000004/SR000018.JPG>"
            "<table><tr><td>1: </td><td><span class='token 1'>рa\u0301ди"
            "<span class=ext>lemma: <i>radi</i><span>nested</span></span></span> "
            "на<span class='helper'>_</span>писа\u0301хь</td></tr></table>"
        )
        pages = mod.parse_chapter_pages(sample)
        self.assertEqual(list(pages.keys()), ["SR000018.JPG"])
        txt = pages["SR000018.JPG"]
        self.assertNotIn("lemma", txt)
        self.assertNotIn("nested", txt)
        self.assertNotIn("_", txt)
        self.assertNotIn("a", txt)
        self.assertIn("р\u0430\u0301ди", txt)
        self.assertIn("написа\u0301хь", txt)
        self.assertEqual(mod.validate_page_text("SR000018.JPG", txt), txt)

    def test_validate_rejects_editorial_markup_and_latin(self) -> None:
        with self.assertRaises(ValueError):
            mod.validate_page_text("bad1", "=== заглавие")
        with self.assertRaises(ValueError):
            mod.validate_page_text("bad2", "текст с (лакуна)")
        with self.assertRaises(ValueError):
            mod.validate_page_text("bad3", "текст с е\u0065")
        with self.assertRaises(ValueError):
            mod.validate_page_text("bad4", "ди\u0131аволь")

    def test_pinned_counts(self) -> None:
        self.assertEqual(len(mod.SCANS), 19)
        self.assertEqual(len(mod.CHAPTER_HTML_SHA256), 12)
        for fname, (ch, digest, url) in mod.SCANS.items():
            self.assertIn(ch, mod.CHAPTER_HTML_SHA256)
            self.assertEqual(len(digest), 64)
            self.assertTrue(url.endswith(fname))


if __name__ == "__main__":
    unittest.main()
