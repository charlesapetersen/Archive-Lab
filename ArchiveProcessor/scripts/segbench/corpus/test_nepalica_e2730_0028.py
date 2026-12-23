#!/usr/bin/env python3
"""Unit tests for nepalica_e2730_0028.py."""
from __future__ import annotations

import unittest
from pathlib import Path

from PIL import Image

import nepalica_e2730_0028 as mod


class TestNepalicaE2730(unittest.TestCase):
    def test_clean_diplomatic_text_normalizes_and_strips_editorial_marks(self) -> None:
        raw = "⟪१\xad⟫\nसम्वत्\u200c\xad१८५०\xad∙साल\xadसाहे[?]हरु\xad¯¯¯\n"
        out = mod.clean_diplomatic_text(raw)
        self.assertEqual(out, "१\nसम्वत्\u200c १८५० साल साहेहरु\n")
        self.assertNotIn("\xad", out)
        self.assertNotIn("∙", out)
        self.assertNotIn("[?]", out)
        self.assertNotIn("⟪", out)
        self.assertNotIn("¯", out)

    def test_clean_diplomatic_text_rejects_latin(self) -> None:
        with self.assertRaises(ValueError):
            mod.clean_diplomatic_text("सम्वत् editorial note")

    def test_extract_folio_segments_preserves_di_text_and_drops_divider(self) -> None:
        html = (
            '<div id="edition">'
            '<p>[2r]</p><span class="line-number">1</span>'
            'सम्वत्\xad१८५०<a class="linksup" href="#n1">1</a>'
            '<span class="di">¯¯¯ ¯¯¯</span>'
            '<span class="di">गरिन</span>'
            '<span>[?]</span>'
            '<p>[2v]</p>भोट्\xadमुलुक[...]'
            '</div>'
        ).encode("utf-8")
        res = mod.extract_folio_segments(html)
        self.assertEqual(set(res.keys()), {"2r", "2v"})
        self.assertIn("गरिन", res["2r"]["text"])
        self.assertNotIn("¯", res["2r"]["text"])
        self.assertEqual(res["2r"]["unclear_count"], 1)
        self.assertEqual(res["2r"]["lacuna_count"], 0)
        self.assertEqual(res["2v"]["lacuna_count"], 1)

    def test_detect_gutter_and_crop_bounds(self) -> None:
        img = Image.new("RGB", (1000, 731))
        lx0, ly0, lx1, ly1 = mod.detect_gutter_and_crop(img, "left")
        rx0, ry0, rx1, ry1 = mod.detect_gutter_and_crop(img, "right")
        self.assertTrue(0 <= lx0 < lx1 <= 1000)
        self.assertTrue(0 <= rx0 < rx1 <= 1000)
        self.assertTrue(rx0 < lx1)  # slight gutter overlap ensures zero clipping
        self.assertEqual((ly0, ly1), (ry0, ry1))


if __name__ == "__main__":
    unittest.main()
