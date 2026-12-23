#!/usr/bin/env python3
"""Reusable parameterized TEI P5 / EpiDoc XML + paired image extractor.

Supports configurable element skip/keep rules (e.g. skipping `<note>`, `<fw>`,
`<del>`, `<supplied>` in diplomatic mode, choosing `<orig>` vs `<reg>` inside
`<choice>`), `<lb/>` line splitting (with `break="no"` handling), `<pb/>`
page segmentation + `<facsimile><surface><graphic>` image pairing, deterministic
`even_sample`, and `extension_manifest.stage_stratum` staging.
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
DEFAULT_SKIP_ELEMENTS = frozenset({
    "teiheader",
    "facsimile",
    "note",
    "fw",
    "del",
    "desc",
    "figdesc",
    "rdg",
})
XML_ID_ATTR = "{http://www.w3.org/XML/1998/namespace}id"


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[1].lower() if "}" in tag else tag.lower()


def _build_facsimile_map(root: ET.Element) -> dict[str, str]:
    """Map surface xml:id (with and without leading '#') to graphic url filename."""
    facs_map: dict[str, str] = {}
    for el in root.iter():
        if _local_name(el.tag) != "surface":
            continue
        sid = el.attrib.get(XML_ID_ATTR) or el.attrib.get("id") or ""
        graphic = next((c for c in el if _local_name(c.tag) == "graphic"), None)
        if sid and graphic is not None and graphic.attrib.get("url"):
            url = graphic.attrib["url"].strip()
            facs_map[sid] = url
            facs_map[f"#{sid}"] = url
    return facs_map


def parse_tei_pages(
    xml_path: Path,
    *,
    skip_elements: set[str] | frozenset[str] | None = None,
    keep_elements: set[str] | frozenset[str] | None = None,
    diplomatic: bool = True,
    strip_supplied: bool = False,
) -> list[dict[str, Any]]:
    """Extract page-aligned text from a TEI P5 / EpiDoc XML document.

    Splits into pages on `<pb/>` elements (or treats the entire `<body>` as a single page
    when no `<pb/>` is present, e.g. single-artifact EpiDoc inscriptions/papyri).
    """
    root = ET.parse(xml_path).getroot()
    facs_map = _build_facsimile_map(root)

    effective_skip = set(DEFAULT_SKIP_ELEMENTS if skip_elements is None else skip_elements)
    if diplomatic:
        effective_skip.update({"reg", "expan", "corr"})
        effective_skip.discard("orig")
        effective_skip.discard("abbr")
        effective_skip.discard("sic")
    else:
        effective_skip.update({"orig", "abbr", "sic"})
        effective_skip.discard("reg")
        effective_skip.discard("expan")
        effective_skip.discard("corr")
    if strip_supplied:
        effective_skip.add("supplied")
    if keep_elements:
        effective_skip -= {e.lower() for e in keep_elements}

    body = next((el for el in root.iter() if _local_name(el.tag) == "body"), None)
    if body is None:
        body = next((el for el in root.iter() if _local_name(el.tag) == "text"), root)

    pages: list[dict[str, Any]] = []
    cur_meta: dict[str, Any] = {"page_id": xml_path.stem, "facs": "", "n": ""}
    cur_chunks: list[str] = []

    def _flush_page() -> None:
        raw = "".join(cur_chunks)
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
        lines = [ln for ln in lines if ln]
        if lines:
            pages.append({
                "page_id": cur_meta["page_id"],
                "facs": cur_meta["facs"],
                "n": cur_meta["n"],
                "lines": lines,
            })

    def _walk(el: ET.Element) -> None:
        nonlocal cur_meta, cur_chunks
        lname = _local_name(el.tag)
        if lname in effective_skip:
            return
        if lname == "pb":
            if cur_chunks:
                _flush_page()
                cur_chunks = []
            facs = (el.attrib.get("facs") or "").strip()
            n_val = (el.attrib.get("n") or "").strip()
            pb_id = (el.attrib.get(XML_ID_ATTR) or el.attrib.get("id") or n_val or f"p{len(pages) + 1:03d}").strip()
            resolved_facs = facs_map.get(facs, facs)
            cur_meta = {
                "page_id": f"{xml_path.stem}__{pb_id}" if n_val or el.attrib.get(XML_ID_ATTR) else pb_id,
                "facs": resolved_facs,
                "n": n_val,
            }
            return
        if lname == "lb":
            if (el.attrib.get("break") or "").strip().lower() == "no":
                # Word continues across line break: emit newline without inserting extra space.
                if cur_chunks and cur_chunks[-1].endswith(" "):
                    cur_chunks[-1] = cur_chunks[-1].rstrip(" ")
                cur_chunks.append("\n")
            else:
                cur_chunks.append("\n")
            return
        if lname in ("p", "ab", "l", "head", "div") and cur_chunks and not cur_chunks[-1].endswith("\n"):
            cur_chunks.append("\n")

        if el.text:
            cur_chunks.append(el.text)
        for child in el:
            _walk(child)
            if child.tail:
                cur_chunks.append(child.tail)
        if lname in ("p", "ab", "l", "head") and cur_chunks and not cur_chunks[-1].endswith("\n"):
            cur_chunks.append("\n")

    _walk(body)
    if cur_chunks:
        _flush_page()
    return pages


def find_tei_image(page: dict[str, Any], xml_path: Path, images_dir: Path | None) -> Path:
    """Resolve paired image for a TEI page from facs attribute or page/xml stem."""
    search_dirs = [d for d in (images_dir, xml_path.parent) if d is not None]
    names: list[str] = []
    facs = page.get("facs") or ""
    if facs:
        fname = Path(facs.lstrip("#")).name
        names.append(fname)
        for ext in IMAGE_EXTS:
            names.append(f"{Path(fname).stem}{ext}")
    for stem in (page["page_id"], page.get("n") or "", xml_path.stem):
        if stem:
            for ext in IMAGE_EXTS:
                names.append(f"{stem}{ext}")
    for d in search_dirs:
        for name in names:
            cand = d / name
            if cand.is_file():
                return cand
    raise FileNotFoundError(f"paired image not found for TEI page {page['page_id']} (facs={facs!r})")


def extract_tei_corpus(
    xml_paths: list[Path],
    out_dir: Path,
    *,
    fields: dict[str, Any],
    images_dir: Path | None = None,
    count: int | None = None,
    ends: bool = False,
    min_lines: int = 1,
    min_chars: int = 1,
    skip_elements: set[str] | None = None,
    keep_elements: set[str] | None = None,
    diplomatic: bool = True,
    strip_supplied: bool = False,
    min_pages: int | None = None,
    image_checks: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Extract and stage one or more TEI P5 / EpiDoc XML files via extension_manifest.stage_stratum."""
    qualifying: list[tuple[Path, Path, dict[str, Any]]] = []
    for xml_path in sorted(xml_paths):
        for page in parse_tei_pages(
            xml_path,
            skip_elements=skip_elements,
            keep_elements=keep_elements,
            diplomatic=diplomatic,
            strip_supplied=strip_supplied,
        ):
            lines = page["lines"]
            if len(lines) < min_lines:
                continue
            text = unicodedata.normalize("NFC", "\n".join(lines))
            if len(text) < min_chars:
                continue
            img_path = find_tei_image(page, xml_path, images_dir)
            qualifying.append((xml_path, img_path, page))

    picks = E.even_sample(qualifying, count, ends=ends) if count is not None else qualifying
    staged_pages: list[E.StagedPage] = []
    for idx, (xml_path, img_path, page) in enumerate(picks, start=1):
        truth = unicodedata.normalize("NFC", "\n".join(page["lines"]))
        row_fields = {
            "source_page": idx,
            "source_filename": img_path.name,
            "source_xml": xml_path.name,
            "source_xml_sha256": hashlib.sha256(xml_path.read_bytes()).hexdigest(),
            "truth_lines": len(page["lines"]),
        }
        staged_pages.append(
            E.StagedPage(page["page_id"], img_path.read_bytes(), truth, fields=row_fields, suffix=img_path.suffix.lower())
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
    ap.add_argument("--xml-input", type=Path, required=True, help="TEI XML file or directory of TEI XML files.")
    ap.add_argument("--images-dir", type=Path, default=None, help="Directory of paired page/artifact images.")
    ap.add_argument("--out", type=Path, required=True, help="Output staging directory.")
    ap.add_argument("--meta", type=Path, required=True, help="JSON file of shared stratum row fields.")
    ap.add_argument("--count", type=int, default=None)
    ap.add_argument("--ends", action="store_true")
    ap.add_argument("--min-lines", type=int, default=1)
    ap.add_argument("--min-chars", type=int, default=1)
    ap.add_argument("--skip-elements", default="", help="Comma-separated TEI element names to skip.")
    ap.add_argument("--keep-elements", default="", help="Comma-separated TEI element names to keep.")
    ap.add_argument("--normalized", action="store_true", help="Prefer <reg>/<expan>/<corr> over diplomatic <orig>/<abbr>/<sic>.")
    ap.add_argument("--strip-supplied", action="store_true", help="Drop <supplied> editorial restorations.")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    fields = json.loads(args.meta.read_text(encoding="utf-8"))
    xml_paths = [args.xml_input] if args.xml_input.is_file() else sorted(args.xml_input.glob("*.xml"))
    extract_tei_corpus(
        xml_paths,
        args.out,
        fields=fields,
        images_dir=args.images_dir,
        count=args.count,
        ends=args.ends,
        min_lines=args.min_lines,
        min_chars=args.min_chars,
        skip_elements=_csv_set(args.skip_elements),
        keep_elements=_csv_set(args.keep_elements),
        diplomatic=not args.normalized,
        strip_supplied=args.strip_supplied,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
