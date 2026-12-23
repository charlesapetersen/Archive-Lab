#!/usr/bin/env python3
"""Reusable parameterized PageXML / ALTO XML + paired image extractor.

Supports both PAGE XML (`http://schema.primaresearch.org/PAGE/gts/pagecontent/*`)
and ALTO XML v2/v3/v4 (`http://www.loc.gov/standards/alto/ns-v*`), auto-detected
from the XML root element. Respects explicit PAGE `<ReadingOrder>` when present,
supports region/tag include/exclude filters, pairs XML files with page images,
applies deterministic `extension_manifest.even_sample`, and stages via
`extension_manifest.stage_stratum` (NFC normalization, SHA-256s, draw digest).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extension_manifest as E  # noqa: E402
import gt_integrity as gt  # noqa: E402

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp")


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _coords_origin(elem: ET.Element) -> tuple[float, float]:
    """Return (min_y, min_x) from a PAGE <Coords points='x1,y1 x2,y2 ...'> or <Baseline>."""
    for child in elem:
        lname = _local_name(child.tag)
        if lname in ("Coords", "Baseline") and child.attrib.get("points"):
            xs: list[float] = []
            ys: list[float] = []
            for pair in child.attrib["points"].split():
                if "," in pair:
                    px, py = pair.split(",", 1)
                    try:
                        xs.append(float(px))
                        ys.append(float(py))
                    except ValueError:
                        continue
            if xs and ys:
                return (min(ys), min(xs))
    return (0.0, 0.0)


def _page_region_type(region: ET.Element) -> str:
    rtype = (region.attrib.get("type") or "").strip().lower()
    if rtype:
        return rtype
    custom = region.attrib.get("custom") or ""
    m = re.search(r"structure\s*\{\s*type\s*:\s*([^;}\s]+)", custom)
    if m:
        return m.group(1).strip().lower()
    return ""


def _parse_pagexml_root(
    root: ET.Element,
    *,
    include_region_types: set[str] | None = None,
    exclude_region_types: set[str] | None = None,
    respect_reading_order: bool = True,
) -> dict[str, Any]:
    page = next((el for el in root.iter() if _local_name(el.tag) == "Page"), None)
    if page is None:
        raise ValueError("PAGE XML missing <Page> element")
    img_name = (page.attrib.get("imageFilename") or "").strip()
    width = int(float(page.attrib.get("imageWidth", 0) or 0))
    height = int(float(page.attrib.get("imageHeight", 0) or 0))

    reading_index: dict[str, int] = {}
    if respect_reading_order:
        for el in page.iter():
            if _local_name(el.tag) == "RegionRefIndexed":
                ref = el.attrib.get("regionRef")
                idx = el.attrib.get("index")
                if ref is not None and idx is not None:
                    try:
                        reading_index[ref] = int(idx)
                    except ValueError:
                        pass

    regions_out: list[tuple[tuple[int, float, float], list[str]]] = []
    for region in page.iter():
        if _local_name(region.tag) != "TextRegion":
            continue
        rtype = _page_region_type(region)
        if include_region_types and rtype not in include_region_types:
            continue
        if exclude_region_types and rtype in exclude_region_types:
            continue
        rid = region.attrib.get("id") or ""
        ry, rx = _coords_origin(region)
        order_key = (0, float(reading_index[rid]), 0.0) if rid in reading_index else (1, ry, rx)

        lines: list[tuple[tuple[int, float, float], str]] = []
        for idx_in_region, line_el in enumerate(child for child in region if _local_name(child.tag) == "TextLine"):
            custom = line_el.attrib.get("custom") or ""
            m = re.search(r"readingOrder\s*\{\s*index\s*:\s*(\d+)", custom)
            if respect_reading_order and m:
                lkey = (0, float(int(m.group(1))), float(idx_in_region))
            else:
                ly, lx = _coords_origin(line_el)
                lkey = (1, ly, lx)
            text_equivs = [c for c in line_el if _local_name(c.tag) == "TextEquiv"]
            chosen_text = ""
            for te in text_equivs:
                uni = next((c for c in te if _local_name(c.tag) == "Unicode"), None)
                if uni is not None and uni.text and uni.text.strip():
                    chosen_text = uni.text.strip()
                    break
            if chosen_text:
                lines.append((lkey, chosen_text))
        if lines:
            lines.sort(key=lambda item: item[0])
            regions_out.append((order_key, [txt for _, txt in lines]))

    regions_out.sort(key=lambda item: item[0])
    all_lines = [line for _, ls in regions_out for line in ls]
    return {
        "format": "pagexml",
        "image_filename": img_name,
        "width": width,
        "height": height,
        "lines": all_lines,
    }


def _parse_alto_root(
    root: ET.Element,
    *,
    include_region_types: set[str] | None = None,
    exclude_region_types: set[str] | None = None,
) -> dict[str, Any]:
    page = next((el for el in root.iter() if _local_name(el.tag) == "Page"), None)
    if page is None:
        raise ValueError("ALTO XML missing <Page> element")
    width = int(float(page.attrib.get("WIDTH", 0) or 0))
    height = int(float(page.attrib.get("HEIGHT", 0) or 0))
    img_name = ""
    for el in root.iter():
        if _local_name(el.tag) == "fileName" and el.text and el.text.strip():
            img_name = el.text.strip()
            break

    tag_labels: dict[str, str] = {}
    for el in root.iter():
        if _local_name(el.tag) == "OtherTag":
            tid = el.attrib.get("ID")
            lbl = (el.attrib.get("LABEL") or "").strip().lower()
            if tid and lbl:
                tag_labels[tid] = lbl

    blocks: list[tuple[float, float, list[str]]] = []
    for tb in page.iter():
        if _local_name(tb.tag) != "TextBlock":
            continue
        refs = (tb.attrib.get("TAGREFS") or "").split()
        tb_types = {tag_labels[r] for r in refs if r in tag_labels}
        if include_region_types and not (tb_types & include_region_types):
            continue
        if exclude_region_types and (tb_types & exclude_region_types):
            continue
        vpos = float(tb.attrib.get("VPOS", 0) or 0)
        hpos = float(tb.attrib.get("HPOS", 0) or 0)
        lines: list[tuple[float, float, str]] = []
        for tl in tb:
            if _local_name(tl.tag) != "TextLine":
                continue
            lv = float(tl.attrib.get("VPOS", 0) or 0)
            lh = float(tl.attrib.get("HPOS", 0) or 0)
            parts: list[str] = []
            for child in tl:
                cname = _local_name(child.tag)
                if cname == "String":
                    c = child.attrib.get("CONTENT", "")
                    if c:
                        parts.append(c)
                elif cname == "HYP":
                    c = child.attrib.get("CONTENT", "-")
                    if parts:
                        parts[-1] = parts[-1] + c
            txt = " ".join(parts).strip()
            if txt:
                lines.append((lv, lh, txt))
        if lines:
            lines.sort(key=lambda item: (item[0], item[1]))
            blocks.append((vpos, hpos, [t for _, _, t in lines]))

    blocks.sort(key=lambda item: (item[0], item[1]))
    all_lines = [line for _, _, ls in blocks for line in ls]
    return {
        "format": "alto",
        "image_filename": img_name,
        "width": width,
        "height": height,
        "lines": all_lines,
    }


def parse_xml_file(
    xml_path: Path,
    *,
    include_region_types: set[str] | None = None,
    exclude_region_types: set[str] | None = None,
    respect_reading_order: bool = True,
) -> dict[str, Any]:
    """Parse a PageXML or ALTO XML file and return normalized metadata + ordered text lines."""
    root = ET.parse(xml_path).getroot()
    root_name = _local_name(root.tag).lower()
    if root_name == "pcgts" or "pagecontent" in root.tag.lower():
        return _parse_pagexml_root(
            root,
            include_region_types=include_region_types,
            exclude_region_types=exclude_region_types,
            respect_reading_order=respect_reading_order,
        )
    if root_name == "alto" or "alto" in root.tag.lower():
        return _parse_alto_root(
            root,
            include_region_types=include_region_types,
            exclude_region_types=exclude_region_types,
        )
    raise ValueError(f"{xml_path}: unrecognized XML root tag {root.tag!r} (expected PcGts or alto)")


def find_paired_image(xml_path: Path, image_filename: str, images_dir: Path | None = None) -> Path:
    """Locate the paired image for an XML file in images_dir or alongside xml_path."""
    search_dirs = [d for d in (images_dir, xml_path.parent) if d is not None]
    candidates: list[str] = []
    if image_filename:
        candidates.append(Path(image_filename).name)
        stem = Path(image_filename).stem
        for ext in IMAGE_EXTS:
            candidates.append(f"{stem}{ext}")
    for ext in IMAGE_EXTS:
        candidates.append(f"{xml_path.stem}{ext}")

    seen: set[str] = set()
    for d in search_dirs:
        for name in candidates:
            if name in seen:
                continue
            cand = d / name
            if cand.is_file():
                return cand
        seen.clear()
    raise FileNotFoundError(f"paired image not found for {xml_path.name} (hint={image_filename!r})")


def extract_pagexml_corpus(
    xml_dir: Path,
    out_dir: Path,
    *,
    fields: dict[str, Any],
    images_dir: Path | None = None,
    count: int | None = None,
    ends: bool = False,
    min_lines: int = 1,
    min_chars: int = 1,
    max_line_chars: int = 0,
    include_region_types: set[str] | None = None,
    exclude_region_types: set[str] | None = None,
    respect_reading_order: bool = True,
    min_pages: int | None = None,
    image_checks: dict[str, Any] | None = None,
    recursive: bool = False,
) -> list[dict[str, Any]]:
    """Extract and stage a PageXML/ALTO corpus into out_dir via extension_manifest.stage_stratum."""
    xml_files = sorted(xml_dir.rglob("*.xml") if recursive else xml_dir.glob("*.xml"))
    qualifying: list[tuple[Path, Path, dict[str, Any]]] = []
    for xml_path in xml_files:
        parsed = parse_xml_file(
            xml_path,
            include_region_types=include_region_types,
            exclude_region_types=exclude_region_types,
            respect_reading_order=respect_reading_order,
        )
        lines = parsed["lines"]
        if len(lines) < min_lines:
            continue
        text = unicodedata.normalize("NFC", "\n".join(lines))
        if len(text) < min_chars:
            continue
        if max_line_chars > 0 and any(len(ln) > max_line_chars for ln in lines):
            continue
        img_path = find_paired_image(xml_path, parsed["image_filename"], images_dir=images_dir)
        qualifying.append((xml_path, img_path, parsed))

    picks = E.even_sample(qualifying, count, ends=ends) if count is not None else qualifying
    staged_pages: list[E.StagedPage] = []
    for idx, (xml_path, img_path, parsed) in enumerate(picks, start=1):
        pid = xml_path.stem
        truth = unicodedata.normalize("NFC", "\n".join(parsed["lines"]))
        xml_sha = hashlib.sha256(xml_path.read_bytes()).hexdigest()
        row_fields = {
            "source_page": idx,
            "source_filename": img_path.name,
            "source_xml": xml_path.name,
            "source_xml_format": parsed["format"],
            "source_xml_sha256": xml_sha,
            "truth_lines": len(parsed["lines"]),
        }
        staged_pages.append(
            E.StagedPage(pid, img_path.read_bytes(), truth, fields=row_fields, suffix=img_path.suffix.lower())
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
    ap.add_argument("--xml-dir", type=Path, required=True, help="Directory containing PageXML or ALTO XML files.")
    ap.add_argument("--images-dir", type=Path, default=None, help="Directory containing paired page images (defaults to --xml-dir).")
    ap.add_argument("--out", type=Path, required=True, help="Output staging directory.")
    ap.add_argument("--meta", type=Path, required=True, help="JSON file of shared stratum row fields.")
    ap.add_argument("--count", type=int, default=None, help="Deterministic even_sample page count.")
    ap.add_argument("--ends", action="store_true", help="Include first/last items in even_sample.")
    ap.add_argument("--min-lines", type=int, default=1)
    ap.add_argument("--min-chars", type=int, default=1)
    ap.add_argument("--max-line-chars", type=int, default=0)
    ap.add_argument("--include-region-types", default="", help="Comma-separated region/tag types to keep.")
    ap.add_argument("--exclude-region-types", default="", help="Comma-separated region/tag types to exclude.")
    ap.add_argument("--ignore-reading-order", action="store_true", help="Ignore PAGE <ReadingOrder> and sort by (y, x).")
    ap.add_argument("--recursive", action="store_true", help="Search --xml-dir recursively for *.xml.")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    fields = json.loads(args.meta.read_text(encoding="utf-8"))
    extract_pagexml_corpus(
        args.xml_dir,
        args.out,
        fields=fields,
        images_dir=args.images_dir,
        count=args.count,
        ends=args.ends,
        min_lines=args.min_lines,
        min_chars=args.min_chars,
        max_line_chars=args.max_line_chars,
        include_region_types=_csv_set(args.include_region_types),
        exclude_region_types=_csv_set(args.exclude_region_types),
        respect_reading_order=not args.ignore_reading_order,
        recursive=args.recursive,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
