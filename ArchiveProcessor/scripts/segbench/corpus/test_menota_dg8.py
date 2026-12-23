#!/usr/bin/env python3
"""Unit tests for the Menota DG 8 I extractor."""
from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

import menota_dg8


def _wrap(body_inner: str) -> ET.Element:
    return ET.fromstring(
        '<TEI xmlns="http://www.tei-c.org/ns/1.0" xmlns:me="http://www.menota.org/ns/1.0">'
        f"<text><body><div><p>{body_inner}</p></div></body></text></TEI>"
    )


class TestMenotaDG8(unittest.TestCase):
    def test_rejects_oicen_folio(self) -> None:
        root = _wrap('<pb ed="ms" n="34r"/><w><me:dipl>ord</me:dipl></w>')
        with self.assertRaisesRegex(ValueError, "OICEN-HTR"):
            menota_dg8.extract_diplomatic_pages(root, ("34r",))

    def test_oicen_set_covers_34r_to_41r_only(self) -> None:
        self.assertEqual(len(menota_dg8.OICEN_EXCLUDED_FOLIOS), 15)
        self.assertIn("34r", menota_dg8.OICEN_EXCLUDED_FOLIOS)
        self.assertIn("41r", menota_dg8.OICEN_EXCLUDED_FOLIOS)
        self.assertNotIn("33v", menota_dg8.OICEN_EXCLUDED_FOLIOS)
        self.assertNotIn("41v", menota_dg8.OICEN_EXCLUDED_FOLIOS)
        self.assertFalse(set(menota_dg8.FOLIOS) & menota_dg8.OICEN_EXCLUDED_FOLIOS)

    def test_rejects_am_in_dipl(self) -> None:
        filler = " ".join(f"<w><me:dipl>ord{i}</me:dipl></w>" for i in range(300))
        root = _wrap(f'<pb ed="ms" n="2v"/>{filler}<w><me:dipl>k<am>x</am>gr</me:dipl></w>')
        with self.assertRaisesRegex(ValueError, "unexpected <am>"):
            menota_dg8.extract_diplomatic_pages(root, ("2v",))

    def test_rejects_duplicate_pb_outside_facs(self) -> None:
        root = _wrap('<pb ed="ms" n="2v"/><w><me:dipl>a</me:dipl></w><pb ed="ms" n="2v"/>')
        with self.assertRaisesRegex(ValueError, "Duplicate <pb"):
            menota_dg8.extract_diplomatic_pages(root, ("2v",))

    def test_rejects_unmapped_pua(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unmapped PUA"):
            menota_dg8._normalize_text("abc\uE123def")

    def test_skips_facs_and_del_and_keeps_add_and_ex_and_spaces(self) -> None:
        filler = " ".join(f"<w><me:dipl>ord</me:dipl><me:facs>fac</me:facs></w>" for _ in range(350))
        root = _wrap(
            '<pb ed="ms" n="2v"/>'
            '<w><me:dipl>ſk<ex>al</ex><del>x</del><add>l</add></me:dipl>'
            '<me:facs>WRONG<pb ed="ms" n="2v"/></me:facs></w>'
            '<me:punct>:</me:punct>'
            '<w><me:dipl>noꝛegſ</me:dipl><me:facs>WRONG</me:facs></w>'
            '<w><me:dipl>ſk<lb ed="ms" n="2"/>ip</me:dipl></w>'
            + filler
        )
        out = menota_dg8.extract_diplomatic_pages(root, ("2v",))["2v"]
        self.assertTrue(out.startswith("skall : noregs skip ord"))
        self.assertNotIn("WRONG", out)
        self.assertNotIn("fac", out)

    def test_rejects_excluded_note_wrapping_dipl(self) -> None:
        root = _wrap('<pb ed="ms" n="2v"/><note><w><me:dipl>bad</me:dipl></w></note>')
        with self.assertRaisesRegex(ValueError, "excluded tag"):
            menota_dg8.extract_diplomatic_pages(root, ("2v",))

    def test_scan_sha256_covers_all_selected_folios(self) -> None:
        self.assertEqual(set(menota_dg8.FOLIO_SCAN_SHA256), set(menota_dg8.FOLIOS))


if __name__ == "__main__":
    unittest.main()
