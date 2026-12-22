#!/usr/bin/env python3
"""Unit tests for gpt_app_gaps.py."""
from __future__ import annotations

import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gpt_app_gaps as G


class TestParsersAndScoring(unittest.TestCase):
    def test_parse_rotation_letter(self):
        self.assertEqual(G.parse_rotation_letter("A"), 0)
        self.assertEqual(G.parse_rotation_letter("  b  "), 90)
        self.assertEqual(G.parse_rotation_letter("C\n"), 180)
        self.assertEqual(G.parse_rotation_letter("Answer: D"), 270)
        self.assertIsNone(G.parse_rotation_letter(""))
        self.assertIsNone(G.parse_rotation_letter("upright"))

    def test_rotation_error_kind(self):
        self.assertEqual(G.rotation_error_kind(0, 0), "exact")
        self.assertEqual(G.rotation_error_kind(90, 90), "exact")
        self.assertEqual(G.rotation_error_kind(180, 0), "flip")
        self.assertEqual(G.rotation_error_kind(90, 270), "flip")
        self.assertEqual(G.rotation_error_kind(90, 0), "axis")
        self.assertEqual(G.rotation_error_kind(270, 0), "axis")
        self.assertEqual(G.rotation_error_kind(None, 0), "abstain")

    def test_parse_boxfolder_tag(self):
        self.assertEqual(G.parse_boxfolder_tag("[box_label]"), "box_label")
        self.assertEqual(G.parse_boxfolder_tag("  [folder_label]\n"), "folder_label")
        self.assertEqual(G.parse_boxfolder_tag("[document]"), "document")
        self.assertEqual(G.parse_boxfolder_tag("[document_start]"), "document")
        self.assertEqual(G.parse_boxfolder_tag("[document_continuation]"), "document")
        self.assertEqual(G.parse_boxfolder_tag("box_label"), "box_label")
        self.assertIsNone(G.parse_boxfolder_tag(""))
        self.assertIsNone(G.parse_boxfolder_tag("unknown"))

    def test_wilson_and_bootstrap(self):
        lo, hi = G.wilson_ci(10, 10)
        self.assertGreater(lo, 0.7)
        self.assertLessEqual(hi, 1.0)
        blo, bhi = G.bootstrap_cluster_ci([(4, 4)] * 10, n_boot=200, seed=1)
        self.assertEqual((blo, bhi), (100.0, 100.0))
        plo, phi = G.bootstrap_paired_cluster_ci([(4, 2, 4)] * 10, n_boot=200, seed=1)
        self.assertEqual((plo, phi), (50.0, 50.0))


if __name__ == "__main__":
    unittest.main()
