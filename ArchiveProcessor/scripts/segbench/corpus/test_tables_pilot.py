#!/usr/bin/env python3
"""Unit tests for the 3-source Tier-1 Tables & Ledgers pilot converters."""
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


class TablesPilotConverterTests(unittest.TestCase):
    def test_tei_rejects_frozen_e1_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fake.xml"
            p.write_text("<TEI><text><body><table/></body></text></TEI>", "utf-8")
            for e1_id in sorted(TP.E1_WORKS):
                with self.assertRaises(ValueError):
                    TP.convert_tei_xml_tables(p, f"eebo-tcp:{e1_id}", tcp_id=e1_id)

    def test_tei_xml_table_conversion_and_roundtrip(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <TEI xmlns="http://www.tei-c.org/ns/1.0">
          <text><body>
            <pb n="12"/>
            <table>
              <row role="label">
                <cell>Pariſh</cell>
                <cell cols="2">Burials<note>editorial</note></cell>
              </row>
              <row>
                <cell>St. Giles</cell>
                <cell>120</cell>
                <cell><gap reason="illegible"/></cell>
              </row>
            </table>
          </body></text>
        </TEI>
        """
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "sample.xml"
            p.write_text(xml, "utf-8")
            recs = TP.convert_tei_xml_tables(p, "eebo-tcp:A41827", tcp_id="A41827")
            self.assertEqual(len(recs), 1)
            r = recs[0]
            self.assertEqual(r["page_ref"], "12")
            self.assertEqual(r["n_rows"], 2)
            self.assertEqual(r["n_cols"], 3)
            self.assertEqual(r["n_nonempty"], 5)
            self.assertEqual(r["n_blank"], 0)
            texts = [c["text"] for c in r["table"]["cells"]]
            self.assertIn("Pariſh", texts)
            self.assertIn("Burials", texts)
            self.assertIn("[illegible]", texts)
            rt = TP.verify_roundtrip(r)
            self.assertEqual(rt["f1_cell"], 1.0)

    def test_rainfall_rescue_excludes_synthetic_rows_and_preserves_blanks(self):
        sample_csv = (
            '"ABBEY CWMHIR (THE HALL)",,,,,,\n'
            ',,,,,,\n'
            'Station no,4241/5,,,,,\n'
            ',1931,1932,1933,,,\n'
            'January,,1.35,4.86,,,\n'
            'February,,4.39,2.89,,,\n'
            'Total,,5.74,7.75,,,\n'
            'Calc annual,0.00,5.74,7.75,,,\n'
            'Difference,NaN,0.00,0.00,,,\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "TYRain_1931-1940_test.csv"
            p.write_text(sample_csv, "utf-8")
            rec = TP.convert_rainfall_rescue_csv(p, station="ABBEY-CWMHIR-THE-HALL")
            self.assertEqual(rec["n_cols"], 4)
            texts = [c["text"] for c in rec["table"]["cells"]]
            self.assertNotIn("Calc annual", texts)
            self.assertNotIn("Difference", texts)
            self.assertGreater(rec["n_blank"], 0)
            rt = TP.verify_roundtrip(rec)
            self.assertEqual(rt["f1_cell"], 1.0)

            # Verify blank-cell hallucination penalty on real Rainfall Rescue shape.
            ct = TS.CanonicalTable.from_json(rec["table"])
            hallucinated = [
                TS.Cell(c.row, c.col, c.rowspan, c.colspan, "9.99" if (c.is_blank and c.col == 1 and c.row >= 4) else c.text)
                for c in ct.cells
            ]
            pred_html = TS.CanonicalTable.from_cells(hallucinated).to_html()
            res = TS.score_html_against_json(rec["table"], pred_html)
            self.assertLess(res["f1_cell"], 1.0)
            self.assertEqual(res["nonempty_cell_recall"], 1.0)

    def test_hisclima_page_xml_table_conversion_and_roundtrip(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15">
          <Page imageFilename="albatross_001.jpg" imageWidth="2000" imageHeight="3000">
            <TableRegion id="t1">
              <TableCell id="c00" row="0" col="0" rowSpan="1" colSpan="2">
                <TextLine id="l1"><TextEquiv><Unicode>Barometer!print</Unicode></TextEquiv></TextLine>
              </TableCell>
              <TableCell id="c10" row="1" col="0" rowSpan="1" colSpan="1">
                <TextLine id="l2"><TextEquiv><Unicode>29.85!manuscript</Unicode></TextEquiv></TextLine>
              </TableCell>
              <TableCell id="c11" row="1" col="1" rowSpan="1" colSpan="1">
                <TextEquiv><Unicode></Unicode></TextEquiv>
              </TableCell>
            </TableRegion>
          </Page>
        </PcGts>
        """
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "albatross_001.xml"
            p.write_text(xml, "utf-8")
            recs = TP.convert_hisclima_page_xml(p, "hisclima:albatross_001")
            self.assertEqual(len(recs), 1)
            r = recs[0]
            self.assertEqual(r["n_rows"], 2)
            self.assertEqual(r["n_cols"], 2)
            self.assertEqual(r["n_nonempty"], 2)
            self.assertEqual(r["n_blank"], 1)
            texts = [c["text"] for c in r["table"]["cells"]]
            self.assertIn("Barometer", texts)
            self.assertIn("29.85", texts)
            self.assertFalse(any("!" in t for t in texts))
            rt = TP.verify_roundtrip(r)
            self.assertEqual(rt["f1_cell"], 1.0)


if __name__ == "__main__":
    unittest.main()
