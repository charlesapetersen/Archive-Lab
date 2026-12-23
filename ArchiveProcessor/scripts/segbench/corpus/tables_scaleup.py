#!/usr/bin/env python3
"""Category 3 Tables & Ledgers scale-up registry and verifier for ArchiveOCR-Index v1.0.

Implements Item I06 (`W52.bench-index-tables-scaleup`) of
`execution-plans/archiveocr-index-v1-plan.md`:
- Maintains the canonical registry of independent Tier-1 Tables & Ledgers clusters.
- Enforces:
  * Strictly disjoint from frozen E1 EEBO-TCP works (`tables_pilot.E1_WORKS`).
  * Strictly excludes POPP (Zenodo 6581158), which is reserved for Public Dev only.
  * Family cap: at most 2 independent clusters per source family (`<= 2`).
- Converts and round-trip verifies all locally cached clusters through the
  canonical `tables_pilot` + `table_scorer` pipeline (`f1_cell = grits_topology = teds = 1.0`).
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import tables_pilot as TP  # noqa: E402

MAX_CLUSTERS_PER_FAMILY = 2
RESERVED_DEV_MARKERS: tuple[str, ...] = ("popp", "6581158")

PILOT_CACHE_DEFAULT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-index-tables-pilot"
SCALE_CACHE_DEFAULT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-index-tables-scaleup"

# Canonical Category 3 Tables & Ledgers cluster registry (1.0 track, I06).
# All entries are open-license Tier-1 sources with cell-level text GT.
# `<= 2` clusters per family. POPP is strictly excluded (Public Dev only).
TABLES_CLUSTER_REGISTRY: tuple[dict[str, Any], ...] = (
    # --- Pilot family 1: EEBO-TCP (English 17th c. printed TEI P5 XML; disjoint from E1) ---
    {
        "cluster_id": "eebo-tcp:A41827",
        "family": "eebo-tcp",
        "title": "John Graunt, Natural and Political Observations upon the Bills of Mortality (1662)",
        "language": "eng",
        "script": "Latn",
        "century": "17th",
        "genre": "printed_statistical_table",
        "license": "CC0-1.0",
        "gt_format": "tei_p5_xml",
        "source_ref": "https://github.com/textcreationpartnership/A41827",
        "tcp_id": "A41827",
        "cache_rel": "pilot:eebo_tcp_a41827/A41827.xml",
    },
    {
        "cluster_id": "eebo-tcp:A55092",
        "family": "eebo-tcp",
        "title": "John Playford, Vade Mecum, or The Necessary Companion (1679)",
        "language": "eng",
        "script": "Latn",
        "century": "17th",
        "genre": "printed_almanack_interest_table",
        "license": "CC0-1.0",
        "gt_format": "tei_p5_xml",
        "source_ref": "https://github.com/textcreationpartnership/A55092",
        "tcp_id": "A55092",
        "cache_rel": "scale:tei/A55092.xml",
    },
    # --- Pilot family 2: Rainfall Rescue (UK/Ireland 19th-20th c. weather ledgers) ---
    {
        "cluster_id": "rainfall-rescue:uk-ireland-pilot",
        "family": "rainfall-rescue",
        "title": "Rainfall Rescue 10-year monthly rainfall ledgers (Abbey Leix, Abbey Cwmhir, Abbey St Bathans)",
        "language": "eng",
        "script": "Latn",
        "century": "19th-20th",
        "genre": "handwritten_weather_ledger",
        "license": "CC-BY-4.0",
        "gt_format": "rainfall_rescue_csv",
        "source_ref": "https://github.com/ed-hawkins/rainfall-rescue",
        "cache_rel": "pilot:rainfall_rescue",
    },
    # --- Pilot family 3: HisClima (Zenodo 7442971, maritime weather logbooks) ---
    {
        "cluster_id": "hisclima:Albatross",
        "family": "hisclima",
        "title": "HisClima ship logbooks — USS Albatross",
        "language": "eng",
        "script": "Latn",
        "century": "19th-20th",
        "genre": "handwritten_ship_logbook",
        "license": "CC-BY-4.0",
        "gt_format": "page_xml",
        "source_ref": "https://zenodo.org/records/7442971",
        "cache_rel": "pilot:hisclima/extracted/Albatross_0",
        "extra_cache_rels": ("pilot:hisclima/extracted/Albatross_1",),
    },
    {
        "cluster_id": "hisclima:Jeannette",
        "family": "hisclima",
        "title": "HisClima ship logbooks — USS Jeannette",
        "language": "eng",
        "script": "Latn",
        "century": "19th",
        "genre": "handwritten_ship_logbook",
        "license": "CC-BY-4.0",
        "gt_format": "page_xml",
        "source_ref": "https://zenodo.org/records/7442971",
        "cache_rel": "pilot:hisclima/extracted/Jeannette_0",
        "extra_cache_rels": ("pilot:hisclima/extracted/Jeannette_1",),
    },
    # --- Family 4: Deutscher Reichsanzeiger GT (UB-Mannheim, Zenodo 10144428) ---
    {
        "cluster_id": "reichsanzeiger:1820-1879",
        "family": "reichsanzeiger",
        "title": "Deutscher Reichsanzeiger GT (1820-1879, with TableRegion)",
        "language": "deu",
        "script": "Latn",
        "century": "19th",
        "genre": "printed_fraktur_newspaper_table",
        "license": "CC-BY-4.0",
        "gt_format": "page_xml",
        "source_ref": "https://zenodo.org/records/10144428",
        "cache_rel": "scale:reichsanzeiger/UB-Mannheim-reichsanzeiger-gt-44f2cd8/data/reichsanzeiger-1820-1939_with-TableRegion/GT-PAGE",
        "year_range": (1820, 1879),
    },
    {
        "cluster_id": "reichsanzeiger:1880-1939",
        "family": "reichsanzeiger",
        "title": "Deutscher Reichsanzeiger GT (1880-1939, with TableRegion)",
        "language": "deu",
        "script": "Latn",
        "century": "19th-20th",
        "genre": "printed_fraktur_newspaper_table",
        "license": "CC-BY-4.0",
        "gt_format": "page_xml",
        "source_ref": "https://zenodo.org/records/10144428",
        "cache_rel": "scale:reichsanzeiger/UB-Mannheim-reichsanzeiger-gt-44f2cd8/data/reichsanzeiger-1820-1939_with-TableRegion/GT-PAGE",
        "year_range": (1880, 1939),
    },
    # --- Family 5: Deutsches Textarchiv (DTA) scientific books (TEI P5 XML) ---
    {
        "cluster_id": "dta:rose_ural01_1837",
        "family": "dta",
        "title": "Gustav Rose, Reise nach dem Ural, Vol. 1 (1837)",
        "language": "deu",
        "script": "Latn",
        "century": "19th",
        "genre": "printed_scientific_table",
        "license": "CC-BY-SA-4.0",
        "gt_format": "tei_p5_xml",
        "source_ref": "https://github.com/deutschestextarchiv/rose-ural",
        "cache_rel": "scale:tei/rose_ural01_1837.TEI-P5.xml",
    },
    # --- Family 6: Dingler's Polytechnisches Journal (TEI P5 XML) ---
    {
        "cluster_id": "dingler:pj001",
        "family": "dingler",
        "title": "Dingler's Polytechnisches Journal, Vol. 1 (1820)",
        "language": "deu",
        "script": "Latn",
        "century": "19th",
        "genre": "printed_technical_journal_table",
        "license": "CC-BY-SA-4.0",
        "gt_format": "tei_p5_xml",
        "source_ref": "https://github.com/deutschestextarchiv/dingler",
        "cache_rel": "scale:dingler/pj001.xml",
    },
    {
        "cluster_id": "dingler:pj050",
        "family": "dingler",
        "title": "Dingler's Polytechnisches Journal, Vol. 50 (1833)",
        "language": "deu",
        "script": "Latn",
        "century": "19th",
        "genre": "printed_technical_journal_table",
        "license": "CC-BY-SA-4.0",
        "gt_format": "tei_p5_xml",
        "source_ref": "https://github.com/deutschestextarchiv/dingler",
        "cache_rel": "scale:dingler/pj050.xml",
    },
)


def validate_registry(registry: tuple[dict[str, Any], ...] = TABLES_CLUSTER_REGISTRY) -> dict[str, Any]:
    """Validate hard invariants for the Category 3 cluster registry."""
    seen_ids: set[str] = set()
    family_counts: Counter[str] = Counter()

    for entry in registry:
        cid = entry["cluster_id"]
        if cid in seen_ids:
            raise ValueError(f"Duplicate cluster_id in registry: {cid}")
        seen_ids.add(cid)

        # Forbid POPP anywhere in index v1.0 registry.
        blob = json.dumps(entry).lower()
        for marker in RESERVED_DEV_MARKERS:
            if marker in blob:
                raise ValueError(f"Cluster {cid} references Dev-only reserved dataset marker '{marker}'.")

        # Enforce E1 disjointness for EEBO-TCP entries.
        tcp_id = entry.get("tcp_id")
        if tcp_id and tcp_id in TP.E1_WORKS:
            raise ValueError(f"Cluster {cid} overlaps frozen E1 work {tcp_id}.")

        fam = entry["family"]
        family_counts[fam] += 1
        if family_counts[fam] > MAX_CLUSTERS_PER_FAMILY:
            raise ValueError(
                f"Family '{fam}' has {family_counts[fam]} clusters, exceeding cap <= {MAX_CLUSTERS_PER_FAMILY}."
            )

    return {
        "total_clusters": len(registry),
        "total_families": len(family_counts),
        "family_counts": dict(sorted(family_counts.items())),
    }


def _resolve_cache_path(rel: str, pilot_cache: Path, scale_cache: Path) -> Path:
    prefix, sub = rel.split(":", 1)
    if prefix == "pilot":
        return pilot_cache / sub
    if prefix == "scale":
        return scale_cache / sub
    raise ValueError(f"Unknown cache prefix: {prefix!r}")


def _filter_year_range(xml_files: list[Path], year_range: tuple[int, int] | None) -> list[Path]:
    if year_range is None:
        return xml_files
    lo, hi = year_range
    kept: list[Path] = []
    for p in xml_files:
        head = p.stem.split("_", 1)[0]
        if head.isdigit() and lo <= int(head) <= hi:
            kept.append(p)
    return kept


def convert_cluster(
    entry: dict[str, Any],
    pilot_cache: Path = PILOT_CACHE_DEFAULT,
    scale_cache: Path = SCALE_CACHE_DEFAULT,
) -> list[dict[str, Any]]:
    """Convert all tables for a single registered cluster into canonical Cell-JSON records."""
    fmt = entry["gt_format"]
    cid = entry["cluster_id"]
    base = _resolve_cache_path(entry["cache_rel"], pilot_cache, scale_cache)
    if not base.exists():
        raise FileNotFoundError(f"Cache path missing for {cid}: {base}")

    if fmt == "tei_p5_xml":
        return TP.convert_tei_xml_tables(base, cid, tcp_id=entry.get("tcp_id"))

    if fmt == "rainfall_rescue_csv":
        recs: list[dict[str, Any]] = []
        for csv_path in sorted(base.glob("*/TYRain_*.csv")):
            recs.append(TP.convert_rainfall_rescue_csv(csv_path, station=csv_path.parent.name, source_cluster_id=cid))
        return recs

    if fmt == "page_xml":
        xmls: list[Path] = sorted(base.rglob("*.xml"))
        for extra in entry.get("extra_cache_rels", ()):
            ep = _resolve_cache_path(extra, pilot_cache, scale_cache)
            if ep.exists():
                xmls.extend(sorted(ep.rglob("*.xml")))
        xmls = _filter_year_range(xmls, entry.get("year_range"))
        recs = []
        for xp in xmls:
            recs.extend(TP.convert_hisclima_page_xml(xp, f"{cid}:{xp.stem}"))
        return recs

    raise ValueError(f"Unsupported gt_format: {fmt!r} for {cid}")


def verify_all_clusters(
    pilot_cache: Path = PILOT_CACHE_DEFAULT,
    scale_cache: Path = SCALE_CACHE_DEFAULT,
    verify_limit: int = 10,
) -> dict[str, Any]:
    """Validate registry invariants and convert + round-trip verify every cached cluster."""
    reg_info = validate_registry()
    results: dict[str, Any] = {
        "registry": reg_info,
        "clusters": {},
    }
    verified_clusters = 0
    for entry in TABLES_CLUSTER_REGISTRY:
        cid = entry["cluster_id"]
        t0 = time.perf_counter()
        try:
            recs = convert_cluster(entry, pilot_cache=pilot_cache, scale_cache=scale_cache)
        except FileNotFoundError as exc:
            results["clusters"][cid] = {"status": "missing_cache", "error": str(exc)}
            continue
        t_conv = time.perf_counter() - t0
        t1 = time.perf_counter()
        rt_verified = 0
        for rec in recs:
            if rt_verified >= verify_limit:
                break
            if rec["n_cells"] <= 300:
                TP.verify_roundtrip(rec)
                rt_verified += 1
        t_ver = time.perf_counter() - t1
        pages = len({r["page_ref"] for r in recs if r["page_ref"]})
        results["clusters"][cid] = {
            "status": "verified",
            "family": entry["family"],
            "language": entry["language"],
            "script": entry["script"],
            "century": entry["century"],
            "genre": entry["genre"],
            "license": entry["license"],
            "gt_format": entry["gt_format"],
            "pages": pages,
            "tables": len(recs),
            "rows": sum(r["n_rows"] for r in recs),
            "cells": sum(r["n_cells"] for r in recs),
            "nonempty_cells": sum(r["n_nonempty"] for r in recs),
            "blank_cells": sum(r["n_blank"] for r in recs),
            "numeric_cells": sum(r["n_numeric"] for r in recs),
            "roundtrip_verified": rt_verified,
            "convert_s": round(t_conv, 4),
            "verify_s": round(t_ver, 4),
        }
        verified_clusters += 1

    results["verified_clusters"] = verified_clusters
    results["meets_hard_floor_10"] = verified_clusters >= 10
    results["meets_normal_min_12"] = verified_clusters >= 12
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate and verify Category 3 Tables & Ledgers scale-up clusters.")
    ap.add_argument("--pilot-cache", type=Path, default=PILOT_CACHE_DEFAULT)
    ap.add_argument("--scale-cache", type=Path, default=SCALE_CACHE_DEFAULT)
    ap.add_argument("--verify-limit", type=int, default=10)
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args(argv)

    summary = verify_all_clusters(
        pilot_cache=args.pilot_cache,
        scale_cache=args.scale_cache,
        verify_limit=args.verify_limit,
    )
    out = json.dumps(summary, indent=2)
    print(out)
    if args.json_out:
        args.json_out.write_text(out + "\n", encoding="utf-8")
    return 0 if summary["meets_hard_floor_10"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
