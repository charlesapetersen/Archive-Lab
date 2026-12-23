#!/usr/bin/env python3
"""Tier-1 Tables & Ledgers 3-source pilot converters for ArchiveOCR-Index v1.0.

Implements Stage P3 of `execution-plans/archiveocr-index-v1-plan.md`:
1. EEBO-TCP / DTA TEI P5 XML `<table>` -> canonical Cell-JSON (disjoint from E1:
   uses `A41827`, John Graunt's *Bills of Mortality*, 1662).
2. Rainfall Rescue (`ed-hawkins/rainfall-rescue`) 10-year monthly rainfall ledger
   CSV -> canonical Cell-JSON (excludes synthetic `Calc annual` / `Difference`
   rows; preserves real blank cells). POPP remains reserved for Public Dev only.
3. HisClima ship logbooks (Zenodo 7442971, CC BY 4.0) PAGE-XML `<TableRegion>`
   -> canonical Cell-JSON.

All three emit canonical `table_scorer.CanonicalTable` JSON records ready for
`table_scorer.score_html_against_json`.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re
import sys
import time
from typing import Any
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import table_scorer as TS  # noqa: E402

# Frozen E1 works — TEI tables pilot sources MUST be strictly disjoint from these.
E1_WORKS: frozenset[str] = frozenset({"A28355", "A48974", "A55526", "A58271", "A95508"})

_OMIT_TEI_TAGS = frozenset({"note", "fw", "figure", "del"})
_RR_SYNTHETIC_ROW_LABELS = frozenset({"calc annual", "difference"})
_HISCLIMA_MODALITY_RE = re.compile(r"!(?:print|manuscript|blank)\b")


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _extract_tei_cell_text(node: ET.Element) -> str:
    parts: list[str] = []

    def visit(el: ET.Element) -> None:
        t = _local_tag(el.tag)
        if t in _OMIT_TEI_TAGS:
            return
        if t == "gap":
            parts.append(" [illegible] ")
            return
        if t == "lb":
            parts.append(" ")
        if el.text:
            parts.append(el.text)
        for ch in el:
            visit(ch)
            if ch.tail:
                parts.append(ch.tail)

    visit(node)
    return TS.normalize_cell_text("".join(parts))


def convert_tei_xml_tables(
    xml_path: Path,
    source_cluster_id: str,
    tcp_id: str | None = None,
) -> list[dict[str, Any]]:
    """Extract all TEI `<table>` elements from an EEBO-TCP/DTA XML file to Cell-JSON."""
    if tcp_id and tcp_id in E1_WORKS:
        raise ValueError(f"TEI work {tcp_id} overlaps frozen E1 stratum; must be disjoint.")

    root = ET.parse(xml_path).getroot()
    text_root = root.find(".//{*}text")
    if text_root is None:
        text_root = root.find(".//{*}body")
    if text_root is None:
        return []

    records: list[dict[str, Any]] = []
    cur_pb = ""
    table_idx = 0

    def walk(node: ET.Element) -> None:
        nonlocal cur_pb, table_idx
        t = _local_tag(node.tag)
        if t == "pb":
            cur_pb = node.get("facs") or node.get("n") or cur_pb
            return
        if t == "table":
            table_idx += 1
            cells: list[TS.Cell] = []
            occupied: set[tuple[int, int]] = set()
            r_idx = 0
            for child in node:
                if _local_tag(child.tag) != "row":
                    continue
                is_header_row = (child.get("role", "").lower() == "label")
                c_idx = 0
                for cell_el in child:
                    if _local_tag(cell_el.tag) != "cell":
                        continue
                    while (r_idx, c_idx) in occupied:
                        c_idx += 1
                    rs = max(1, int(cell_el.get("rows", "1") or "1"))
                    cs = max(1, int(cell_el.get("cols", "1") or "1"))
                    text = _extract_tei_cell_text(cell_el)
                    is_hdr = is_header_row or (cell_el.get("role", "").lower() == "label")
                    cells.append(TS.Cell(
                        row=r_idx,
                        col=c_idx,
                        rowspan=rs,
                        colspan=cs,
                        text=text,
                        is_blank=(text == ""),
                        is_header=is_hdr,
                    ))
                    for dr in range(rs):
                        for dc in range(cs):
                            occupied.add((r_idx + dr, c_idx + dc))
                    c_idx += cs
                r_idx += 1
            if cells:
                ct = TS.CanonicalTable.from_cells(cells, table_id=f"{source_cluster_id}-t{table_idx:03d}")
                records.append({
                    "source_cluster_id": source_cluster_id,
                    "source_kind": "tei_table",
                    "table_id": ct.table_id,
                    "page_ref": cur_pb,
                    "n_rows": ct.n_rows,
                    "n_cols": ct.n_cols,
                    "n_cells": len(ct.cells),
                    "n_nonempty": len(ct.nonempty_cells()),
                    "n_blank": len(ct.cells) - len(ct.nonempty_cells()),
                    "n_numeric": sum(1 for c in ct.nonempty_cells() if TS.is_numeric_cell(c.text)),
                    "table": ct.to_json_dict(),
                })
            return
        for ch in node:
            walk(ch)

    walk(text_root)
    return records


def convert_rainfall_rescue_csv(
    csv_path: Path,
    station: str,
    source_cluster_id: str | None = None,
) -> dict[str, Any]:
    """Convert one Rainfall Rescue 10-year sheet CSV to canonical Cell-JSON.

    Excludes synthetic spreadsheet-computed rows (`Calc annual`, `Difference`)
    and trims fully empty trailing columns/rows so Cell-JSON matches the printed
    ledger form on the scanned PDF.
    """
    raw_text = csv_path.read_text(encoding="utf-8-sig")
    rows = list(csv.reader(raw_text.splitlines()))
    kept_rows: list[list[str]] = []
    for row in rows:
        first = TS.normalize_cell_text(row[0]).lower() if row else ""
        if first in _RR_SYNTHETIC_ROW_LABELS:
            continue
        kept_rows.append([TS.normalize_cell_text(v) for v in row])

    # Drop leading/trailing fully empty rows.
    while kept_rows and all(v == "" for v in kept_rows[0]):
        kept_rows.pop(0)
    while kept_rows and all(v == "" for v in kept_rows[-1]):
        kept_rows.pop()

    # Determine rightmost nonempty column across kept rows.
    max_col = -1
    for r in kept_rows:
        for ci, v in enumerate(r):
            if v != "" and ci > max_col:
                max_col = ci
    n_cols = max_col + 1 if max_col >= 0 else 0

    cells: list[TS.Cell] = []
    for ri, r in enumerate(kept_rows):
        for ci in range(n_cols):
            val = r[ci] if ci < len(r) else ""
            # Year row (typically row with 4-digit years like 1931..1940) marks header.
            is_year_hdr = bool(re.match(r"^(1[6-9]\d{2}|20\d{2})$", val))
            cells.append(TS.Cell(
                row=ri,
                col=ci,
                rowspan=1,
                colspan=1,
                text=val,
                is_blank=(val == ""),
                is_header=is_year_hdr,
            ))

    cid = source_cluster_id or f"rainfall-rescue:{station}"
    ct = TS.CanonicalTable.from_cells(cells, table_id=f"{cid}:{csv_path.stem}")
    return {
        "source_cluster_id": cid,
        "source_kind": "rainfall_rescue_csv",
        "table_id": ct.table_id,
        "page_ref": csv_path.name,
        "n_rows": ct.n_rows,
        "n_cols": ct.n_cols,
        "n_cells": len(ct.cells),
        "n_nonempty": len(ct.nonempty_cells()),
        "n_blank": len(ct.cells) - len(ct.nonempty_cells()),
        "n_numeric": sum(1 for c in ct.nonempty_cells() if TS.is_numeric_cell(c.text)),
        "table": ct.to_json_dict(),
    }


def convert_hisclima_page_xml(
    xml_path: Path,
    source_cluster_id: str,
) -> list[dict[str, Any]]:
    """Convert PAGE-XML `<TableRegion>` elements from HisClima ship logs to Cell-JSON."""
    root = ET.parse(xml_path).getroot()
    records: list[dict[str, Any]] = []
    t_idx = 0
    for tr in root.iter():
        if _local_tag(tr.tag) != "TableRegion":
            continue
        t_idx += 1
        cells: list[TS.Cell] = []
        for tc in tr:
            if _local_tag(tc.tag) != "TableCell":
                continue
            r = int(tc.get("row", "0"))
            c = int(tc.get("col", "0"))
            rs = max(1, int(tc.get("rowSpan", "1") or "1"))
            cs = max(1, int(tc.get("colSpan", "1") or "1"))
            # Collect Unicode text from direct/nested TextEquiv elements, stripping
            # Transkribus inline modality markers (!print, !manuscript, !blank).
            texts: list[str] = []
            for el in tc.iter():
                if _local_tag(el.tag) == "Unicode" and el.text:
                    cleaned = _HISCLIMA_MODALITY_RE.sub("", el.text).strip()
                    if cleaned:
                        texts.append(cleaned)
            text = TS.normalize_cell_text(" ".join(texts))
            cells.append(TS.Cell(
                row=r,
                col=c,
                rowspan=rs,
                colspan=cs,
                text=text,
                is_blank=(text == ""),
            ))
        if cells:
            ct = TS.CanonicalTable.from_cells(cells, table_id=f"{source_cluster_id}-t{t_idx:03d}")
            records.append({
                "source_cluster_id": source_cluster_id,
                "source_kind": "hisclima_page_xml",
                "table_id": ct.table_id,
                "page_ref": xml_path.name,
                "n_rows": ct.n_rows,
                "n_cols": ct.n_cols,
                "n_cells": len(ct.cells),
                "n_nonempty": len(ct.nonempty_cells()),
                "n_blank": len(ct.cells) - len(ct.nonempty_cells()),
                "n_numeric": sum(1 for c in ct.nonempty_cells() if TS.is_numeric_cell(c.text)),
                "table": ct.to_json_dict(),
            })
    return records


def verify_roundtrip(record: dict[str, Any]) -> dict[str, Any]:
    """Verify exact canonical Cell-JSON <-> HTML round-trip identity."""
    ct = TS.CanonicalTable.from_json(record["table"])
    html = ct.to_html()
    res = TS.score_html_against_json(record["table"], html)
    assert res["f1_cell"] == 1.0, f"{record['table_id']}: round-trip F1={res['f1_cell']}"
    assert res["grits_topology"] == 1.0, f"{record['table_id']}: round-trip topo={res['grits_topology']}"
    assert res["teds"] == 1.0, f"{record['table_id']}: round-trip teds={res['teds']}"
    return {
        "table_id": record["table_id"],
        "f1_cell": res["f1_cell"],
        "grits_topology": res["grits_topology"],
        "teds": res["teds"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert and verify ArchiveOCR-Index Tables pilot sources.")
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-index-tables-pilot",
    )
    ap.add_argument("--verify-limit", type=int, default=10, help="Max tables per source for round-trip TEDS check.")
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args(argv)

    summary: dict[str, Any] = {"sources": {}}

    # 1. EEBO-TCP A41827
    a41827_xml = args.cache_dir / "eebo_tcp_a41827" / "A41827.xml"
    if a41827_xml.exists():
        t0 = time.perf_counter()
        recs = convert_tei_xml_tables(a41827_xml, "eebo-tcp:A41827", tcp_id="A41827")
        t_conv = time.perf_counter() - t0
        t1 = time.perf_counter()
        verified = 0
        for rec in recs[: args.verify_limit]:
            # Skip huge >300-cell tables for Zhang-Shasha TEDS speed check only.
            if rec["n_cells"] <= 300:
                verify_roundtrip(rec)
                verified += 1
        t_ver = time.perf_counter() - t1
        summary["sources"]["eebo_tcp_a41827"] = {
            "tables": len(recs),
            "rows": sum(r["n_rows"] for r in recs),
            "cells": sum(r["n_cells"] for r in recs),
            "nonempty_cells": sum(r["n_nonempty"] for r in recs),
            "blank_cells": sum(r["n_blank"] for r in recs),
            "numeric_cells": sum(r["n_numeric"] for r in recs),
            "convert_s": round(t_conv, 4),
            "roundtrip_verified": verified,
            "verify_s": round(t_ver, 4),
            "tables_per_s": round(len(recs) / max(t_conv, 1e-6), 1),
        }

    # 2. Rainfall Rescue
    rr_dir = args.cache_dir / "rainfall_rescue"
    if rr_dir.exists():
        t0 = time.perf_counter()
        rr_recs: list[dict[str, Any]] = []
        for csv_path in sorted(rr_dir.glob("*/TYRain_*.csv")):
            rr_recs.append(convert_rainfall_rescue_csv(csv_path, station=csv_path.parent.name))
        t_conv = time.perf_counter() - t0
        t1 = time.perf_counter()
        verified = 0
        for rec in rr_recs[: args.verify_limit]:
            verify_roundtrip(rec)
            verified += 1
        t_ver = time.perf_counter() - t1
        summary["sources"]["rainfall_rescue"] = {
            "stations": len({r["source_cluster_id"] for r in rr_recs}),
            "tables": len(rr_recs),
            "rows": sum(r["n_rows"] for r in rr_recs),
            "cells": sum(r["n_cells"] for r in rr_recs),
            "nonempty_cells": sum(r["n_nonempty"] for r in rr_recs),
            "blank_cells": sum(r["n_blank"] for r in rr_recs),
            "numeric_cells": sum(r["n_numeric"] for r in rr_recs),
            "convert_s": round(t_conv, 4),
            "roundtrip_verified": verified,
            "verify_s": round(t_ver, 4),
            "tables_per_s": round(len(rr_recs) / max(t_conv, 1e-6), 1),
        }

    # 3. HisClima (if extracted under cache_dir/hisclima)
    hc_dir = args.cache_dir / "hisclima"
    hc_xmls = sorted(hc_dir.rglob("*.xml")) if hc_dir.exists() else []
    if hc_xmls:
        t0 = time.perf_counter()
        hc_recs: list[dict[str, Any]] = []
        for xp in hc_xmls:
            hc_recs.extend(convert_hisclima_page_xml(xp, f"hisclima:{xp.stem}"))
        t_conv = time.perf_counter() - t0
        t1 = time.perf_counter()
        verified = 0
        for rec in hc_recs:
            if verified >= args.verify_limit:
                break
            if rec["n_cells"] <= 300:
                verify_roundtrip(rec)
                verified += 1
        t_ver = time.perf_counter() - t1
        summary["sources"]["hisclima"] = {
            "xml_files": len(hc_xmls),
            "tables": len(hc_recs),
            "rows": sum(r["n_rows"] for r in hc_recs),
            "cells": sum(r["n_cells"] for r in hc_recs),
            "nonempty_cells": sum(r["n_nonempty"] for r in hc_recs),
            "blank_cells": sum(r["n_blank"] for r in hc_recs),
            "numeric_cells": sum(r["n_numeric"] for r in hc_recs),
            "convert_s": round(t_conv, 4),
            "roundtrip_verified": verified,
            "verify_s": round(t_ver, 4),
            "tables_per_s": round(len(hc_recs) / max(t_conv, 1e-6), 1),
        }
    else:
        summary["sources"]["hisclima"] = {
            "status": "fetch_queued",
            "zenodo_record": "7442971",
            "archive": "HisClima.tar.gz",
            "converter_ready": True,
        }

    out = json.dumps(summary, indent=2)
    print(out)
    if args.json_out:
        args.json_out.write_text(out + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
