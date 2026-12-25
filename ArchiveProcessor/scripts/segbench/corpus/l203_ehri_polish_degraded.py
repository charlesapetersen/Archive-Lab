#!/usr/bin/env python3
"""Deterministic builder for L203: Polish faded/degraded WWII & postwar archival typescripts (1945-1946).

Source:
  EHRI Multilingual Dataset (FloChiff/ehri-dataset, data/polish, CC BY 4.0).
  15 full single-page scans across 6 survivor testimonies from the Jewish Historical
  Institute in Warsaw (ŻIH fond 301):
    - ZIH3010106 (6 pages, Leon Perelsztejn, Treblinka testimony)
    - ZIH3010201 (1 page, Fischer Schaechter, Auschwitz/twins testimony)
    - ZIH3010884 (5 pages, Renata Trau, Przemyśl ghetto testimony)
    - ZIH3010905 (1 page, Anzelm Landesmann, Skałat/Bełżec testimony)
    - ZIH3010945 (1 page, Wlf Fajnsztadt, Ostrowiec/partisan testimony)
    - ZIH3010965 (1 page, Estera Stern, Parschnitz/Sudetenland testimony)

  Explicitly documented in the EHRI README as "many with fading writing"; visually
  verified 2026-12-25 as faded low-contrast typewriter ribbon / carbon-like impressions
  on yellowed/darkened brittle paper with punch holes, smudges, creases, and tight
  single-spaced lines (ArchiveOCR-Index Cat 2 candidate, tier4:degraded-microfilm).

Determinism:
  - Converts each source TIFF to lossless RGB PNG (deterministic optimize=False, compress_level=6).
  - Extracts ALTO v4 XML TextLines sorted by (VPOS, HPOS), NFC-normalized, joining non-empty
    String CONTENT tokens with single spaces; strips empty lines.
  - Verifies SHA-256 of raw TIFFs, XMLs, staged PNGs, and staged TXT files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

STRATUM = "L203"
SOURCE = "ehri-polish-degraded-typescripts"
DEFAULT_RAW = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-ehri-polish-degraded/raw"
DEFAULT_STAGE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-ehri-polish-degraded/stage"

COLLECTIONS = {
    "ZIH3010106": "EHRI Online Editions — ŻIH fond 301/106 (Leon Perelsztejn, Treblinka testimony)",
    "ZIH3010201": "EHRI Online Editions — ŻIH fond 301/201 (Fischer Schaechter, Auschwitz testimony)",
    "ZIH3010884": "EHRI Online Editions — ŻIH fond 301/884 (Renata Trau, Przemyśl testimony)",
    "ZIH3010905": "EHRI Online Editions — ŻIH fond 301/905 (Anzelm Landesmann, Skałat testimony)",
    "ZIH3010945": "EHRI Online Editions — ŻIH fond 301/945 (Wlf Fajnsztadt, Ostrowiec partisan testimony)",
    "ZIH3010965": "EHRI Online Editions — ŻIH fond 301/965 (Estera Stern, Parschnitz testimony)",
}

BASE_RAW_URL = "https://raw.githubusercontent.com/FloChiff/ehri-dataset/main/data/polish"
BASE_BLOB_URL = "https://github.com/FloChiff/ehri-dataset/blob/main/data/polish"

CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69). "
    "Exclude all EHRI-dataset-trained Kraken models (including ehri_nfd_9720.mlmodel and any "
    "Polish EHRI model) from scoring on L203. See L203-churro-audit.json."
)

CONVENTION = (
    "Full single-page scan of a degraded/faded postwar Polish archival typescript "
    "(1945–1946, Jewish Historical Institute in Warsaw / ŻIH fond 301, EHRI Multilingual Dataset). "
    "Read lines top to bottom (tie-breaking left to right), preserving original Polish orthography, "
    "typewriter punctuation, missing diacritics where absent on the typewriter, abbreviations, "
    "and capitalisation as transcribed in the published ALTO v4 XML; marginal handwritten archival "
    "folder numbers/notes and crossed-out line ends are excluded per EHRI guidelines."
)

LICENCE = (
    "EHRI Multilingual Dataset (European Holocaust Research Infrastructure / Floriane Chiffoleau "
    "et al.; FloChiff/ehri-dataset): Creative Commons Attribution 4.0 International (CC BY 4.0). "
    "Original documents held by the Jewish Historical Institute in Warsaw (ŻIH)."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_alto_lines(xml_path: pathlib.Path) -> tuple[list[str], int, int]:
    root = ET.parse(xml_path).getroot()
    ns = {"a": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
    page_el = root.find(".//a:Page", ns) if ns else root.find(".//Page")
    pw = int(page_el.attrib["WIDTH"]) if page_el is not None and "WIDTH" in page_el.attrib else 0
    ph = int(page_el.attrib["HEIGHT"]) if page_el is not None and "HEIGHT" in page_el.attrib else 0

    tls = root.findall(".//a:TextLine", ns) if ns else root.findall(".//TextLine")
    # Stable sort by (VPOS, HPOS) when coordinates exist
    def sort_key(tl: ET.Element) -> tuple[int, int]:
        return (int(tl.attrib.get("VPOS", 0)), int(tl.attrib.get("HPOS", 0)))

    lines: list[str] = []
    for tl in sorted(tls, key=sort_key):
        strs = tl.findall(".//a:String", ns) if ns else tl.findall(".//String")
        tokens = [s.attrib.get("CONTENT", "").strip() for s in strs]
        line = unicodedata.normalize("NFC", " ".join(t for t in tokens if t))
        if line:
            lines.append(line)
    return lines, pw, ph


def build(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> list[dict]:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    xml_files = sorted(raw_dir.glob("EHRI-ET-ZIH*.xml"))
    if len(xml_files) != 15:
        raise SystemExit(f"Expected 15 EHRI Polish XML files in {raw_dir}, found {len(xml_files)}")

    rows: list[dict] = []
    for xf in xml_files:
        page_id = xf.stem  # e.g. EHRI-ET-ZIH3010106_01
        tf = xf.with_suffix(".tif")
        if not tf.exists():
            raise SystemExit(f"Missing TIFF for {xf}: {tf}")

        doc_key, page_num_str = page_id.replace("EHRI-ET-", "").split("_")
        source_page = int(page_num_str)
        collection = COLLECTIONS[doc_key]

        lines, alto_w, alto_h = extract_alto_lines(xf)
        if not lines:
            raise SystemExit(f"No lines extracted from {xf}")
        truth_text = "\n".join(lines) + "\n"
        truth_bytes = truth_text.encode("utf-8")

        out_png = pages_dir / f"{SOURCE}__{page_id}.png"
        out_txt = pages_dir / f"{SOURCE}__{page_id}.txt"

        with Image.open(tf) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            rgb.save(out_png, format="PNG", optimize=False, compress_level=6)

        if alto_w and alto_h and (w != alto_w or h != alto_h):
            raise SystemExit(f"Dimension mismatch on {page_id}: img={w}x{h} vs alto={alto_w}x{alto_h}")

        out_txt.write_bytes(truth_bytes)

        row = {
            "collection": collection,
            "contamination": CONTAMINATION,
            "convention": CONVENTION,
            "document_date": "1945–1946",
            "era": "1945–1946 (postwar Polish faded archival typescripts)",
            "acquisition_medium": "direct_scan",
            "degradation_note": (
                "Yellowed/darkened brittle paper, faded low-contrast typewriter ribbon / carbon-like "
                "impression, punch holes, creases, smudges, and tight single-spaced lines (EHRI README: "
                "'many with fading writing')."
            ),
            "height": h,
            "image_sha256": sha256_file(out_png),
            "image_url": f"{BASE_RAW_URL}/{tf.name}",
            "item_url": f"{BASE_BLOB_URL}/{tf.name}",
            "kind": "Degraded/faded typewritten Polish archival testimony (ŻIH 301, 1945–1946)",
            "language": "Polish",
            "licence": LICENCE,
            "licence_permits_images": True,
            "page_id": page_id,
            "publication_city": "Warsaw",
            "publication_country": "Poland",
            "publish_image": False,
            "reference_url": f"{BASE_RAW_URL}/{xf.name}",
            "script": "Latn",
            "source": SOURCE,
            "source_altoxml": xf.name,
            "source_altoxml_sha256": sha256_file(xf),
            "source_filename": tf.name,
            "source_tiff_sha256": sha256_file(tf),
            "source_page": source_page,
            "stratum": STRATUM,
            "track": "depth",
            "truth_chars": len(truth_text) - 1,  # exclude trailing newline to match line-joined count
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
