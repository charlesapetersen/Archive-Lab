#!/usr/bin/env python3
"""Validated, atomic post-staging freeze orchestrator for ArchiveOCRBench extension strata.

Given a staged directory (`source-pairs.jsonl` + `pages/<source>__<page_id>.{ext,txt}`) and
freeze metadata (`--meta <json>`), this script atomically:
  1. Verifies every staged page image and truth file against `source-pairs.jsonl` SHA-256s.
  2. Runs `churro_audit_stream.py` and aborts on manifest duplicates, intra-draw duplicates,
     or unacknowledged CHURRO-DS overlap (unless `allow_churro_overlap` is explicitly set).
  3. Mirrors all staged files to both the primary backed-up kept root
     (`~/Models/archive-suite/bench-corpus/extension-v1/kept/<ID>/`) and the Archive Test mirror
     (`/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/<ID>/`),
     verifying SHA-256 on every copied file (gracefully skippable when Archive Test is unmounted
     if `--allow-archive-unmounted` is passed).
  4. Atomically appends staged rows to `manifest-ext-v1.jsonl`, updates `gt_review.json`
     (with computed `gt_integrity.draw_digest(rows)` and optional script SHA-256 pin), calls
     `ArchiveOCRBench/register_stratum.py`, runs `ArchiveOCRBench/build_strata_index_meta.py`,
     and runs validation checks (`test_gt_integrity.py`, `test_extension_manifest.py`,
     `ArchiveOCRBench/build.py --validate`).
  5. Rolls back ALL file writes and mirrored kept directories cleanly on any failure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import churro_audit_stream as cas  # noqa: E402
import gt_integrity as gt  # noqa: E402

RESULTS = REPO / "ArchiveProcessor" / "segbench-results" / "bench-corpus"
DEFAULT_MANIFEST = RESULTS / "manifest-ext-v1.jsonl"
DEFAULT_BASE_MANIFEST = RESULTS / "manifest.jsonl"
DEFAULT_GT_REVIEW = HERE / "gt_review.json"
DEFAULT_LOCAL_KEPT_ROOT = Path.home() / "Models" / "archive-suite" / "bench-corpus" / "extension-v1" / "kept"
DEFAULT_ARCHIVE_KEPT_ROOT = Path("/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept")
DEFAULT_REGISTRY = REPO / "ArchiveOCRBench" / "data" / "world_era_provenance.json"
DEFAULT_COVERAGE_PLAN = REPO / "ArchiveOCRBench" / "data" / "bench_coverage_plan.json"
REGISTER_SCRIPT = REPO / "ArchiveOCRBench" / "register_stratum.py"
BUILD_INDEX_META_SCRIPT = REPO / "ArchiveOCRBench" / "build_strata_index_meta.py"
BUILD_BENCH_SCRIPT = REPO / "ArchiveOCRBench" / "build.py"
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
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


def _verify_staged_files(stage_dir: Path, rows: list[dict[str, Any]], stratum: str) -> list[tuple[Path, str]]:
    """Verify staged source-pairs.jsonl and pages/ files match recorded SHA-256 digests."""
    if len(rows) < gt.MIN_PAGES:
        raise ValueError(f"{stratum}: expected at least {gt.MIN_PAGES} pages, found {len(rows)}")
    pages_dir = stage_dir / "pages"
    if not pages_dir.is_dir():
        raise FileNotFoundError(f"missing staged pages directory: {pages_dir}")

    verified: list[tuple[Path, str]] = []
    pairs_path = stage_dir / "source-pairs.jsonl"
    verified.append((pairs_path, _sha256_file(pairs_path)))

    for row in rows:
        if row.get("stratum") != stratum:
            raise ValueError(f"row stratum mismatch: expected {stratum!r}, got {row.get('stratum')!r}")
        img_path = cas.find_page_file(pages_dir, row, IMAGE_EXTS)
        txt_path = cas.find_page_file(pages_dir, row, (".txt",))
        actual_img = _sha256_file(img_path)
        actual_txt = _sha256_file(txt_path)
        if row.get("image_sha256") != actual_img:
            raise ValueError(f"{row['page_id']}: staged image_sha256 mismatch ({actual_img} != {row.get('image_sha256')})")
        if row.get("truth_sha256") != actual_txt:
            raise ValueError(f"{row['page_id']}: staged truth_sha256 mismatch ({actual_txt} != {row.get('truth_sha256')})")
        verified.append((img_path, actual_img))
        verified.append((txt_path, actual_txt))
    return verified


def _check_stratum_not_taken(
    stratum: str,
    *,
    local_kept_root: Path,
    archive_kept_root: Path | None,
    archive_mounted: bool,
    manifest_path: Path,
    gt_review_path: Path,
    registry_path: Path,
    allow_update: bool,
) -> None:
    """Reject collisions with existing kept/ mirrors or registered stratum metadata up front."""
    local_dest = local_kept_root / stratum
    if local_dest.exists():
        raise FileExistsError(
            f"stratum ID {stratum} already exists in local kept root: {local_dest} "
            "(never overwrite or delete a pre-existing kept/ directory; pick the next free ID)"
        )
    if archive_kept_root is not None and archive_mounted:
        archive_dest = archive_kept_root / stratum
        if archive_dest.exists():
            raise FileExistsError(
                f"stratum ID {stratum} already exists in Archive Test kept root: {archive_dest} "
                "(never overwrite or delete a pre-existing kept/ directory; pick the next free ID)"
            )
    if not allow_update:
        if manifest_path.exists():
            with manifest_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    if json.loads(line).get("stratum") == stratum:
                        raise ValueError(
                            f"stratum ID {stratum} already exists in {manifest_path.name}; "
                            "pick the next free ID"
                        )
        if gt_review_path.exists():
            review_doc = json.loads(gt_review_path.read_text(encoding="utf-8"))
            if stratum in (review_doc.get("strata") or {}):
                raise ValueError(
                    f"stratum ID {stratum} already exists in {gt_review_path.name}; "
                    "pick the next free ID"
                )
        if registry_path.exists():
            reg_doc = json.loads(registry_path.read_text(encoding="utf-8"))
            strata_node = reg_doc.get("strata")
            if isinstance(strata_node, dict) and stratum in strata_node:
                raise ValueError(
                    f"stratum ID {stratum} already exists in {registry_path.name}; "
                    "pick the next free ID"
                )
            if isinstance(strata_node, list) and any(
                isinstance(item, dict) and item.get("id") == stratum for item in strata_node
            ):
                raise ValueError(
                    f"stratum ID {stratum} already exists in {registry_path.name}; "
                    "pick the next free ID"
                )


def _mirror_stage_verified(
    stage_dir: Path,
    dest_stratum_dir: Path,
    verified_files: list[tuple[Path, str]],
) -> dict[str, Any]:
    """Copy staged files to dest_stratum_dir atomically and verify SHA-256 of every copy."""
    if dest_stratum_dir.exists():
        raise FileExistsError(f"destination kept directory already exists: {dest_stratum_dir}")
    dest_stratum_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=f".freeze-{dest_stratum_dir.name}-", dir=str(dest_stratum_dir.parent)))
    try:
        copied = 0
        total_bytes = 0
        for src_path, expected_sha in verified_files:
            rel = src_path.relative_to(stage_dir)
            dst_path = tmp_dir / rel
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, dst_path)
            actual_sha = _sha256_file(dst_path)
            if actual_sha != expected_sha:
                raise IOError(f"mirror SHA-256 mismatch for {dst_path}: {actual_sha} != {expected_sha}")
            copied += 1
            total_bytes += dst_path.stat().st_size
        os.replace(tmp_dir, dest_stratum_dir)
        return {"dest": str(dest_stratum_dir), "files_verified": copied, "bytes": total_bytes}
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise


def _check_audit_gate(audit: dict[str, Any], *, allow_churro_overlap: bool) -> None:
    """Abort freeze on manifest duplicates, intra-draw duplicates, or unacknowledged CHURRO overlap."""
    mdups = audit.get("manifest_duplicates") or {}
    dup_total = sum(len(mdups.get(k) or []) for k in ("image", "truth", "page_id"))
    if dup_total > 0:
        raise ValueError(f"CHURRO audit found {dup_total} manifest duplicate(s): {mdups}")

    intradraw = audit.get("intradraw_matches") or []
    if intradraw:
        raise ValueError(f"CHURRO audit found {len(intradraw)} intra-draw duplicate(s): {intradraw[:3]}")

    if not allow_churro_overlap:
        img_hits = audit.get("image_byte_sha256_hits") or []
        held_hits = audit.get("heldout_matches") or []
        passage_hits = int(audit.get("passage_hit_count") or 0)
        if img_hits or held_hits or passage_hits > 0:
            raise ValueError(
                f"CHURRO-DS overlap detected (image_hits={len(img_hits)}, heldout_matches={len(held_hits)}, "
                f"passage_hits={passage_hits}). Charter check 2 allows a scoped exclusion: if the scans and "
                "human-verified text come from the original upstream deposit (never CHURRO-DS's cleaned bundle), "
                "record the overlap in the contamination note, exclude every CHURRO-DS-trained model from scoring "
                "the stratum, and rerun with --allow-churro-overlap. `churro_audit_stream.py --precheck` shows "
                "which subsets matched. Otherwise reject the draw."
            )


def _run_register_cli(
    stratum: str,
    reg_cfg: dict[str, Any],
    *,
    registry_path: Path,
    coverage_plan_path: Path,
) -> dict[str, Any]:
    cmd = [
        sys.executable,
        str(REGISTER_SCRIPT),
        "--id", stratum,
        "--registry", str(registry_path),
        "--coverage-plan", str(coverage_plan_path),
        "--skip-validate",
    ]
    flag_map = (
        ("region", "--region"),
        ("era", "--era"),
        ("period_detail", "--period-detail"),
        ("medium", "--medium"),
        ("script", "--script"),
        ("languages", "--languages"),
        ("kind", "--kind"),
        ("corpus", "--corpus"),
        ("note", "--note"),
        ("place", "--place"),
        ("precision", "--precision"),
        ("basis", "--basis"),
        ("geonames_id", "--geonames-id"),
    )
    for key, flag in flag_map:
        if key in reg_cfg and reg_cfg[key] is not None:
            cmd.extend([flag, str(reg_cfg[key])])
    if "countries" in reg_cfg and reg_cfg["countries"] is not None:
        countries = reg_cfg["countries"]
        val = ",".join(countries) if isinstance(countries, list) else str(countries)
        cmd.extend(["--countries", val])
    if "lat" in reg_cfg and reg_cfg["lat"] is not None:
        cmd.extend(["--lat", str(reg_cfg["lat"])])
    if "lon" in reg_cfg and reg_cfg["lon"] is not None:
        cmd.extend(["--lon", str(reg_cfg["lon"])])
    if reg_cfg.get("update"):
        cmd.append("--update")
    if reg_cfg.get("coverage_assignment") is not None:
        ca = reg_cfg["coverage_assignment"]
        cmd.extend(["--coverage-assignment", ca if isinstance(ca, str) else json.dumps(ca, ensure_ascii=False)])

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"register_stratum.py failed (exit {proc.returncode}): {detail}")
    return json.loads(proc.stdout)


def _run_validation_suite() -> list[str]:
    checks = [
        ("test_gt_integrity", [sys.executable, "-m", "unittest", "test_gt_integrity.py"], HERE),
        ("test_extension_manifest", [sys.executable, "-m", "unittest", "test_extension_manifest.py"], HERE),
        ("build_validate", [sys.executable, str(BUILD_BENCH_SCRIPT), "--validate"], REPO),
    ]
    passed: list[str] = []
    for name, cmd, cwd in checks:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            raise RuntimeError(f"validation check {name!r} failed (exit {proc.returncode}): {detail}")
        passed.append(name)
    return passed


def freeze_stratum(
    stage_dir: Path,
    meta: dict[str, Any],
    *,
    stratum_override: str = "",
    audit_out: Path | None = None,
    allow_churro_overlap: bool = False,
    skip_heldout_perceptual: bool = False,
    require_heldout_perceptual: bool = False,
    local_index_root: Path | None = None,
    archive_root: Path = cas.DEFAULT_ARCHIVE_ROOT,
    expected_shards: int | None = cas.EXPECTED_SHARDS,
    local_kept_root: Path = DEFAULT_LOCAL_KEPT_ROOT,
    archive_kept_root: Path | None = DEFAULT_ARCHIVE_KEPT_ROOT,
    allow_archive_unmounted: bool = False,
    manifest_path: Path = DEFAULT_MANIFEST,
    base_manifest_path: Path = DEFAULT_BASE_MANIFEST,
    gt_review_path: Path = DEFAULT_GT_REVIEW,
    registry_path: Path = DEFAULT_REGISTRY,
    coverage_plan_path: Path = DEFAULT_COVERAGE_PLAN,
    skip_index_meta: bool = False,
    skip_validation: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Execute the full validated atomic freeze pipeline with rollback on failure."""
    rows = cas.load_stage_rows(stage_dir)
    inferred_strata = {str(r.get("stratum") or "") for r in rows}
    if len(inferred_strata) != 1 or not next(iter(inferred_strata)):
        raise ValueError(f"staged rows must share one non-empty stratum ID, got {sorted(inferred_strata)}")
    stratum = stratum_override or meta.get("stratum") or next(iter(inferred_strata))
    verified_files = _verify_staged_files(stage_dir, rows, stratum)
    digest = gt.draw_digest(rows)

    audit_cfg = meta.get("churro_audit") or {}
    eff_allow_overlap = allow_churro_overlap or bool(audit_cfg.get("allow_churro_overlap", False))
    eff_skip_heldout = skip_heldout_perceptual or bool(audit_cfg.get("skip_heldout_perceptual", False))
    eff_req_heldout = require_heldout_perceptual or bool(audit_cfg.get("require_heldout_perceptual", False))
    eff_audit_out = audit_out or (Path(audit_cfg["audit_out"]) if audit_cfg.get("audit_out") else None)

    audit = cas.run_local_audit(
        stage_dir,
        stratum=stratum,
        draw_sha256=digest,
        identifiers_pattern=str(audit_cfg.get("identifiers") or ""),
        language_name=str(audit_cfg.get("language") or ""),
        script_regex=str(audit_cfg.get("script_regex") or ""),
        extra_image_sha256=list(audit_cfg.get("extra_image_sha256") or []),
        local_index_root=local_index_root,
        archive_root=archive_root,
        skip_heldout_perceptual=eff_skip_heldout,
        require_heldout_perceptual=eff_req_heldout,
        manifests=[base_manifest_path, manifest_path],
        expected_shards=expected_shards,
    )
    _check_audit_gate(audit, allow_churro_overlap=eff_allow_overlap)

    gt_cfg = meta.get("gt_review")
    if gt_cfg is not None:
        if not isinstance(gt_cfg, dict):
            raise ValueError("meta.gt_review must be a JSON object when provided")
        if gt_cfg.get("gt_origin") not in gt.GT_ORIGINS or not str(gt_cfg.get("publisher") or "").strip():
            raise ValueError("meta.gt_review requires valid gt_origin and non-empty publisher")
        if not str(gt_cfg.get("url_field") or "").strip():
            raise ValueError("meta.gt_review requires non-empty url_field")
        if not (gt_cfg.get("host") or gt_cfg.get("hosts_by_source")):
            raise ValueError("meta.gt_review requires host or hosts_by_source")
        script_name = gt_cfg.get("script")
        if script_name:
            script_path = HERE / script_name
            if not script_path.is_file():
                raise FileNotFoundError(f"meta.gt_review script not found: {script_path}")
            gt.check_builder(script_path.read_bytes(), script_name)

    archive_mounted = False
    if archive_kept_root is not None:
        # Consider the archive volume mounted if the root or its mount parent exists.
        anchor = archive_kept_root
        while not anchor.exists() and anchor != anchor.parent:
            anchor = anchor.parent
        archive_mounted = archive_kept_root.exists() or (
            str(archive_kept_root).startswith("/Volumes/") and Path(*archive_kept_root.parts[:3]).exists()
        ) or (not str(archive_kept_root).startswith("/Volumes/") and anchor.exists())

    if archive_kept_root is not None and not archive_mounted and not allow_archive_unmounted:
        raise FileNotFoundError(
            f"Archive Test mirror is not mounted ({archive_kept_root}); mount /Volumes/Archive Test "
            "or pass --allow-archive-unmounted to mirror to local ~/Models only."
        )

    reg_cfg_check = meta.get("register")
    allow_update = bool(isinstance(reg_cfg_check, dict) and reg_cfg_check.get("update"))
    _check_stratum_not_taken(
        stratum,
        local_kept_root=local_kept_root,
        archive_kept_root=archive_kept_root,
        archive_mounted=archive_mounted,
        manifest_path=manifest_path,
        gt_review_path=gt_review_path,
        registry_path=registry_path,
        allow_update=allow_update,
    )

    summary: dict[str, Any] = {
        "status": "dry_run" if dry_run else "ok",
        "stratum": stratum,
        "pages": len(rows),
        "draw_sha256": digest,
        "audit_fast_index_used": audit.get("fast_index_used", False),
        "audit_peak_rss_mb": audit.get("peak_rss_mb"),
        "audit_heldout_skipped": audit.get("heldout_perceptual_skipped"),
        "archive_mirror_mounted": archive_mounted,
    }
    if dry_run:
        return summary

    # Prepare rollback snapshots before mutating anything on disk.
    created_dirs: list[Path] = []
    file_backups: list[tuple[Path, bytes | None]] = []
    tracked_paths = [manifest_path, gt_review_path, registry_path, coverage_plan_path]
    index_meta_json = REPO / "ArchiveOCRBench" / "data" / "strata_index_meta.json"
    ai_targets_json = REPO / "ArchiveOCRBench" / "data" / "ai_index_targets.json"
    if not skip_index_meta:
        tracked_paths.extend([index_meta_json, ai_targets_json])
    if eff_audit_out is not None:
        tracked_paths.append(eff_audit_out)

    for p in tracked_paths:
        file_backups.append((p, p.read_bytes() if p.exists() else None))

    try:
        if eff_audit_out is not None:
            _atomic_write_bytes(
                eff_audit_out,
                (json.dumps(audit, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
            )

        # 1) Mirror staged files to local ~/Models kept root and Archive Test mirror with SHA-256 verification.
        local_dest = local_kept_root / stratum
        local_mirror = _mirror_stage_verified(stage_dir, local_dest, verified_files)
        created_dirs.append(local_dest)
        summary["local_mirror"] = local_mirror

        if archive_kept_root is not None and archive_mounted:
            archive_dest = archive_kept_root / stratum
            archive_mirror = _mirror_stage_verified(stage_dir, archive_dest, verified_files)
            created_dirs.append(archive_dest)
            summary["archive_mirror"] = archive_mirror
        else:
            summary["archive_mirror"] = {"skipped": True, "reason": "archive_unmounted"}

        # 2) Append rows to manifest-ext-v1.jsonl atomically.
        existing_manifest = manifest_path.read_text(encoding="utf-8") if manifest_path.exists() else ""
        if existing_manifest and not existing_manifest.endswith("\n"):
            existing_manifest += "\n"
        appended = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        _atomic_write_bytes(manifest_path, (existing_manifest + appended).encode("utf-8"))

        # 3) Update gt_review.json atomically.
        if gt_cfg is not None:
            review_doc = json.loads(gt_review_path.read_text(encoding="utf-8"))
            strata_map = review_doc.setdefault("strata", {})
            entry = {k: v for k, v in gt_cfg.items() if k != "script"}
            entry["sha256"] = digest
            strata_map[stratum] = entry
            script_name = gt_cfg.get("script")
            if script_name:
                script_path = HERE / script_name
                if script_path.is_file() and gt.is_pinned_script(script_name):
                    review_doc.setdefault("modules", {})[script_name] = _sha256_file(script_path)
            _atomic_write_bytes(
                gt_review_path,
                (json.dumps(review_doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"),
            )

        # 4) Register stratum in world_era_provenance.json (+ optional bench_coverage_plan.json).
        reg_cfg = meta.get("register")
        if reg_cfg is not None:
            summary["register"] = _run_register_cli(
                stratum,
                reg_cfg,
                registry_path=registry_path,
                coverage_plan_path=coverage_plan_path,
            )

        # 5) Refresh strata_index_meta.json + ai_index_targets.json when applicable.
        if not skip_index_meta and BUILD_INDEX_META_SCRIPT.is_file():
            proc = subprocess.run(
                [sys.executable, str(BUILD_INDEX_META_SCRIPT)],
                cwd=str(REPO),
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout).strip()
                raise RuntimeError(f"build_strata_index_meta.py failed (exit {proc.returncode}): {detail}")
            summary["index_meta_updated"] = True

        # 6) Run validation suite.
        if not skip_validation:
            summary["validations_passed"] = _run_validation_suite()

        return summary
    except Exception:
        for path, orig_bytes in reversed(file_backups):
            if orig_bytes is None:
                if path.exists():
                    path.unlink()
            else:
                _atomic_write_bytes(path, orig_bytes)
        for d in reversed(created_dirs):
            if d.exists():
                shutil.rmtree(d, ignore_errors=True)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True, help="Staged directory with source-pairs.jsonl and pages/.")
    parser.add_argument("--meta", type=Path, default=None, help="JSON metadata file for audit, gt_review, and register_stratum.")
    parser.add_argument("--stratum", default="", help="Optional stratum ID override (defaults to source-pairs.jsonl stratum).")
    parser.add_argument("--audit-out", type=Path, default=None, help="Optional output path for CHURRO audit JSON.")
    parser.add_argument("--allow-churro-overlap", action="store_true", help="Allow acknowledged CHURRO-DS upstream corpus overlap.")
    parser.add_argument("--skip-heldout-perceptual", action="store_true", help="Skip held-out perceptual check in CHURRO audit.")
    parser.add_argument("--require-heldout-perceptual", action="store_true", help="Require held-out perceptual check.")
    parser.add_argument("--local-index-root", type=Path, default=None, help="Override local CHURRO-DS index root.")
    parser.add_argument("--archive-root", type=Path, default=cas.DEFAULT_ARCHIVE_ROOT, help="Override Archive Test offload root.")
    parser.add_argument("--local-kept-root", type=Path, default=DEFAULT_LOCAL_KEPT_ROOT, help="Local ~/Models kept root.")
    parser.add_argument("--archive-kept-root", type=Path, default=DEFAULT_ARCHIVE_KEPT_ROOT, help="Archive Test kept mirror root.")
    parser.add_argument("--allow-archive-unmounted", action="store_true", help="Allow freeze when Archive Test volume is unmounted.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Path to manifest-ext-v1.jsonl.")
    parser.add_argument("--base-manifest", type=Path, default=DEFAULT_BASE_MANIFEST, help="Path to baseline manifest.jsonl.")
    parser.add_argument("--gt-review", type=Path, default=DEFAULT_GT_REVIEW, help="Path to gt_review.json.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="Path to world_era_provenance.json.")
    parser.add_argument("--coverage-plan", type=Path, default=DEFAULT_COVERAGE_PLAN, help="Path to bench_coverage_plan.json.")
    parser.add_argument("--skip-index-meta", action="store_true", help="Skip running build_strata_index_meta.py.")
    parser.add_argument("--skip-validation", action="store_true", help="Skip unittest + build.py --validate (for isolated tests).")
    parser.add_argument("--dry-run", action="store_true", help="Validate stage + CHURRO audit without modifying files or mirrors.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    meta = json.loads(args.meta.read_text(encoding="utf-8")) if args.meta is not None else {}
    try:
        res = freeze_stratum(
            args.stage,
            meta,
            stratum_override=args.stratum,
            audit_out=args.audit_out,
            allow_churro_overlap=args.allow_churro_overlap,
            skip_heldout_perceptual=args.skip_heldout_perceptual,
            require_heldout_perceptual=args.require_heldout_perceptual,
            local_index_root=args.local_index_root,
            archive_root=args.archive_root,
            local_kept_root=args.local_kept_root,
            archive_kept_root=args.archive_kept_root,
            allow_archive_unmounted=args.allow_archive_unmounted,
            manifest_path=args.manifest,
            base_manifest_path=args.base_manifest,
            gt_review_path=args.gt_review,
            registry_path=args.registry,
            coverage_plan_path=args.coverage_plan,
            skip_index_meta=args.skip_index_meta,
            skip_validation=args.skip_validation,
            dry_run=args.dry_run,
        )
    except (OSError, ValueError, RuntimeError, FileExistsError, json.JSONDecodeError) as exc:
        print(f"freeze_stratum error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
