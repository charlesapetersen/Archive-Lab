#!/usr/bin/env python3
"""Deterministic fetch, SHA-256 verification, and disjointness checker for ArchiveOCR-Dev v1.0.

Implements Section 5.3 of `execution-plans/archiveocr-index-v1-plan.md`:
- Verifies all dev sources use open CC0/CC-BY licenses only.
- Verifies strict disjointness of works, source IDs, URLs, and SHA-256 hashes
  against `manifest-ext-v1.jsonl`, `strata_index_meta.json`, `E1_WORKS`, and
  the Category 3 tables pilot (`A41827`).
- Enforces that POPP is restricted strictly to Category 3 Public Dev.
- Provides deterministic offline SHA-256 verification (`--verify-only`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
DEFAULT_MANIFEST = HERE / "dev_manifest.json"
DEFAULT_EXT_MANIFEST = REPO_ROOT / "ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl"
DEFAULT_STRATA_META = REPO_ROOT / "ArchiveOCRBench/data/strata_index_meta.json"

ALLOWED_LICENSES = frozenset({"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "PDM-1.0"})
E1_WORKS = frozenset({"A28355", "A48974", "A55526", "A58271", "A95508"})
TABLES_PILOT_WORKS = frozenset({"A41827"})
FORBIDDEN_HOLDOUT_IDS = E1_WORKS | TABLES_PILOT_WORKS
_EEBO_ID_RE = re.compile(r"\bA\d{5}\b", re.I)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(path: Path = DEFAULT_MANIFEST) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def iter_sources(manifest: dict[str, Any]):
    for cat_key, cat in manifest.get("categories", {}).items():
        for src in cat.get("sources", []):
            yield cat_key, cat, src


def validate_manifest_schema(manifest: dict[str, Any]) -> list[str]:
    """Validate structure, page budget, licensing, and POPP placement."""
    errors: list[str] = []
    cats = manifest.get("categories", {})
    if len(cats) != 6:
        errors.append(f"Expected 6 categories, found {len(cats)}")

    total_pages = 0
    seen_ids: set[str] = set()
    for cat_key, cat, src in iter_sources(manifest):
        sid = src.get("source_id", "")
        if not sid:
            errors.append(f"{cat_key}: missing source_id")
        elif sid in seen_ids:
            errors.append(f"Duplicate source_id: {sid}")
        seen_ids.add(sid)

        lic = src.get("license", "")
        if lic not in ALLOWED_LICENSES:
            errors.append(f"{sid}: license {lic!r} not in allowed open licenses {sorted(ALLOWED_LICENSES)}")

        pc = int(src.get("page_count", 0))
        if pc <= 0:
            errors.append(f"{sid}: page_count must be > 0, got {pc}")
        total_pages += pc

        is_popp = "popp" in sid.lower() or "popp" in str(src.get("archive", "")).lower() or "popp" in str(src.get("url", "")).lower()
        if is_popp and cat_key != "3_tables_ledgers":
            errors.append(f"{sid}: POPP source allowed in 3_tables_ledgers dev only, found in {cat_key}")

        if src.get("sha256") is not None:
            digest = str(src["sha256"])
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                errors.append(f"{sid}: invalid sha256 pin {digest!r}")

    for cat_key, cat in cats.items():
        n_src = len(cat.get("sources", []))
        if not (1 <= n_src <= 2):
            errors.append(f"{cat_key}: expected 1-2 sources, found {n_src}")

    declared_total = manifest.get("total_pages")
    if declared_total != total_pages:
        errors.append(f"Declared total_pages={declared_total} does not match sum={total_pages}")
    if not (100 <= total_pages <= 120):
        errors.append(f"total_pages={total_pages} outside target range [100, 120]")
    return errors


def check_disjointness(
    manifest: dict[str, Any],
    ext_manifest_path: Path = DEFAULT_EXT_MANIFEST,
    strata_meta_path: Path = DEFAULT_STRATA_META,
) -> dict[str, Any]:
    """Check strict disjointness against holdout manifests, E1 works, and tables pilot."""
    errors: list[str] = []
    holdout_sources: set[str] = set()
    holdout_urls: set[str] = set()
    holdout_hashes: set[str] = set()
    holdout_eebo: set[str] = set(FORBIDDEN_HOLDOUT_IDS)

    if ext_manifest_path.exists():
        for line in ext_manifest_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("source"):
                holdout_sources.add(str(row["source"]).lower())
            for ufield in ("work_url", "reference_url", "edition_url", "item_url"):
                u = row.get(ufield)
                if u:
                    holdout_urls.add(str(u).rstrip("/").lower())
                    for m in _EEBO_ID_RE.findall(str(u)):
                        holdout_eebo.add(m.upper())
            for hfield in ("image_sha256", "source_pdf_sha256", "reference_xml_sha256", "truth_sha256"):
                hv = row.get(hfield)
                if hv:
                    holdout_hashes.add(str(hv).lower())
            for m in _EEBO_ID_RE.findall(str(row.get("source", ""))):
                holdout_eebo.add(m.upper())

    holdout_clusters: set[str] = set()
    if strata_meta_path.exists():
        meta = json.loads(strata_meta_path.read_text(encoding="utf-8"))
        for cid in meta.get("clusters", {}):
            holdout_clusters.add(str(cid).lower())
            for m in _EEBO_ID_RE.findall(str(cid)):
                holdout_eebo.add(m.upper())

    checked = 0
    for cat_key, _cat, src in iter_sources(manifest):
        checked += 1
        sid = str(src.get("source_id", ""))
        wid = str(src.get("work_id", ""))
        url = str(src.get("url", "")).rstrip("/").lower()
        sha = src.get("sha256")

        if sid.lower() in holdout_sources or wid.lower() in holdout_sources:
            errors.append(f"{sid}: source_id/work_id overlaps holdout manifest-ext-v1")
        if sid.lower() in holdout_clusters or wid.lower() in holdout_clusters:
            errors.append(f"{sid}: overlaps strata_index_meta.json cluster")
        if url and url in holdout_urls:
            errors.append(f"{sid}: URL overlaps holdout manifest-ext-v1: {url}")
        if sha and str(sha).lower() in holdout_hashes:
            errors.append(f"{sid}: sha256 overlaps holdout manifest-ext-v1: {sha}")
        for m in _EEBO_ID_RE.findall(f"{sid} {wid} {url}"):
            if m.upper() in holdout_eebo:
                errors.append(f"{sid}: EEBO-TCP work {m.upper()} overlaps E1/holdout/tables-pilot")

    return {
        "ok": len(errors) == 0,
        "checked_sources": checked,
        "holdout_sources_count": len(holdout_sources),
        "holdout_eebo_ids": sorted(holdout_eebo),
        "holdout_hashes_count": len(holdout_hashes),
        "errors": errors,
    }


def verify_local_files(
    manifest: dict[str, Any],
    dest_dir: Path,
    *,
    strict: bool = False,
) -> dict[str, Any]:
    """Verify SHA-256 hashes of downloaded dev source archives in `dest_dir`."""
    verified = 0
    unpinned = 0
    missing = 0
    mismatches: list[str] = []
    missing_ids: list[str] = []

    for _cat_key, _cat, src in iter_sources(manifest):
        sid = src["source_id"]
        expected = src.get("sha256")
        if not expected:
            unpinned += 1
            if strict:
                mismatches.append(f"{sid}: missing sha256 pin (strict mode)")
            continue
        candidate = dest_dir / f"{sid}.tar.gz"
        if not candidate.exists():
            candidate = dest_dir / sid
        if not candidate.exists():
            missing += 1
            missing_ids.append(sid)
            continue
        actual = sha256_file(candidate)
        if actual.lower() != str(expected).lower():
            mismatches.append(f"{sid}: sha256 mismatch expected={expected} actual={actual}")
        else:
            verified += 1

    ok = (len(mismatches) == 0) and (missing == 0 if strict else True)
    return {
        "ok": ok,
        "dest_dir": str(dest_dir),
        "verified": verified,
        "unpinned": unpinned,
        "missing": missing,
        "missing_ids": missing_ids,
        "mismatches": mismatches,
    }


def build_fetch_plan(manifest: dict[str, Any], dest_dir: Path) -> dict[str, Any]:
    entries = []
    for cat_key, _cat, src in iter_sources(manifest):
        entries.append({
            "source_id": src["source_id"],
            "category": cat_key,
            "license": src["license"],
            "page_count": src["page_count"],
            "url": src["url"],
            "sha256": src.get("sha256"),
            "fetch_status": src.get("fetch_status", "awaiting_fetch"),
            "dest_path": str(dest_dir / f"{src['source_id']}.tar.gz"),
        })
    return {
        "harness_name": manifest.get("harness_name"),
        "total_pages": manifest.get("total_pages"),
        "source_count": len(entries),
        "entries": entries,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="ArchiveOCR-Dev v1.0 fetch, hash verify & disjointness CLI.")
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument(
        "--dest",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-index-dev-harness/data",
    )
    ap.add_argument("--dry-run", action="store_true", help="Print deterministic fetch plan without network access.")
    ap.add_argument("--check-disjoint", action="store_true", help="Check strict disjointness against holdout manifests.")
    ap.add_argument("--verify-only", action="store_true", help="Verify local archive SHA-256 pins offline.")
    ap.add_argument("--strict", action="store_true", help="Fail closed on unpinned hashes or missing files.")
    ap.add_argument("--ext-manifest", type=Path, default=DEFAULT_EXT_MANIFEST)
    ap.add_argument("--strata-meta", type=Path, default=DEFAULT_STRATA_META)
    args = ap.parse_args(argv)

    manifest = load_manifest(args.manifest)
    schema_errors = validate_manifest_schema(manifest)
    if schema_errors:
        print(json.dumps({"ok": False, "schema_errors": schema_errors}, indent=2))
        return 1

    out: dict[str, Any] = {"ok": True, "schema_ok": True}
    exit_code = 0

    if args.check_disjoint or (not args.dry_run and not args.verify_only):
        dj = check_disjointness(manifest, args.ext_manifest, args.strata_meta)
        out["disjointness"] = dj
        if not dj["ok"]:
            out["ok"] = False
            exit_code = 1

    if args.verify_only:
        vr = verify_local_files(manifest, args.dest, strict=args.strict)
        out["verify"] = vr
        if not vr["ok"]:
            out["ok"] = False
            exit_code = 1

    if args.dry_run or (not args.check_disjoint and not args.verify_only):
        out["fetch_plan"] = build_fetch_plan(manifest, args.dest)

    print(json.dumps(out, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
