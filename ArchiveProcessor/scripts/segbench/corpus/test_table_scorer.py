#!/usr/bin/env python3
"""Mandatory numerical fixtures and unit tests for ArchiveOCR-Index v1.0 table scorer.

Verifies Section 4.2 of `execution-plans/archiveocr-index-v1-plan.md`:
  Fixture 1: Correct grid, all populated cells empty -> exact 0.000
  Fixture 2: One of 20 fully populated rows omitted mid-table -> exact 38/39 = 0.974...
  Fixture 3: Two adjacent columns of 8 swapped (distinct values) -> exact 0.875
  Fixture 4: Identical cell values in equivalent valid HTML markup -> exact 1.000
  Fixture 5: Hallucinated values in blank cells -> strictly penalized via denominator
  Fixture 6: Repeated headers, merged rowspan/colspan, ditto marks, and multi-table pages
             -> deterministic documented outputs
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import table_scorer as TS  # noqa: E402


def _make_grid_table(rows: list[list[str]], header_rows: int = 0) -> TS.CanonicalTable:
    cells: list[TS.Cell] = []
    for r, row in enumerate(rows):
        for c, txt in enumerate(row):
            cells.append(TS.Cell(
                row=r,
                col=c,
                rowspan=1,
                colspan=1,
                text=txt,
                is_blank=(txt.strip() == ""),
                is_header=(r < header_rows),
            ))
    return TS.CanonicalTable.from_cells(cells)


class TableScorerFixturesTests(unittest.TestCase):
    def test_fixture_1_correct_grid_all_empty_scores_zero(self):
        ref = _make_grid_table([
            ["Year", "Wheat", "Barley"],
            ["1680", "32", "18"],
            ["1681", "29", "21"],
            ["1682", "35", "19"],
        ], header_rows=1)
        pred_html = """
        <table>
          <tr><td></td><td></td><td></td></tr>
          <tr><td></td><td></td><td></td></tr>
          <tr><td></td><td></td><td></td></tr>
          <tr><td></td><td></td><td></td></tr>
        </table>
        """
        res = TS.score_html_against_json(ref.to_json_dict(), pred_html)
        self.assertEqual(res["f1_cell"], 0.0)
        self.assertEqual(res["nonempty_cell_recall"], 0.0)
        self.assertEqual(res["n_ref_nonempty"], 12)
        self.assertEqual(res["n_pred_nonempty"], 0)
        self.assertEqual(res["exact_numeric_cell_accuracy"], 0.0)
        # Topology still recognizes the identical 4x3 grid.
        self.assertAlmostEqual(res["grits_topology"], 1.0, places=9)

    def test_fixture_2_one_of_20_rows_omitted_mid_table(self):
        rows = [[f"r{r}c{c}" for c in range(4)] for r in range(20)]
        ref = _make_grid_table(rows)
        pred_rows = rows[:10] + rows[11:]  # omit row 10 mid-table
        pred = _make_grid_table(pred_rows)
        res = TS.score_html_against_json(ref.to_json_dict(), pred.to_html())
        self.assertAlmostEqual(res["f1_cell"], 38 / 39, places=12)
        self.assertEqual(round(res["f1_cell"], 3), 0.974)
        self.assertAlmostEqual(res["nonempty_cell_recall"], 19 / 20, places=12)
        self.assertEqual(res["n_ref_nonempty"], 80)
        self.assertEqual(res["n_pred_nonempty"], 76)

    def test_fixture_3_two_adjacent_columns_of_8_swapped(self):
        # Truly disjoint column values (NES=0 across swapped adjacent columns).
        rows = [
            ["01", "23", "45", "67", "89", "ab", "cd", "ef"],
            ["10", "32", "54", "76", "98", "ba", "dc", "fe"],
            ["AA", "BB", "CC", "DD", "EE", "FF", "GG", "HH"],
            ["ii", "jj", "kk", "ll", "mm", "nn", "oo", "pp"],
            ["QQ", "RR", "SS", "TT", "UU", "VV", "WW", "XX"],
        ]
        ref = _make_grid_table(rows)
        swapped_rows = [row[:3] + [row[4], row[3]] + row[5:] for row in rows]
        pred = _make_grid_table(swapped_rows)
        res = TS.score_html_against_json(ref.to_json_dict(), pred.to_html())
        self.assertAlmostEqual(res["f1_cell"], 0.875, places=12)
        self.assertEqual(res["n_ref_nonempty"], 40)
        self.assertEqual(res["n_pred_nonempty"], 40)
        self.assertAlmostEqual(res["nonempty_cell_recall"], 7 / 8, places=12)

    def test_fixture_3b_shared_prefix_columns_swapped_partial_nes(self):
        # When swapped columns share 4/5 characters, monotonic alignment scores NES=0.8 on both.
        rows = [[f"r{r}_c{c}" for c in range(8)] for r in range(5)]
        ref = _make_grid_table(rows)
        swapped_rows = [row[:3] + [row[4], row[3]] + row[5:] for row in rows]
        pred = _make_grid_table(swapped_rows)
        res = TS.score_html_against_json(ref.to_json_dict(), pred.to_html())
        self.assertAlmostEqual(res["f1_cell"], (6 + 2 * 0.8) / 8, places=12)

    def test_fixture_4_equivalent_valid_html_markup_scores_one(self):
        ref_json = {
            "tables": [{
                "cells": [
                    {"row": 0, "col": 0, "rowspan": 1, "colspan": 1, "text": "Port", "is_blank": False, "is_header": True},
                    {"row": 0, "col": 1, "rowspan": 1, "colspan": 1, "text": "Cargo & Tons", "is_blank": False, "is_header": True},
                    {"row": 1, "col": 0, "rowspan": 1, "colspan": 1, "text": "Cadiz", "is_blank": False},
                    {"row": 1, "col": 1, "rowspan": 1, "colspan": 1, "text": "120", "is_blank": False},
                    {"row": 2, "col": 0, "rowspan": 1, "colspan": 1, "text": "Brest", "is_blank": False},
                    {"row": 2, "col": 1, "rowspan": 1, "colspan": 1, "text": "", "is_blank": True},
                ]
            }]
        }
        equiv_html = """
        <TABLE class="ledger">
          <caption>Ignored caption text</caption>
          <THEAD>
            <TR>
              <TH align="left">  <strong>Port</strong> </TH>
              <TH>Cargo &amp;<br/>Tons</TH>
            </TR>
          </THEAD>
          <TBODY>
            <TR>
              <TD><span>Cadiz</span></TD>
              <TD>120</TD>
            </TR>
            <TR>
              <TD>Brest</TD>
              <TD>   &nbsp;  </TD>
            </TR>
          </TBODY>
        </TABLE>
        """
        res = TS.score_html_against_json(ref_json, equiv_html)
        self.assertEqual(res["f1_cell"], 1.0)
        self.assertEqual(res["nonempty_cell_recall"], 1.0)
        self.assertEqual(res["exact_numeric_cell_accuracy"], 1.0)
        self.assertEqual(res["grits_topology"], 1.0)
        self.assertEqual(res["teds"], 1.0)
        self.assertEqual(res["triple_f1"], 1.0)

    def test_fixture_5_hallucinated_values_in_blank_cells_penalized(self):
        # 4 nonempty cells + 2 blank cells in ref.
        ref = _make_grid_table([
            ["Month", "Rain"],
            ["Jan", ""],
            ["Feb", "1.25"],
            ["Mar", ""],
        ], header_rows=1)
        # Pred gets all 4 nonempty cells right, PLUS hallucinates 2 values in the blank cells.
        pred = _make_grid_table([
            ["Month", "Rain"],
            ["Jan", "0.50"],
            ["Feb", "1.25"],
            ["Mar", "0.80"],
        ], header_rows=1)
        res = TS.score_html_against_json(ref.to_json_dict(), pred.to_html())
        # Ref nonempty = 6 (Month, Rain, Jan, Feb, 1.25, Mar); pred nonempty = 8 (+ 0.50, 0.80).
        self.assertEqual(res["n_ref_nonempty"], 6)
        self.assertEqual(res["n_pred_nonempty"], 8)
        self.assertAlmostEqual(res["f1_cell"], 2 * 6 / (6 + 8), places=12)
        self.assertLess(res["f1_cell"], 1.0)
        # Recall of true nonempty cells is still 1.0, precision penalty lives in denominator.
        self.assertEqual(res["nonempty_cell_recall"], 1.0)
        # Triple F1 also penalizes the 2 hallucinated triples.
        self.assertAlmostEqual(res["triple_f1"], 2 * 1 / (1 + 3), places=12)

    def test_fixture_6_repeated_headers_spans_ditto_and_multitable(self):
        # 6a. Merged rowspan/colspan logical anchor counting (each merged cell counted ONCE).
        ref_span_html = """
        <table>
          <tr><th rowspan="2">Region</th><th colspan="2">Exports</th></tr>
          <tr><th>Silk</th><th>Tea</th></tr>
          <tr><td>Canton</td><td>14</td><td>"</td></tr>
          <tr><th rowspan="1">Region</th><th>Silk</th><th>Tea</th></tr>
          <tr><td>Amoy</td><td>8</td><td>do.</td></tr>
        </table>
        """
        ref_tables = TS.parse_html_tables(ref_span_html)
        self.assertEqual(len(ref_tables), 1)
        rt = ref_tables[0]
        self.assertEqual(rt.n_rows, 5)
        self.assertEqual(rt.n_cols, 3)
        # 2 + 2 + 3 + 3 + 3 = 13 logical nonempty cells (not 15 expanded slots).
        self.assertEqual(len(rt.nonempty_cells()), 13)

        # Ditto mark literally preserved: expanding `"` to `14` is scored as mismatch, not silently accepted.
        pred_expanded_ditto = ref_span_html.replace('<td>"</td>', '<td>14</td>')
        res_ditto = TS.score_html_against_json(rt.to_json_dict(), pred_expanded_ditto)
        self.assertEqual(res_ditto["n_ref_nonempty"], 13)
        self.assertEqual(res_ditto["n_pred_nonempty"], 13)
        self.assertAlmostEqual(res_ditto["f1_cell"], 2 * 12 / 26, places=12)

        # Repeated header omitted reduces score deterministically by 1 row (3 cells).
        pred_no_repeat = """
        <table>
          <tr><th rowspan="2">Region</th><th colspan="2">Exports</th></tr>
          <tr><th>Silk</th><th>Tea</th></tr>
          <tr><td>Canton</td><td>14</td><td>"</td></tr>
          <tr><td>Amoy</td><td>8</td><td>do.</td></tr>
        </table>
        """
        res_repeat = TS.score_html_against_json(rt.to_json_dict(), pred_no_repeat)
        self.assertEqual(res_repeat["n_ref_nonempty"], 13)
        self.assertEqual(res_repeat["n_pred_nonempty"], 10)
        self.assertAlmostEqual(res_repeat["f1_cell"], 2 * 10 / 23, places=12)

        # Exact match on spans + repeated headers + ditto marks = 1.000.
        res_exact = TS.score_html_against_json(rt.to_json_dict(), ref_span_html)
        self.assertEqual(res_exact["f1_cell"], 1.0)
        self.assertEqual(res_exact["grits_topology"], 1.0)
        self.assertEqual(res_exact["teds"], 1.0)

        # 6b. Multi-table page: two tables on one page, pooled denominator penalizes missing second table.
        multi_ref_html = """
        <table><tr><td>A</td><td>1</td></tr><tr><td>B</td><td>2</td></tr></table>
        <p>Intervening prose ignored by parser.</p>
        <table><tr><td>C</td><td>3</td></tr><tr><td>D</td><td>4</td></tr></table>
        """
        multi_pred_only_first = "<table><tr><td>A</td><td>1</td></tr><tr><td>B</td><td>2</td></tr></table>"
        multi_ref = [t.to_json_dict() for t in TS.parse_html_tables(multi_ref_html)]
        res_multi_full = TS.score_html_against_json(multi_ref, multi_ref_html)
        self.assertEqual(res_multi_full["f1_cell"], 1.0)
        self.assertEqual(res_multi_full["n_ref_tables"], 2)
        self.assertEqual(res_multi_full["n_pred_tables"], 2)
        self.assertEqual(res_multi_full["table_pairs"], [(0, 0), (1, 1)])

        res_multi_drop = TS.score_html_against_json(multi_ref, multi_pred_only_first)
        self.assertEqual(res_multi_drop["n_ref_nonempty"], 8)
        self.assertEqual(res_multi_drop["n_pred_nonempty"], 4)
        self.assertAlmostEqual(res_multi_drop["f1_cell"], 2 * 4 / 12, places=12)
        self.assertEqual(res_multi_drop["table_pairs"], [(0, 0)])

    def test_unicode_nfc_and_combining_marks(self):
        ref = _make_grid_table([["caf\u00e9", "na\u00efve"]])
        # Decomposed NFD matches precomposed NFC exactly.
        pred_html = "<table><tr><td>cafe\u0301</td><td>nai\u0308ve</td></tr></table>"
        res = TS.score_html_against_json(ref.to_json_dict(), pred_html)
        self.assertEqual(res["f1_cell"], 1.0)

    def test_unclosed_html_tags_parsed_deterministically(self):
        html = "<table><tr><td>A<td>B<tr><td>1<td>2</table>"
        tables = TS.parse_html_tables(html)
        self.assertEqual(len(tables), 1)
        t = tables[0]
        self.assertEqual(t.n_rows, 2)
        self.assertEqual(t.n_cols, 2)
        self.assertEqual([c.text for c in t.cells], ["A", "B", "1", "2"])


if __name__ == "__main__":
    unittest.main()
