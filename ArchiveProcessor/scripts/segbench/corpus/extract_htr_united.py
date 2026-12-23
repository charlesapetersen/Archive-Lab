#!/usr/bin/env python3
"""Reusable parameterized HTR-United / CREMMA / Zenodo PageXML+ALTO+image extractor.

Accepts either a local directory or a `.zip` / `.tar.gz` / `.tgz` archive,
auto-discovers paired PageXML/ALTO XML + image files across nested folders,
supports optional document-level deduplication (`--one-per-group` by parent
folder or stem prefix so each sampled page comes from a distinct document/writer),
deterministic `extension_manifest.even_sample`, NFC normalization, and
`extension_manifest.stage_stratum` staging.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile
import tempfile
from typing import Any
import unicodedata
import zipfile

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extension_manifest as E  # noqa: E402
import extract_pagexml as pagexml  # noqa: E402
import gt_integrity as gt  # noqa: E402


def _safe_extract_archive(archive_path: Path, dest_dir: Path) -> Path:
    dest_resolved = dest_dir.resolve()
    name = archive_path.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as zf:
            for member in zf.infolist():
                target = (dest_dir / member.filename).resolve()
                if not str(target).startswith(str(dest_resolved)):
                    raise ValueError(f"unsafe zip member path: {member.filename}")
            zf.extractall(dest_dir)
        return dest_dir
    if name.endswith((".tar.gz", ".tgz", ".tar")):
        with tarfile.open(archive_path, "r:*") as tf:
            for member in tf.getmembers():
                target = (dest_dir / member.name).resolve()
                if not str(target).startswith(str(dest_resolved)):
                    raise ValueError(f"unsafe tar member path: {member.name}")
            tf.extractall(dest_dir)
        return dest_dir
    raise ValueError(f"unsupported archive format: {archive_path.name}")


def _group_key(xml_path: Path, root_dir: Path, mode: str) -> str:
    if mode == "parent":
        return str(xml_path.parent.relative_to(root_dir))
    if mode == "stem-prefix":
        return re.sub(r"[-_]\d+$", "", xml_path.stem)
    return str(xml_path.relative_to(root_dir))


def extract_htr_united_corpus(
    input_path: Path,
    out_dir: Path,
    *,
    fields: dict[str, Any],
    count: int | None = None,
    ends: bool = False,
    min_lines: int = 1,
    min_chars: int = 1,
    max_line_chars: int = 0,
    one_per_group: str = "",
    include_region_types: set[str] | None = None,
    exclude_region_types: set[str] | None = None,
    min_pages: int | None = None,
    image_checks: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Extract an HTR-United / CREMMA / Zenodo directory or archive into out_dir."""
    if input_path.is_dir():
        return _extract_from_dir(
            input_path,
            out_dir,
            fields=fields,
            count=count,
            ends=ends,
            min_lines=min_lines,
            min_chars=min_chars,
            max_line_chars=max_line_chars,
            one_per_group=one_per_group,
            include_region_types=include_region_types,
            exclude_region_types=exclude_region_types,
            min_pages=min_pages,
            image_checks=image_checks,
        )
    if input_path.is_file():
        with tempfile.TemporaryDirectory(prefix="htr-united-extract-") as tmp:
            extracted = _safe_extract_archive(input_path, Path(tmp))
            return _extract_from_dir(
                extracted,
                out_dir,
                fields=fields,
                count=count,
                ends=ends,
                min_lines=min_lines,
                min_chars=min_chars,
                max_line_chars=max_line_chars,
                one_per_group=one_per_group,
                include_region_types=include_region_types,
                exclude_region_types=exclude_region_types,
                min_pages=min_pages,
                image_checks=image_checks,
            )
    raise FileNotFoundError(f"input path not found: {input_path}")


def _extract_from_dir(
    root_dir: Path,
    out_dir: Path,
    *,
    fields: dict[str, Any],
    count: int | None,
    ends: bool,
    min_lines: int,
    min_chars: int,
    max_line_chars: int,
    one_per_group: str,
    include_region_types: set[str] | None,
    exclude_region_types: set[str] | None,
    min_pages: int | None,
    image_checks: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    xml_files = sorted(
        p for p in root_dir.rglob("*.xml")
        if not any(part.startswith(".") or part == "__MACOSX" for part in p.relative_to(root_dir).parts)
    )
    qualifying: list[tuple[Path, Path, dict[str, Any]]] = []
    seen_groups: set[str] = set()

    for xml_path in xml_files:
        try:
            parsed = pagexml.parse_xml_file(
                xml_path,
                include_region_types=include_region_types,
                exclude_region_types=exclude_region_types,
            )
        except ValueError:
            # Skip non-ALTO/non-PageXML metadata files (e.g. METS, htr-united.yml sidecars)
            continue
        lines = parsed["lines"]
        if len(lines) < min_lines:
            continue
        text = unicodedata.normalize("NFC", "\n".join(lines))
        if len(text) < min_chars:
            continue
        if max_line_chars > 0 and any(len(ln) > max_line_chars for ln in lines):
            continue
        try:
            img_path = pagexml.find_paired_image(xml_path, parsed["image_filename"])
        except FileNotFoundError:
            continue
        if one_per_group:
            gkey = _group_key(xml_path, root_dir, one_per_group)
            if gkey in seen_groups:
                continue
            seen_groups.add(gkey)
        qualifying.append((xml_path, img_path, parsed))

    picks = E.even_sample(qualifying, count, ends=ends) if count is not None else qualifying
    staged_pages: list[E.StagedPage] = []
    used_pids: set[str] = set()
    for idx, (xml_path, img_path, parsed) in enumerate(picks, start=1):
        rel = xml_path.relative_to(root_dir)
        base_pid = xml_path.stem
        if base_pid in used_pids:
            base_pid = str(rel.with_suffix("")).replace("/", "__")
        used_pids.add(base_pid)
        truth = unicodedata.normalize("NFC", "\n".join(parsed["lines"]))
        row_fields = {
            "source_page": idx,
            "source_filename": img_path.name,
            "source_xml": rel.as_posix(),
            "source_xml_format": parsed["format"],
            "source_xml_sha256": hashlib.sha256(xml_path.read_bytes()).hexdigest(),
            "truth_lines": len(parsed["lines"]),
        }
        staged_pages.append(
            E.StagedPage(base_pid, img_path.read_bytes(), truth, fields=row_fields, suffix=img_path.suffix.lower())
        )

    return E.stage_stratum(
        out_dir,
        staged_pages,
        fields=fields,
        image_checks=image_checks or {},
        normalize="NFC",
        min_pages=gt.MIN_PAGES if min_pages is None else min_pages,
    )


def _csv_set(raw: str) -> set[str] | None:
    vals = {p.strip().lower() for p in raw.split(",") if p.strip()}
    return vals or None


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True, help="HTR-United/CREMMA/Zenodo directory or .zip/.tar.gz archive.")
    ap.add_argument("--out", type=Path, required=True, help="Output staging directory.")
    ap.add_argument("--meta", type=Path, required=True, help="JSON file of shared stratum row fields.")
    ap.add_argument("--count", type=int, default=None)
    ap.add_argument("--ends", action="store_true")
    ap.add_argument("--min-lines", type=int, default=1)
    ap.add_argument("--min-chars", type=int, default=1)
    ap.add_argument("--max-line-chars", type=int, default=0)
    ap.add_argument("--one-per-group", choices=("", "parent", "stem-prefix"), default="", help="Keep at most 1 page per folder or stem prefix.")
    ap.add_argument("--include-region-types", default="")
    ap.add_argument("--exclude-region-types", default="")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    fields = json.loads(args.meta.read_text(encoding="utf-8"))
    extract_htr_united_corpus(
        args.input,
        args.out,
        fields=fields,
        count=args.count,
        ends=args.ends,
        min_lines=args.min_lines,
        min_chars=args.min_chars,
        max_line_chars=args.max_line_chars,
        one_per_group=args.one_per_group,
        include_region_types=_csv_set(args.include_region_types),
        exclude_region_types=_csv_set(args.exclude_region_types),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
