#!/usr/bin/env python3
"""Unit tests for tables_scaleup.py registry invariants and TEI/scorer fixes."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import table_scorer as TS  # noqa: E402
import tables_pilot as TP  # noqa: E402
import tables_scaleup as TSC  # noqa: E402


class TestTablesScaleup(unittest.TestCase):
    def test_default_registry_valid_and_meets_floor(self) -> None:
        info = TSC.validate_registry()
        self.assertGreaterEqual(info["total_clusters"], 10)
        self.assertGreaterEqual(info["total_families"], 6)
        for fam, count in info["family_counts"].items():
            self.assertLessEqual(count, 2, f"family {fam} exceeds cap <= 2")

    def test_rejects_popp_marker(self) -> None:
        bad = (
            {
                "cluster_id": "popp:dev",
                "family": "popp",
                "source_ref": "https://zenodo.org/records/6581158",
                "gt_format": "page_xml",
                "cache_rel": "scale:x",
            },
        )
        with self.assertRaises(ValueError):
            TSC.validate_registry(bad)

    def test_rejects_e1_overlap(self) -> None:
        bad = (
            {
                "cluster_id": "eebo-tcp:A28355",
                "family": "eebo-tcp",
                "tcp_id": "A28355",
                "source_ref": "https://github.com/textcreationpartnership/A28355",
                "gt_format": "tei_p5_xml",
                "cache_rel": "scale:x",
            },
        )
        with self.assertRaises(ValueError):
            TSC.validate_registry(bad)

    def test_rejects_family_over_cap(self) -> None:
        bad = tuple(
            {
                "cluster_id": f"fam:c{i}",
                "family": "fam",
                "source_ref": f"https://example.org/{i}",
                "gt_format": "tei_p5_xml",
                "cache_rel": f"scale:{i}",
            }
            for i in range(3)
        )
        with self.assertRaises(ValueError):
            TSC.validate_registry(bad)

    def test_rejects_duplicate_cluster_id(self) -> None:
        entry = {
            "cluster_id": "dup:1",
            "family": "dup",
            "source_ref": "https://example.org/1",
            "gt_format": "tei_p5_xml",
            "cache_rel": "scale:1",
        }
        with self.assertRaises(ValueError):
            TSC.validate_registry((entry, dict(entry)))

    def test_multibody_tei_extracts_all_tables(self) -> None:
        xml = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader/>
  <text>
    <group>
      <text><body><pb n="1"/><table><row><cell>A</cell><cell>1</cell></row></table></body></text>
      <text><body><pb n="2"/><table><row><cell>B</cell><cell>2</cell></row></table></body></text>
    </group>
  </text>
</TEI>
"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "multi.xml"
            p.write_text(xml, encoding="utf-8")
            recs = TP.convert_tei_xml_tables(p, "test:multi")
        self.assertEqual(len(recs), 2)
        self.assertEqual([r["page_ref"] for r in recs], ["1", "2"])

    def test_ragged_table_grits_topology_identity(self) -> None:
        cells = [
            TS.Cell(row=0, col=0, text="Header"),
            TS.Cell(row=0, col=1, text="Value"),
            TS.Cell(row=1, col=0, text="OnlyFirst"),
        ]
        ct = TS.CanonicalTable.from_cells(cells, table_id="ragged")
        self.assertEqual(TS.grits_topology(ct, ct), 1.0)


if __name__ == "__main__":
    unittest.main()
