#!/usr/bin/env python3
"""Validated CLI to register or update a stratum in ArchiveOCRBench atomically.

Updates ArchiveOCRBench/data/world_era_provenance.json (schema_version 2) and
optionally ArchiveOCRBench/data/bench_coverage_plan.json, validates every field
against the canonical public_export enums and public-safety rules, and runs
`ArchiveOCRBench/build.py --validate` before exiting (rolling back on failure).

Example:
    python3 ArchiveOCRBench/register_stratum.py \\
        --id L87 \\
        --region west_europe_americas \\
        --era 1750_1900 \\
        --period-detail "1820s–1840s" \\
        --medium handwriting \\
        --script Latin \\
        --languages English \\
        --kind "Handwritten letters" \\
        --countries GB \\
        --lat 51.5074 \\
        --lon -0.1278 \\
        --place "London, United Kingdom" \\
        --precision provenance \\
        --basis "Publicly licensed archival correspondence held in London."
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import fcntl
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import public_export  # noqa: E402

DEFAULT_REGISTRY = HERE / "data" / "world_era_provenance.json"
DEFAULT_COVERAGE_PLAN = HERE / "data" / "bench_coverage_plan.json"
DEFAULT_MANIFEST = REPO_ROOT / "ArchiveProcessor" / "segbench-results" / "bench-corpus" / "manifest-ext-v1.jsonl"
DEFAULT_BASE_MANIFEST = REPO_ROOT / "ArchiveProcessor" / "segbench-results" / "bench-corpus" / "manifest.jsonl"
DEFAULT_ALLOCATOR_PATH = Path.home() / ".local" / "state" / "archive-autonomous" / "stratum-id-allocator.json"
DEFAULT_KEPT_ROOTS = (
    Path.home() / "Models" / "archive-suite" / "bench-corpus" / "extension-v1" / "kept",
    Path("/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept"),
)
BUILD_PY = HERE / "build.py"

VALID_PRECISIONS = ("provenance", "regional_anchor", "planned_anchor")
VALID_COVERAGE_TIERS = ("1.a", "1.b", "2", "3", "4")
STRATUM_ID_RE = re.compile(r"^[A-Za-z0-9]+$")
COUNTRY_CODE_RE = re.compile(r"^[A-Z]{2}$")

REQUIRED_ON_CREATE = (
    "region",
    "era",
    "period_detail",
    "medium",
    "script",
    "languages",
    "kind",
    "countries",
    "lat",
    "lon",
    "place",
    "precision",
    "basis",
)


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def _dump_json_bytes(doc: dict[str, Any]) -> bytes:
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _parse_countries(raw: str) -> list[str]:
    parts = [part.strip() for part in raw.split(",")]
    if not parts or any(not part for part in parts):
        raise ValueError(f"--countries must be a comma-separated list of ISO-2 codes, got {raw!r}")
    for code in parts:
        if not COUNTRY_CODE_RE.fullmatch(code):
            raise ValueError(
                f"invalid country code {code!r} in --countries (expected two uppercase letters, e.g. GB,US)"
            )
    return parts


def _parse_coord(value: str, name: str, low: float, high: float) -> int | float:
    try:
        num = float(value)
    except ValueError as exc:
        raise ValueError(f"--{name} must be a number, got {value!r}") from exc
    if not math.isfinite(num) or not low <= num <= high:
        raise ValueError(f"--{name} must be finite and within [{low}, {high}], got {value!r}")
    return num


def _validate_coverage_assignment(raw_json: str) -> dict[str, Any]:
    try:
        assignment = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"--coverage-assignment is not valid JSON: {exc}") from exc
    if not isinstance(assignment, dict):
        raise ValueError("--coverage-assignment must be a JSON object")
    tier = assignment.get("tier")
    if tier not in VALID_COVERAGE_TIERS:
        raise ValueError(
            f"--coverage-assignment tier must be one of {VALID_COVERAGE_TIERS}, got {tier!r}"
        )
    for field in ("language_id", "language_name"):
        val = assignment.get(field)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"--coverage-assignment must include non-empty string {field!r}")
    return assignment


def _ordered_entry(fields: dict[str, Any]) -> dict[str, Any]:
    ordered: dict[str, Any] = {}
    key_order = (
        "lon",
        "lat",
        "place",
        "geonames_id",
        "precision",
        "basis",
        "region",
        "era",
        "period_detail",
        "script",
        "languages",
        "kind",
        "corpus",
        "note",
        "countries",
        "medium",
    )
    for key in key_order:
        if key in fields:
            ordered[key] = fields[key]
    return ordered


def _build_entry(args: argparse.Namespace, existing: dict[str, Any] | None) -> dict[str, Any]:
    if existing is None:
        missing = [name for name in REQUIRED_ON_CREATE if getattr(args, name) is None]
        if missing:
            flags = ", ".join(f"--{name.replace('_', '-')}" for name in missing)
            raise ValueError(f"missing required option(s) for new stratum {args.id!r}: {flags}")
        merged: dict[str, Any] = {
            "corpus": "extension",
            "note": "",
        }
    else:
        merged = copy.deepcopy(existing)

    simple_fields = (
        "region",
        "era",
        "period_detail",
        "medium",
        "script",
        "languages",
        "kind",
        "corpus",
        "note",
        "place",
        "precision",
        "basis",
    )
    for field in simple_fields:
        value = getattr(args, field)
        if value is not None:
            merged[field] = value

    if args.countries is not None:
        merged["countries"] = _parse_countries(args.countries)
    if args.lat is not None:
        merged["lat"] = _parse_coord(args.lat, "lat", -60, 85)
    if args.lon is not None:
        merged["lon"] = _parse_coord(args.lon, "lon", -180, 180)
    if args.geonames_id is not None:
        gid = args.geonames_id.strip()
        if not gid:
            raise ValueError("--geonames-id must be non-empty when provided")
        merged["geonames_id"] = gid

    return _ordered_entry(merged)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Register or update a stratum in ArchiveOCRBench/data/world_era_provenance.json atomically.",
    )
    parser.add_argument("--id", help="Stratum ID (alphanumeric, e.g. L87, N120, E26); required unless --reserve is set")
    parser.add_argument(
        "--reserve",
        choices=("L", "N"),
        help="Atomically reserve the next unused L<n> or N<n> stratum ID using flock and exit",
    )
    parser.add_argument(
        "--allocator-path",
        type=Path,
        default=DEFAULT_ALLOCATOR_PATH,
        help=f"Allocator state JSON path for --reserve (default: {DEFAULT_ALLOCATOR_PATH})",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help=f"Extension manifest JSONL scanned by --reserve (default: {DEFAULT_MANIFEST})",
    )
    parser.add_argument(
        "--base-manifest",
        type=Path,
        default=DEFAULT_BASE_MANIFEST,
        help=f"Base manifest JSONL scanned by --reserve (default: {DEFAULT_BASE_MANIFEST})",
    )
    parser.add_argument(
        "--kept-root",
        action="append",
        type=Path,
        default=None,
        help="extension-v1/kept/ directory scanned by --reserve to avoid mirror collisions (repeatable; defaults to ~/Models and Archive Test when using the default allocator)",
    )
    parser.add_argument(
        "--holder",
        default="",
        help="Optional worker/slice label stored alongside a --reserve entry",
    )
    parser.add_argument("--region", choices=sorted(public_export.WORLD_ERA_REGION_IDS), help="Canonical region ID")
    parser.add_argument("--era", choices=sorted(public_export.WORLD_ERA_ERA_IDS), help="Canonical era ID")
    parser.add_argument("--medium", choices=sorted(public_export.WORLD_ERA_MEDIUM_IDS), help="Canonical medium ID")
    parser.add_argument("--period-detail", help="Human-readable date/period detail (e.g. '1820s–1840s')")
    parser.add_argument("--script", help="Script label (e.g. 'Latin', 'Arabic')")
    parser.add_argument("--languages", help="Language label(s) (e.g. 'English', 'French, Latin')")
    parser.add_argument("--kind", help="Document kind description")
    parser.add_argument("--corpus", choices=public_export.WORLD_ERA_CORPORA, help="Corpus bucket (default: extension)")
    parser.add_argument("--note", help="Internal/display note (default: empty string); "
                        "a Tier 2 reference must be disclosed here, e.g. 'Tier 2 reference (<reason>).'")
    parser.add_argument("--countries", help="Comma-separated ISO-2 uppercase country codes (e.g. GB,US)")
    parser.add_argument("--lat", help="Latitude in [-60, 85]")
    parser.add_argument("--lon", help="Longitude in [-180, 180]")
    parser.add_argument("--place", help="Public-safe place name")
    parser.add_argument("--precision", choices=VALID_PRECISIONS, help="Coordinate precision tier")
    parser.add_argument("--basis", help="Public-safe provenance basis")
    parser.add_argument("--geonames-id", help="Optional GeoNames ID string")
    parser.add_argument(
        "--update",
        action="store_true",
        help="Update an existing stratum instead of failing if --id already exists",
    )
    parser.add_argument(
        "--coverage-assignment",
        help="Optional JSON object to insert/update under bench_coverage_plan.json stratum_assignments[id]",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=DEFAULT_REGISTRY,
        help=f"Path to world_era_provenance.json (default: {DEFAULT_REGISTRY})",
    )
    parser.add_argument(
        "--coverage-plan",
        type=Path,
        default=DEFAULT_COVERAGE_PLAN,
        help=f"Path to bench_coverage_plan.json (default: {DEFAULT_COVERAGE_PLAN})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print the resulting entry JSON without writing files or running build.py --validate",
    )
    parser.add_argument(
        "--skip-validate",
        action="store_true",
        help="Skip running build.py --validate after writing (for isolated unit tests)",
    )
    return parser


def run_build_validate() -> None:
    proc = subprocess.run(
        [sys.executable, str(BUILD_PY), "--validate"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"build.py --validate failed (exit {proc.returncode}): {detail}")


def register_stratum(args: argparse.Namespace) -> dict[str, Any]:
    sid = args.id.strip()
    if not STRATUM_ID_RE.fullmatch(sid):
        raise ValueError(f"--id must be alphanumeric, got {args.id!r}")
    args.id = sid

    registry_path: Path = args.registry
    orig_registry_bytes = registry_path.read_bytes()
    registry_doc = json.loads(orig_registry_bytes.decode("utf-8"))
    public_export.validate_world_era_provenance(registry_doc)

    strata = registry_doc["strata"]
    exists = sid in strata
    if exists and not args.update:
        raise ValueError(f"stratum {sid!r} already exists in {registry_path.name}; pass --update to modify it")
    if not exists and args.update:
        raise ValueError(f"stratum {sid!r} does not exist in {registry_path.name}; omit --update to create it")

    entry = _build_entry(args, strata[sid] if exists else None)
    new_registry_doc = copy.deepcopy(registry_doc)
    new_registry_doc["strata"][sid] = entry
    public_export.validate_world_era_provenance(new_registry_doc)

    orig_plan_bytes: bytes | None = None
    new_plan_doc: dict[str, Any] | None = None
    assignment: dict[str, Any] | None = None
    plan_path: Path = args.coverage_plan
    if args.coverage_assignment is not None:
        assignment = _validate_coverage_assignment(args.coverage_assignment)
        orig_plan_bytes = plan_path.read_bytes()
        new_plan_doc = json.loads(orig_plan_bytes.decode("utf-8"))
        assignments = new_plan_doc.get("stratum_assignments")
        if not isinstance(assignments, dict):
            raise ValueError(f"{plan_path.name} is missing a 'stratum_assignments' object")
        if sid in assignments and not args.update:
            raise ValueError(
                f"stratum {sid!r} already exists in {plan_path.name} stratum_assignments; pass --update to modify it"
            )
        assignments[sid] = assignment
        new_plan_doc["updated_date"] = dt.date.today().isoformat()

    result: dict[str, Any] = {"id": sid, "action": "update" if exists else "create", "entry": entry}
    if assignment is not None:
        result["coverage_assignment"] = assignment

    if args.dry_run:
        return result

    _atomic_write_bytes(registry_path, _dump_json_bytes(new_registry_doc))
    wrote_plan = False
    try:
        if new_plan_doc is not None:
            _atomic_write_bytes(plan_path, _dump_json_bytes(new_plan_doc))
            wrote_plan = True
        if not args.skip_validate:
            run_build_validate()
    except Exception:
        _atomic_write_bytes(registry_path, orig_registry_bytes)
        if wrote_plan and orig_plan_bytes is not None:
            _atomic_write_bytes(plan_path, orig_plan_bytes)
        raise

    return result


def _collect_used_prefixed_nums(
    prefix: str,
    *,
    registry_path: Path,
    coverage_plan_path: Path | None,
    manifest_paths: list[Path],
    reservations: dict[str, Any],
    kept_roots: list[Path] | None = None,
) -> set[int]:
    pat = re.compile(rf"^{re.escape(prefix)}([1-9][0-9]*)$")
    used: set[int] = set()

    def _add(sid: Any) -> None:
        if isinstance(sid, str):
            m = pat.fullmatch(sid.strip())
            if m:
                used.add(int(m.group(1)))

    if registry_path.is_file():
        doc = json.loads(registry_path.read_text(encoding="utf-8"))
        for sid in (doc.get("strata") or {}):
            _add(sid)

    if coverage_plan_path is not None and coverage_plan_path.is_file():
        plan = json.loads(coverage_plan_path.read_text(encoding="utf-8"))
        for sid in (plan.get("stratum_assignments") or {}):
            _add(sid)
        withdrawn = ((plan.get("policy") or {}).get("exclusions") or {}).get("withdrawn_strata") or []
        for sid in withdrawn:
            _add(sid)

    for mpath in manifest_paths:
        if not mpath.is_file():
            continue
        with mpath.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                _add(rec.get("stratum"))

    for sid in reservations:
        _add(sid)

    for kroot in kept_roots or ():
        if not kroot.is_dir():
            continue
        try:
            for entry in kroot.iterdir():
                _add(entry.name)
        except OSError:
            continue

    return used


def reserve_stratum_id(
    prefix: str,
    *,
    allocator_path: Path = DEFAULT_ALLOCATOR_PATH,
    registry_path: Path = DEFAULT_REGISTRY,
    coverage_plan_path: Path | None = DEFAULT_COVERAGE_PLAN,
    manifest_paths: list[Path] | None = None,
    kept_roots: list[Path] | None = None,
    holder: str = "",
) -> dict[str, Any]:
    """Atomically reserve the next free L<n> or N<n> ID using fcntl.flock."""
    if prefix not in ("L", "N"):
        raise ValueError(f"--reserve prefix must be 'L' or 'N', got {prefix!r}")
    manifests = manifest_paths if manifest_paths is not None else [DEFAULT_MANIFEST, DEFAULT_BASE_MANIFEST]
    effective_kept_roots = (
        list(DEFAULT_KEPT_ROOTS)
        if kept_roots is None and allocator_path == DEFAULT_ALLOCATOR_PATH
        else list(kept_roots or ())
    )
    allocator_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = allocator_path.with_suffix(allocator_path.suffix + ".lock")
    with lock_path.open("a+", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            if allocator_path.is_file() and allocator_path.stat().st_size > 0:
                state = json.loads(allocator_path.read_text(encoding="utf-8"))
                if not isinstance(state, dict):
                    state = {"schema_version": 1, "reservations": {}}
            else:
                state = {"schema_version": 1, "reservations": {}}
            reservations = state.setdefault("reservations", {})
            if not isinstance(reservations, dict):
                reservations = {}
                state["reservations"] = reservations

            used = _collect_used_prefixed_nums(
                prefix,
                registry_path=registry_path,
                coverage_plan_path=coverage_plan_path,
                manifest_paths=manifests,
                reservations=reservations,
                kept_roots=effective_kept_roots,
            )
            next_num = max(used, default=0) + 1
            reserved_id = f"{prefix}{next_num}"
            now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            reservations[reserved_id] = {
                "prefix": prefix,
                "reserved_utc": now_utc,
                "pid": os.getpid(),
                "holder": holder,
            }
            state["schema_version"] = 1
            state["updated_utc"] = now_utc
            _atomic_write_bytes(allocator_path, _dump_json_bytes(state))
            return {
                "reserved_id": reserved_id,
                "prefix": prefix,
                "reserved_utc": now_utc,
                "allocator_path": str(allocator_path),
            }
        finally:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.reserve:
        try:
            res = reserve_stratum_id(
                args.reserve,
                allocator_path=args.allocator_path,
                registry_path=args.registry,
                coverage_plan_path=args.coverage_plan,
                manifest_paths=[args.manifest, args.base_manifest],
                kept_roots=args.kept_root,
                holder=args.holder,
            )
        except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
            print(f"register_stratum error: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if not args.id:
        parser.error("--id is required unless --reserve is specified")
    try:
        result = register_stratum(args)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"register_stratum error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
