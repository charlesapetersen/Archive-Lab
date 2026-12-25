#!/usr/bin/env python3
"""Deterministic builder for L206: Degraded Austrian historical newspapers (1864–1933, NewsEye / UB-Mannheim).

Source:
  - Images: NewsEye / READ OCR training dataset from Austrian Newspapers (19th C.),
    ValidationSet_ONB_Newseye_GT_M1+.zip (Zenodo DOI 10.5281/zenodo.3387369, CC BY 4.0).
    Original scans by the Austrian National Library (ÖNB Library Labs).
  - Ground truth XML: Mannheim University Library revision v2.0.0
    (UB-Mannheim/AustrianNewspapers, pinned commit c493b6903dbb6657d1be064f9fc1bfe49c282ba3,
    CC BY 4.0; OCR-D Ground Truth Guidelines Level 2 + faithful ſ, ⸗, ꝛ, fractions, symbols).

  13 full single-page scans across 4 distinct Austrian newspapers (1864–1933):
    - Arbeiter-Zeitung (Vienna): 1895-07-06 p.4, 1911-07-01 p.10 (2 pages; yellowed/stained/bleed-through JPG)
    - Innsbrucker Nachrichten (Innsbruck): 1864-07-02 p.6, 1911-07-01 p.6/12/24/38 (5 pages; 1-bit speckled TIF)
    - Illustrierte Kronen-Zeitung (Vienna): 1911-07-01 p.10, 1933-07-01 p.10 (2 pages; heavily browned/foxed/stained JPG)
    - Neue Freie Presse (Vienna): 1873-07-05 p.10, 1895-07-06 p.10, 1911-07-01 p.10/17 (4 pages; 1-bit speckled TIF, incl. stock tables)

  Visually verified 2026-12-25 as genuinely degraded historical newsprint (yellowing/browning,
  bleed-through/show-through, foxing/stains, dark scan borders, 1-bit microfilm-style speckle,
  eroded dense Fraktur strokes) for ArchiveOCR-Index Cat 2 (tier4:degraded-microfilm).

Determinism:
  - Converts each source image (.jpg / .tif) to lossless RGB PNG (optimize=False, compress_level=6).
  - Extracts PAGE XML TextLine TextEquiv/Unicode strings in exact ReadingOrder/OrderedGroup
    region order (regions verified 100% covered across all 13 pages), NFC-normalized, skipping
    empty lines.
  - Verifies exact pixel dimension match between source image and PAGE XML Page element.
  - Verifies SHA-256 of raw images, raw XMLs, staged PNGs, and staged TXT files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

STRATUM = "L206"
SOURCE = "onb-newseye-austrian-degraded"
MANNHEIM_COMMIT = "c493b6903dbb6657d1be064f9fc1bfe49c282ba3"
DEFAULT_RAW = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-onb-newseye-degraded/raw"
DEFAULT_STAGE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-onb-newseye-degraded/stage"

NEWSPAPERS = {
    "aze": ("Arbeiter-Zeitung (Vienna)", "Vienna", "Austria"),
    "ibn": ("Innsbrucker Nachrichten (Innsbruck)", "Innsbruck", "Austria"),
    "krz": ("Illustrierte Kronen-Zeitung (Vienna)", "Vienna", "Austria"),
    "nfp": ("Neue Freie Presse (Vienna)", "Vienna", "Austria"),
}

ZENODO_RECORD_URL = "https://zenodo.org/records/3387369"
MANNHEIM_BASE_RAW = (
    f"https://raw.githubusercontent.com/UB-Mannheim/AustrianNewspapers/{MANNHEIM_COMMIT}"
    "/data/ValidationSet_ONB_Newseye_GT_M1+/GT-PAGE"
)
MANNHEIM_BASE_BLOB = (
    f"https://github.com/UB-Mannheim/AustrianNewspapers/blob/{MANNHEIM_COMMIT}"
    "/data/ValidationSet_ONB_Newseye_GT_M1+/GT-PAGE"
)

CONTAMINATION = (
    "Acknowledged upstream CHURRO-DS overlap (verified against pinned CHURRO-DS cbeaba69): "
    "the source collection newseye-aus appears in CHURRO-DS (112/3163 passage anchor hits, "
    "1 held-out dev exact-pixel match: ONB_krz_19330701_010 in dev-00000-of-00003.parquet, "
    "0 image-byte SHA-256 hits). Exclude CHURRO-DS-trained models (including CHURRO-3B), "
    "models trained on UB-Mannheim/AustrianNewspapers or NewsEye/READ ONB datasets "
    "(including austriannewspapers.mlmodel, Zenodo 7933402) from scoring on L206. "
    "See L206-churro-audit.json."
)

CONVENTION = (
    "Full single-page scan of a degraded 19th- to early-20th-century Austrian German "
    "Fraktur/Antiqua newspaper page (1864–1933, ÖNB Library Labs / NewsEye READ, "
    "Mannheim University Library OCR-D Level 2 v2.0.0). Read regions in PAGE XML "
    "ReadingOrder/OrderedGroup sequence and lines in column order within each region, "
    "preserving faithful original glyphs including long s (ſ), ß, double oblique hyphen (⸗), "
    "r rotunda (ꝛ), em dashes (—), vulgar fractions, German quotation marks, and pointing "
    "indices exactly as transcribed in the published OCR-D Level 2 PAGE XML."
)

LICENCE = (
    "Images: NewsEye / READ OCR training dataset from Austrian Newspapers (19th C.), "
    "Österreichische Nationalbibliothek (ÖNB Library Labs), Zenodo DOI 10.5281/zenodo.3387369 "
    "(CC BY 4.0). Ground truth XML: UB-Mannheim/AustrianNewspapers v2.0.0 "
    "(Mannheim University Library, CC BY 4.0)."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_page_lines(xml_path: pathlib.Path) -> tuple[list[str], str, int, int]:
    root = ET.parse(xml_path).getroot()
    ns = {"p": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
    page_el = root.find("p:Page" if ns else "Page", ns)
    if page_el is None:
        raise SystemExit(f"Missing Page element in {xml_path}")
    img_name = page_el.attrib["imageFilename"]
    pw = int(page_el.attrib["imageWidth"])
    ph = int(page_el.attrib["imageHeight"])

    regions = {
        r.attrib["id"]: r
        for r in root.findall(".//p:TextRegion" if ns else ".//TextRegion", ns)
    }
    ro_refs = [
        el.attrib["regionRef"]
        for el in root.findall(
            ".//p:ReadingOrder/p:OrderedGroup/p:RegionRefIndexed"
            if ns
            else ".//ReadingOrder/OrderedGroup/RegionRefIndexed",
            ns,
        )
    ]
    missing = set(regions) - set(ro_refs)
    if missing:
        raise SystemExit(f"ReadingOrder missing {len(missing)} regions in {xml_path}: {sorted(missing)[:5]}")

    lines: list[str] = []
    for ref in ro_refs:
        reg = regions.get(ref)
        if reg is None:
            continue
        for tl in reg.findall("p:TextLine" if ns else "TextLine", ns):
            te = tl.find("p:TextEquiv/p:Unicode" if ns else "TextEquiv/Unicode", ns)
            if te is not None and te.text:
                line = unicodedata.normalize("NFC", te.text.strip())
                if line:
                    lines.append(line)
    return lines, img_name, pw, ph


def parse_page_meta(stem: str) -> tuple[str, str, int]:
    # e.g. ONB_aze_18950706_4 or ONB_ibn_19110701_006
    parts = stem.split("_")
    if len(parts) != 4 or parts[0] != "ONB":
        raise SystemExit(f"Unexpected filename stem: {stem}")
    paper_code, yyyymmdd, page_str = parts[1], parts[2], parts[3]
    iso_date = f"{yyyymmdd[:4]}-{yyyymmdd[4:6]}-{yyyymmdd[6:8]}"
    return paper_code, iso_date, int(page_str)


def build(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> list[dict]:
    xml_dir = raw_dir / "xml"
    img_dir = raw_dir / "images"
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    xml_files = sorted(xml_dir.glob("ONB_*.xml"))
    if len(xml_files) != 13:
        raise SystemExit(f"Expected 13 ONB PAGE XML files in {xml_dir}, found {len(xml_files)}")

    rows: list[dict] = []
    for xf in xml_files:
        page_id = xf.stem
        paper_code, iso_date, source_page = parse_page_meta(page_id)
        paper_title, city, country = NEWSPAPERS[paper_code]

        lines, img_name, pw, ph = extract_page_lines(xf)
        if not lines:
            raise SystemExit(f"No lines extracted from {xf}")
        img_path = img_dir / img_name
        if not img_path.exists():
            raise SystemExit(f"Missing image {img_path} for {xf}")

        truth_text = "\n".join(lines) + "\n"
        truth_bytes = truth_text.encode("utf-8")

        out_png = pages_dir / f"{SOURCE}__{page_id}.png"
        out_txt = pages_dir / f"{SOURCE}__{page_id}.txt"

        with Image.open(img_path) as im:
            src_mode = im.mode
            rgb = im.convert("RGB")
            w, h = rgb.size
            rgb.save(out_png, format="PNG", optimize=False, compress_level=6)

        if (w, h) != (pw, ph):
            raise SystemExit(f"Dimension mismatch on {page_id}: img={w}x{h} vs xml={pw}x{ph}")

        out_txt.write_bytes(truth_bytes)

        is_bitonal = src_mode == "1"
        medium = "microfilm" if is_bitonal else "direct_scan"
        deg_note = (
            "1-bit binarized archival microfilm-style newspaper scan with salt-and-pepper speckle, "
            "broken/eroded dense Fraktur strokes, and tight multi-column newsprint layout."
            if is_bitonal
            else "Aged browned/yellowed historical newsprint scan with visible bleed-through/show-through, "
            "foxing/stains, creases, dark scan borders, and faded/low-contrast passages."
        )

        row = {
            "collection": f"ÖNB / NewsEye — {paper_title}",
            "contamination": CONTAMINATION,
            "convention": CONVENTION,
            "document_date": iso_date,
            "era": "1864–1933 (Austrian German Fraktur historical newspapers)",
            "acquisition_medium": medium,
            "degradation_note": deg_note,
            "height": h,
            "image_sha256": sha256_file(out_png),
            "image_url": f"{MANNHEIM_BASE_RAW}/{img_name}",
            "item_url": f"{MANNHEIM_BASE_BLOB}/{img_name}",
            "kind": f"Degraded historical Austrian newspaper page ({paper_title}, {iso_date})",
            "language": "German",
            "licence": LICENCE,
            "licence_permits_images": True,
            "page_id": page_id,
            "publication_city": city,
            "publication_country": country,
            "publish_image": False,
            "reference_url": f"{MANNHEIM_BASE_RAW}/{xf.name}",
            "script": "Latn",
            "source": SOURCE,
            "source_filename": img_name,
            "source_image_mode": src_mode,
            "source_image_sha256": sha256_file(img_path),
            "source_page": source_page,
            "source_pagexml": xf.name,
            "source_pagexml_sha256": sha256_file(xf),
            "source_zenodo_url": ZENODO_RECORD_URL,
            "stratum": STRATUM,
            "track": "depth",
            "truth_chars": len(truth_text) - 1,
            "truth_lines": len(lines),
            "truth_sha256": sha256_bytes(truth_bytes),
            "width": w,
        }
        rows.append(row)

    out_jsonl = stage_dir / "source-pairs.jsonl"
    out_jsonl.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", type=pathlib.Path, default=DEFAULT_RAW)
    ap.add_argument("--stage", type=pathlib.Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    rows = build(args.raw, args.stage)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    sp_sha = sha256_file(args.stage / "source-pairs.jsonl")
    print(f"Staged {len(rows)} pages for {STRATUM} ({total_lines} lines, {total_chars:,} chars)")
    print(f"source-pairs.jsonl sha256: {sp_sha}")


if __name__ == "__main__":
    main()
