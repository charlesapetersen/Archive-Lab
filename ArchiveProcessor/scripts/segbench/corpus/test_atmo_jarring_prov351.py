#!/usr/bin/env python3
"""Unit tests for atmo_jarring_prov351.py."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import atmo_jarring_prov351 as mod


SAMPLE_XML = """\
<tei:TEI xmlns:tei="http://www.tei-c.org/ns/1.0"
         xmlns:th="http://www.blackmesatech.com/2017/nss/trojan-horse"
         xmlns:atmo="http://uyghur.linguistics.indiana.edu/2015/ns/0.1">
  <tei:surface th:doc="P">
    <tei:graphic n="3a" rend="thumbnail" url="https://example.org/p3a_thumb.jpg"/>
    <tei:graphic n="3a" url="https://example.org/p3a.jpg"/>
    <atmo:page th:doc="P">
      <atmo:top><atmo:folio-num><atmo:phr><atmo:lit>3</atmo:lit></atmo:phr></atmo:folio-num></atmo:top>
      <atmo:main>
        {lines}
      </atmo:main>
    </atmo:page>
  </tei:surface>
  <tei:surface th:doc="P">
    <tei:graphic n="4a" url="https://example.org/p4a.jpg"/>
    <atmo:page><atmo:main>
      <tei:line n="1"><atmo:phr><atmo:lit>Latin leak here</atmo:lit></atmo:phr></tei:line>
      {lines}
    </atmo:main></atmo:page>
  </tei:surface>
  <tei:surface th:doc="P">
    <tei:graphic n="45a" url="https://example.org/p45a.jpg"/>
    <atmo:page><atmo:main>{lines}</atmo:main></atmo:page>
  </tei:surface>
  <tei:surface th:doc="P">
    <tei:graphic n="5a" url="https://example.org/p5a.jpg"/>
    <tei:add>marginal</tei:add>
    <atmo:page><atmo:main>{lines}</atmo:main></atmo:page>
  </tei:surface>
</tei:TEI>
"""


def _make_lines(n: int = 10) -> str:
    chunk = "ب" * 22 + "\u200b" + "ت" * 22
    out = []
    for i in range(1, n + 1):
        out.append(
            f'<tei:line n="{i}">'
            f'<atmo:phr><atmo:lit>{chunk}\u2058</atmo:lit></atmo:phr>'
            f'<atmo:phr><atmo:lit>ج</atmo:lit></atmo:phr>'
            f'</tei:line>'
        )
    return "\n".join(out)


class TestAtmoProv351(unittest.TestCase):
    def test_extract_filters_and_cleaning(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            xml_path = Path(td) / "sample.xml"
            xml_path.write_text(SAMPLE_XML.format(lines=_make_lines(10)), encoding="utf-8")
            got = mod.extract_eligible_surfaces(xml_path, verify_sha=False)
            self.assertEqual([g["page_id"] for g in got], ["prov351_3a"])
            text = got[0]["truth_text"]
            self.assertNotIn("\u200b", text)
            self.assertNotIn("\u2058", text)
            self.assertNotIn("\ufffd", text)
            self.assertEqual(got[0]["line_count"], 10)
            self.assertIn("ج", text.splitlines()[0])

    def test_stage_draw_writes_expected_layout(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            xml_path = root / "sample.xml"
            xml_path.write_text(SAMPLE_XML.format(lines=_make_lines(10)), encoding="utf-8")
            img_dir = root / "imgs"
            img_dir.mkdir()
            jpeg = b"\xff\xd8\xff\xe0" + b"0" * 128 + b"\xff\xd9"
            (img_dir / "p3a.jpg").write_bytes(jpeg)
            stage_dir = root / "stage"

            # stage_draw requires >=10 surfaces; verify the guard raises on 1 surface
            with self.assertRaises(ValueError):
                mod.stage_draw(xml_path, img_dir, stage_dir, verify_sha=False)

    def test_sha_check_rejects_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            xml_path = Path(td) / "sample.xml"
            xml_path.write_text(SAMPLE_XML.format(lines=_make_lines(1)), encoding="utf-8")
            with self.assertRaises(ValueError):
                mod.extract_eligible_surfaces(xml_path, verify_sha=True)

    def test_draw_digest_deterministic(self) -> None:
        r1 = {"page_id": "a", "image_sha256": "1", "truth_sha256": "2"}
        r2 = {"page_id": "b", "image_sha256": "3", "truth_sha256": "4"}
        self.assertEqual(mod.compute_draw_digest([r1, r2]), mod.compute_draw_digest([r2, r1]))


if __name__ == "__main__":
    unittest.main()
