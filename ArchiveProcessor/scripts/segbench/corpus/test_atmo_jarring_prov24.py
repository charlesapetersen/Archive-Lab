#!/usr/bin/env python3
"""Unit tests for atmo_jarring_prov24.py."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from atmo_jarring_prov24 import (
    _extract_lit_text,
    _write_jsonl_exclusive,
    compute_draw_digest,
    extract_eligible_surfaces,
    stage_draw,
)


def _lines_xml(count: int = 12) -> str:
    return "\n        ".join(
        f'<tei:line n="{i}"><atmo:lit>برادرلار ایشتینک لار بر حکایت'
        f'<tei:space/>⁘ قماربازنی شریح قیلدیم شکایت</atmo:lit></tei:line>'
        for i in range(1, count + 1)
    )


MINIMAL_XML = f"""<?xml version="1.0"?>
<tei:TEI xmlns:tei="http://www.tei-c.org/ns/1.0"
         xmlns:atmo="http://uyghur.linguistics.indiana.edu/2015/ns/0.1">
  <tei:surface n="1a">
    <tei:graphic rend="fullpage" url="https://example.org/1a.jpg"/>
    <atmo:page>
      <atmo:main>
        <tei:line n="1"><atmo:lit><tei:add>marginal</tei:add></atmo:lit></tei:line>
      </atmo:main>
    </atmo:page>
  </tei:surface>
  <tei:surface n="2a">
    <tei:graphic rend="fullpage" url="https://example.org/2a.jpg"/>
    <atmo:page>
      <atmo:top><atmo:page-num><atmo:lit>۳</atmo:lit></atmo:page-num></atmo:top>
      <atmo:main>
        {_lines_xml(12)}
      </atmo:main>
    </atmo:page>
  </tei:surface>
  <tei:surface n="2b">
    <tei:graphic rend="fullpage" url="https://example.org/2b.jpg"/>
    <atmo:page>
      <atmo:left><tei:line n="1"><atmo:lit>حاشیه</atmo:lit></tei:line></atmo:left>
      <atmo:main>
        {_lines_xml(12)}
      </atmo:main>
    </atmo:page>
  </tei:surface>
</tei:TEI>
"""


class AtmoJarringProv24Tests(unittest.TestCase):
    def test_extract_lit_text_normalizes_space_and_ornament(self) -> None:
        el = ET.fromstring(
            '<atmo:lit xmlns:atmo="http://uyghur.linguistics.indiana.edu/2015/ns/0.1" '
            'xmlns:tei="http://www.tei-c.org/ns/1.0">'
            '  اول  <tei:space/> ⁘  دوم  </atmo:lit>'
        )
        self.assertEqual(_extract_lit_text(el), "اول دوم")

    def test_extract_eligible_skips_dirty_and_marginal_surfaces(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            xml_p = Path(td) / "test.xml"
            xml_p.write_text(MINIMAL_XML, encoding="utf-8")
            out = extract_eligible_surfaces(xml_p, verify_sha=False)
            self.assertEqual(len(out), 1)
            self.assertEqual(out[0]["page_id"], "prov24_2a")
            self.assertEqual(out[0]["line_count"], 12)
            self.assertNotIn("⁘", out[0]["truth_text"])
            self.assertNotIn("۳", out[0]["truth_text"])

    def test_stage_draw_writes_pairs_and_refuses_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            xml_p = root / "test.xml"
            xml_p.write_text(MINIMAL_XML, encoding="utf-8")
            img_dir = root / "imgs"
            img_dir.mkdir()
            jpeg = b"\xff\xd8\xff\xe0TESTJPEGDATA"
            (img_dir / "2a.jpg").write_bytes(jpeg)
            out_dir = root / "out"

            rows, digest = stage_draw(xml_p, img_dir, out_dir, verify_sha=False)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["stratum"], "N120")
            self.assertEqual(rows[0]["image_sha256"], hashlib.sha256(jpeg).hexdigest())
            self.assertTrue((out_dir / "prov24_2a.jpg").is_file())
            self.assertTrue((out_dir / "prov24_2a.txt").is_file())
            self.assertEqual(digest, compute_draw_digest(rows))
            with self.assertRaises(FileExistsError):
                stage_draw(xml_p, img_dir, out_dir, verify_sha=False)

    def test_write_jsonl_exclusive_refuses_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "out.jsonl"
            _write_jsonl_exclusive(p, [{"page_id": "a"}])
            with self.assertRaises(FileExistsError):
                _write_jsonl_exclusive(p, [{"page_id": "b"}])


if __name__ == "__main__":
    unittest.main()
