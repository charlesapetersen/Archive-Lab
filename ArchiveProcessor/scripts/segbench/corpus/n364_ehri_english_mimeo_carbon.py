#!/usr/bin/env python3
"""Deterministic builder for N364: Mid-20c English mimeographed & carbon-copy archival reports.

Source:
  EHRI Multilingual Dataset (FloChiff/ehri-dataset, data/english, CC BY 4.0).
  20 full single-page scans across 8 distinct archival documents (1938–1945) spanning
  three EHRI Online Editions collections:
    - BeGrenzte Flucht (1938):
        * EHRI-BF-19380509b_EN (4p, 1938-05-09, London — faded spirit-duplicated / carbon copy)
        * EHRI-BF-19380718_EN (1p, 1938-07-18, Rajka — "C O P Y." carbon circular)
        * EHRI-BF-19380810_EN (1p, 1938-08-10, London — carbon copy / stencil letter)
    - Diplomatic Reports (1939–1943, US Foreign Service):
        * EHRI-DR-19390125-US (3p: _02, _05, _08; 1939-01-25, Bucharest)
        * EHRI-DR-19400712-US (2p: _02, _03; 1940-07-12, Bucharest)
        * EHRI-DR-19421116-US (3p: _02, _05, _07; 1942-11-16, Istanbul)
        * EHRI-DR-19430127-US (1p: _02; 1943-01-27, Istanbul)
    - Early Holocaust Testimony (1945):
        * EHRI-ET-YV3549264 (5p: _02, _04, _06, _07, _09; 1945-07, London — JCIO mimeograph)

  Visually verified 2026-12-25: authentic faded carbon copies, spirit-duplicated/stencil
  mimeographs with ink flecks, aged/yellowed/gray-brown duplicating paper, punch holes,
  and minor ghosting/strikeovers. Closes Tier 1.a slot en-type-20c-mimeo-carbon.

Determinism:
  - Converts each source JPEG to lossless RGB PNG (optimize=False, compress_level=6).
  - Extracts ALTO v4 XML TextLines sorted by (VPOS, HPOS), NFC-normalized, joining non-empty
    String CONTENT tokens with single spaces; strips empty lines.
  - Verifies image dimensions match ALTO Page WIDTH/HEIGHT and SHA-256 of all inputs/outputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

STRATUM = "N364"
SOURCE = "ehri-english-mimeo-carbon"
DEFAULT_RAW = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-ehri-english/raw"
)
DEFAULT_STAGE = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-ehri-english/stage_n364"
)

SELECTED_PAGES = [
    "EHRI-BF-19380509b_EN_01",
    "EHRI-BF-19380509b_EN_02",
    "EHRI-BF-19380509b_EN_03",
    "EHRI-BF-19380509b_EN_04",
    "EHRI-BF-19380718_EN_01",
    "EHRI-BF-19380810_EN_01",
    "EHRI-DR-19390125-US_02",
    "EHRI-DR-19390125-US_05",
    "EHRI-DR-19390125-US_08",
    "EHRI-DR-19400712-US_02",
    "EHRI-DR-19400712-US_03",
    "EHRI-DR-19421116-US_02",
    "EHRI-DR-19421116-US_05",
    "EHRI-DR-19421116-US_07",
    "EHRI-DR-19430127-US_02",
    "EHRI-ET-YV3549264_02",
    "EHRI-ET-YV3549264_04",
    "EHRI-ET-YV3549264_06",
    "EHRI-ET-YV3549264_07",
    "EHRI-ET-YV3549264_09",
]

DOC_META = {
    "EHRI-BF-19380509b_EN": {
        "collection": "EHRI Online Editions — BeGrenzte Flucht (London, 1938-05-09)",
        "date": "1938-05-09",
        "city": "London",
        "country": "United Kingdom",
        "kind": "Mid-20c English faded carbon/spirit-duplicated archival letter (1938)",
    },
    "EHRI-BF-19380718_EN": {
        "collection": "EHRI Online Editions — BeGrenzte Flucht (Rajka, 1938-07-18)",
        "date": "1938-07-18",
        "city": "Rajka",
        "country": "Hungary",
        "kind": "Mid-20c English carbon-copy circular letter (1938)",
    },
    "EHRI-BF-19380810_EN": {
        "collection": "EHRI Online Editions — BeGrenzte Flucht (London, 1938-08-10)",
        "date": "1938-08-10",
        "city": "London",
        "country": "United Kingdom",
        "kind": "Mid-20c English carbon/stencil archival letter (1938)",
    },
    "EHRI-DR-19390125-US": {
        "collection": "EHRI Online Editions — Diplomatic Reports (US Legation Bucharest, 1939-01-25)",
        "date": "1939-01-25",
        "city": "Bucharest",
        "country": "Romania",
        "kind": "Mid-20c English diplomatic dispatch carbon/typescript (1939)",
    },
    "EHRI-DR-19400712-US": {
        "collection": "EHRI Online Editions — Diplomatic Reports (US Legation Bucharest, 1940-07-12)",
        "date": "1940-07-12",
        "city": "Bucharest",
        "country": "Romania",
        "kind": "Mid-20c English diplomatic dispatch carbon/typescript (1940)",
    },
    "EHRI-DR-19421116-US": {
        "collection": "EHRI Online Editions — Diplomatic Reports (US Consulate General Istanbul, 1942-11-16)",
        "date": "1942-11-16",
        "city": "Istanbul",
        "country": "Turkey",
        "kind": "Mid-20c English single-spaced diplomatic report carbon/typescript (1942)",
    },
    "EHRI-DR-19430127-US": {
        "collection": "EHRI Online Editions — Diplomatic Reports (US Consulate General Istanbul, 1943-01-27)",
        "date": "1943-01-27",
        "city": "Istanbul",
        "country": "Turkey",
        "kind": "Mid-20c English single-spaced diplomatic report carbon/typescript (1943)",
    },
    "EHRI-ET-YV3549264": {
        "collection": "EHRI Online Editions — Early Holocaust Testimony (Jewish Central Information Office, London, 1945-07)",
        "date": "1945-07",
        "city": "London",
        "country": "United Kingdom",
        "kind": "Mid-20c English mimeographed stencil survivor report (1945)",
    },
}

BASE_RAW_URL = "https://raw.githubusercontent.com/FloChiff/ehri-dataset/main/data/english"
BASE_BLOB_URL = "https://github.com/FloChiff/ehri-dataset/blob/main/data/english"

CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69). "
    "Exclude all EHRI-dataset-trained Kraken models (including ehri_nfd_9720.mlmodel and any "
    "English EHRI model) from scoring on N364. See N364-churro-audit.json."
)

CONVENTION = (
    "Full single-page scan of a mid-20c English mimeographed, spirit-duplicated, or carbon-copy "
    "archival report (EHRI Multilingual Dataset, 1938–1945). Read lines top to bottom (tie-breaking "
    "left to right), preserving original orthography, typewriter punctuation, abbreviations, "
    "page numbers, and capitalisation as transcribed in the published ALTO v4 XML; marginal "
    "handwritten archival additions and struck-out text are excluded per EHRI guidelines."
)

LICENCE = (
    "EHRI Multilingual Dataset (European Holocaust Research Infrastructure / Floriane Chiffoleau "
    "et al.; FloChiff/ehri-dataset): Creative Commons Attribution 4.0 International (CC BY 4.0). "
    "Original documents held by participating EHRI archives via EHRI Online Editions."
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

    rows: list[dict] = []
    for page_id in SELECTED_PAGES:
        xf = raw_dir / f"{page_id}.xml"
        jf = raw_dir / f"{page_id}.jpg"
        if not xf.exists():
            raise SystemExit(f"Missing XML: {xf}")
        if not jf.exists():
            raise SystemExit(f"Missing JPEG: {jf}")

        doc_key, page_num_str = page_id.rsplit("_", 1)
        source_page = int(page_num_str)
        meta = DOC_META[doc_key]

        lines, alto_w, alto_h = extract_alto_lines(xf)
        if not lines:
            raise SystemExit(f"No lines extracted from {xf}")
        truth_text = "\n".join(lines) + "\n"
        truth_bytes = truth_text.encode("utf-8")

        out_png = pages_dir / f"{SOURCE}__{page_id}.png"
        out_txt = pages_dir / f"{SOURCE}__{page_id}.txt"

        with Image.open(jf) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            rgb.save(out_png, format="PNG", optimize=False, compress_level=6)

        if alto_w and alto_h and (w != alto_w or h != alto_h):
            raise SystemExit(
                f"Dimension mismatch on {page_id}: img={w}x{h} vs alto={alto_w}x{alto_h}"
            )

        out_txt.write_bytes(truth_bytes)

        row = {
            "acquisition_medium": "direct_scan",
            "collection": meta["collection"],
            "contamination": CONTAMINATION,
            "convention": CONVENTION,
            "document_date": meta["date"],
            "era": "1938–1945 (mid-20c English mimeographed & carbon-copy archival reports)",
            "height": h,
            "image_sha256": sha256_file(out_png),
            "image_url": f"{BASE_RAW_URL}/{jf.name}",
            "item_url": f"{BASE_BLOB_URL}/{jf.name}",
            "kind": meta["kind"],
            "language": "English",
            "licence": LICENCE,
            "licence_permits_images": True,
            "page_id": page_id,
            "publication_city": meta["city"],
            "publication_country": meta["country"],
            "publish_image": False,
            "reference_url": f"{BASE_RAW_URL}/{xf.name}",
            "script": "Latn",
            "source": SOURCE,
            "source_altoxml": xf.name,
            "source_altoxml_sha256": sha256_file(xf),
            "source_filename": jf.name,
            "source_jpeg_sha256": sha256_file(jf),
            "source_page": source_page,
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
