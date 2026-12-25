#!/usr/bin/env python3
"""Freeze 12 pages of Karl Benedikt Hase's 1841 Greek diary (GSA 108/2925, LAGOOS TEI/XML + Weimar IIIF)."""
from __future__ import annotations

import argparse
import html
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image

import common as corpus
import extension_manifest as ext

STRATUM = "N318"
SOURCE = "lagoos-hase-1841-greek-diary"
ZENODO_RECORD_URL = "https://zenodo.org/records/21623964"
ZENODO_XML_URL = (
    "https://zenodo.org/api/records/21623964/files/"
    "Hase_%CE%97%CE%9C%CE%95%CE%A1_1841_ed_Barton_Hrynevych_Shadrin_Telesca.xml/content"
)
IIIF_MANIFEST_URL = "https://ores.klassik-stiftung.de/ords/rest_api/iiif/digi_gsa/432006/manifest"
ARCHIVE_ITEM_URL = "https://ores.klassik-stiftung.de/ords/f?p=401:2:::::P2_QUELLE,P2_ID:1,432006"

# 12 diverse, ultra-clean diary pages spanning Jan–Sep 1841 (0 <unclear>/<gap>/<blackening>/<del>/<note>,
# 24–27 lines each, 96.4–97.2% Greek alphabetic characters vs Latin after stripping editorial English regesta).
SELECTED_PAGES = [18, 30, 46, 51, 57, 69, 79, 96, 103, 114, 141, 154]

LICENCE = (
    "TEI/XML transcription: William M. Barton, Mariia Hrynevych, Lev Shadrin, Chiara Telesca (eds.), "
    "The Secret Diary of K. B. Hase – 1841 (xml), LAGOOS project (FWF Grant DOI 10.55776/Y1519, "
    "University of Innsbruck, Zenodo 21623964, 2026-07-27), CC-BY-4.0. "
    "Digital scans: Klassik Stiftung Weimar, Goethe- und Schiller-Archiv, GSA 108/2925 "
    "(IIIF manifest license: Public Domain); publish_image=false."
)

CONVENTION = (
    "Original-script polytonic Greek Unicode (NFC-normalized; zero transliteration, zero LLM edits) "
    "extracted deterministically from the LAGOOS TEI/XML edition (Zenodo 21623964, 2026-07-27). "
    "Line breaks follow <lb/>; editorial English regesta summaries (encoded as <hi style='font-style: italic;'> "
    "blocks with >60 chars and Latin > Greek letter count) are dropped because they are modern editorial "
    "summaries not printed on the manuscript page. Inline XML tags (<rs>, <work>, <hi>, language tags) are "
    "stripped while keeping their visible text verbatim. Printed French pocket-diary calendar headers "
    "(month, weekday, saint, day counts) remain in the ground truth because they are physically printed on "
    "each page scan. Selected 12 non-consecutive diary pages across Jan–Sep 1841 with zero <unclear>, "
    "<gap>, <blackening>, <del>/strikethrough, or <note> tags. Original IIIF JPEG bytes are copied verbatim "
    "without re-encoding. Note on register: Hase wrote his 19c Paris diary in archaising/Ancient Greek "
    "cursive handwriting with scholarly abbreviations expanded by the LAGOOS editors."
)

CONTAMINATION = (
    "Post-CHURRO-DS release: Zenodo 21623964 was published 2026-07-27. "
    "Audited against CHURRO-DS cbeaba69 via pinned churro_audit_stream.py "
    "(see ArchiveProcessor/segbench-results/bench-corpus/N318-churro-audit.json). "
    "Strictly disjoint from all existing Greek strata (E8, N3, N57, N73, N84, N93, N96, N97, N99, "
    "N101, N105, N135, N137, N214, N311, N312, N315). "
    "Exclude any future model trained on LAGOOS/Hase GSA 108/2925 Transkribus or Zenodo image-text pairs."
)


def extract_page_lines(body_xml: str) -> list[str]:
    """Extract visible manuscript+header lines, dropping modern English regesta."""
    chunks = re.split(r"<lb\b[^>]*/>", body_xml)
    lines: list[str] = []
    for content in chunks[1:]:
        content = re.split(r"</ab>", content)[0]
        stripped = html.unescape(re.sub(r"<[^>]+>", "", content))
        stripped = unicodedata.normalize("NFC", re.sub(r"\s+", " ", stripped).strip())
        if not stripped:
            continue
        if "font-style: italic" in content and len(stripped) > 60:
            grc = sum(1 for ch in stripped if "GREEK" in unicodedata.name(ch, ""))
            lat = sum(1 for ch in stripped if "LATIN" in unicodedata.name(ch, ""))
            if lat > grc:
                continue
        lines.append(stripped)
    return lines


def stage(xml_path: Path, img_dir: Path, out_dir: Path, keep: bool = False) -> list[dict]:
    raw_xml = xml_path.read_text(encoding="utf-8")
    parts = re.split(r"<pb\b([^>]*)/>", raw_xml)
    by_page: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        m = re.search(r'n="(\d+)"', parts[i])
        if m:
            by_page[int(m.group(1))] = parts[i + 1] if i + 1 < len(parts) else ""

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = ext.kept_root() / STRATUM
    kept_pages_dir = kept_dir / "pages"
    if keep:
        kept_pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for idx, n in enumerate(SELECTED_PAGES, start=1):
        body_xml = by_page[n]
        if re.search(r"<unclear\b|<gap\b|<blackening\b|<del\b|line-through|<note\b", body_xml):
            raise ValueError(f"Page {n} contains excluded editorial markup")
        lines = extract_page_lines(body_xml)
        truth = "\n".join(lines)
        grc = sum(1 for ch in truth if "GREEK" in unicodedata.name(ch, ""))
        lat = sum(1 for ch in truth if "LATIN" in unicodedata.name(ch, ""))
        pua = [hex(ord(ch)) for ch in truth if 0xE000 <= ord(ch) <= 0xF8FF]
        if pua:
            raise ValueError(f"Page {n} contains PUA chars: {pua}")
        if grc / max(1, grc + lat) < 0.95:
            raise ValueError(f"Page {n} Greek ratio too low: {grc}/{grc+lat}")

        img_path = img_dir / f"432006_{n}.jpg"
        raw_bytes = img_path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            width, height = im.size

        pid = f"gsa-108-2925-p{n:03d}"
        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_img.write_bytes(raw_bytes)
        dst_txt.write_bytes((truth + "\n").encode("utf-8"))
        if keep:
            shutil.copy2(dst_img, kept_pages_dir / dst_img.name)
            shutil.copy2(dst_txt, kept_pages_dir / dst_txt.name)

        date_header = lines[0] + " " + (lines[1] if len(lines) > 1 else "")
        img_url = (
            f"https://ores.klassik-stiftung.de/digilib/Scaler/IIIF/"
            f"gsa!Arbeitskopie!108!432006!432006_{n}/full/full/0/default.jpg"
        )
        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "source_filename": img_path.name,
                "collection": "Klassik Stiftung Weimar, Goethe- und Schiller-Archiv (GSA 108/2925)",
                "language": "Greek (19c archaising/Ancient Greek diary with printed French date headers)",
                "script": "Grek",
                "era": "1841 (19th-century cursive polytonic Greek personal diary)",
                "era_bucket": "1800_1899",
                "document_date": "1841",
                "publication_city": "Paris (held in Weimar)",
                "publication_country": "France",
                "kind": f"19c Greek cursive personal diary ({date_header[:60]})",
                "item_url": ARCHIVE_ITEM_URL,
                "image_url": img_url,
                "reference_url": ZENODO_RECORD_URL,
                "licence": LICENCE,
                "licence_permits_images": True,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": width,
                "height": height,
                "truth_lines": len(lines),
                "truth_chars": len(truth),
                "greek_chars": grc,
                "latin_chars": lat,
                "image_sha256": corpus.sha256(dst_img),
                "truth_sha256": corpus.sha256(dst_txt),
            }
        )

    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    if keep:
        shutil.copy2(out_dir / "source-pairs.jsonl", kept_dir / "source-pairs.jsonl")
    digest = corpus.sha256(out_dir / "source-pairs.jsonl")
    total_lines = sum(r["truth_lines"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_grc = sum(r["greek_chars"] for r in rows)
    total_lat = sum(r["latin_chars"] for r in rows)
    print(
        f"Staged {len(rows)} pages, {total_lines} lines, {total_chars} chars "
        f"(Grek={total_grc}, Latn={total_lat}, {100*total_grc/(total_grc+total_lat):.1f}% Grek) -> {out_dir}"
    )
    print(f"source-pairs.jsonl sha256: {digest}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xml", type=Path, required=True, help="Path to Hase_1841.xml")
    parser.add_argument("--img-dir", type=Path, required=True, help="Directory with 432006_<n>.jpg files")
    parser.add_argument("--out", type=Path, required=True, help="Output staging directory")
    parser.add_argument("--keep", action="store_true", help=f"Copy verified pairs to ext.kept_root()/{STRATUM}")
    args = parser.parse_args()
    stage(args.xml, args.img_dir, args.out, keep=args.keep)


if __name__ == "__main__":
    main()
