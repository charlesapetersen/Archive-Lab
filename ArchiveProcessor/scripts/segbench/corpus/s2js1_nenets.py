#!/usr/bin/env python3
"""Stage N210 — Tundra Nenets (Castrén 1842-1846 field manuscripts, Zenodo 5759599).

Source:
  MC VIII SAMOIEDICA 2: JURAK-SAMOIEDICA 1: Line-aligned Ground Truth
  Finno-Ugrian Society & University of Innsbruck (Transkribus PAGE XML + microfilm JPGs)
  DOI: 10.5281/zenodo.5759599  |  Licence: CC-BY 4.0
  Archive: s2js1.zip (SHA-256 9a4ed1ec850e0245b17469d209f85f8fc1edeebb357b336f52f529ef0727ac81)

Convention:
  20 two-column microfilmed manuscript pages across s2js1_epic02b (12 pages)
  and s2js1_epic03b (8 pages). Each page contains Tundra Nenets verse in the left
  column and Swedish/Russian glosses in the right column, segmented into separate
  PAGE XML TextRegions. Output is column-major (title if present, left column,
  right column), NFC-normalized, one transcribed TextLine per line. Isolated
  top-right folio-number regions (1 line, x0 >= 1500) are omitted so recto and
  verso pages share one convention. Castrén's original Latin+diacritic orthography,
  pre-1918 Cyrillic glosses, and editorial marks (~, =, ¬) are preserved verbatim.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from PIL import Image

STRATUM_DEFAULT = "N210"
SOURCE = "s2js1_nenets"
ZIP_SHA256 = "9a4ed1ec850e0245b17469d209f85f8fc1edeebb357b336f52f529ef0727ac81"
ZENODO_URL = "https://zenodo.org/records/5759599"
ARCHIVE_URL = "https://zenodo.org/api/records/5759599/files/s2js1.zip/content"

SELECTED_PAGES: list[tuple[str, str]] = [
    ("s2js1_epic02b", "412"),
    ("s2js1_epic02b", "413"),
    ("s2js1_epic02b", "414"),
    ("s2js1_epic02b", "416"),
    ("s2js1_epic02b", "417"),
    ("s2js1_epic02b", "418"),
    ("s2js1_epic02b", "419"),
    ("s2js1_epic02b", "420"),
    ("s2js1_epic02b", "421"),
    ("s2js1_epic02b", "422"),
    ("s2js1_epic02b", "423"),
    ("s2js1_epic02b", "425"),
    ("s2js1_epic03b", "429"),
    ("s2js1_epic03b", "430"),
    ("s2js1_epic03b", "431"),
    ("s2js1_epic03b", "433"),
    ("s2js1_epic03b", "434"),
    ("s2js1_epic03b", "435"),
    ("s2js1_epic03b", "436"),
    ("s2js1_epic03b", "437"),
]

CONVENTION = (
    "One microfilmed manuscript page per image, two-column layout: Tundra Nenets "
    "epic verse in the left column and Swedish (with occasional pre-1918 Russian "
    "and Finnish) glosses in the right column. Use the Finno-Ugrian Society / "
    "University of Innsbruck PAGE XML transcription in column-major order "
    "(optional centered heading, then left column top-to-bottom, then right column "
    "top-to-bottom), NFC-normalized, one transcribed line per line. Omit isolated "
    "top-right folio-number stamps (single-line TextRegion with x0 >= 1500) so "
    "recto and verso pages share one convention. Preserve Castrén's original "
    "Latin+diacritic Tundra Nenets orthography, pre-1918 Cyrillic glosses, and "
    "diplomatic marks verbatim. Left-margin verse numbers are not in the published "
    "PAGE XML ground truth."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _region_bbox(el: ET.Element, rns: str) -> tuple[int, int, int, int]:
    co = el.find(f"{{{rns}}}Coords" if rns else "Coords")
    if co is None:
        return (0, 0, 0, 0)
    pts = [
        tuple(map(int, p.split(",")))
        for p in co.attrib.get("points", "").split()
        if "," in p
    ]
    if not pts:
        return (0, 0, 0, 0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def parse_pagexml(xml_bytes: bytes) -> tuple[str, list[dict]]:
    """Extract column-major NFC-normalized text from a two-column s2js1 PAGE XML."""
    root = ET.fromstring(xml_bytes)
    rns = root.tag.split("}")[0].strip("{") if "}" in root.tag else ""
    regions_info: list[tuple[tuple[int, int, int, int], list[str]]] = []

    for reg in root.iter(f"{{{rns}}}TextRegion" if rns else "TextRegion"):
        lines: list[str] = []
        for tl in reg.iter(f"{{{rns}}}TextLine" if rns else "TextLine"):
            te = tl.find(f"{{{rns}}}TextEquiv" if rns else "TextEquiv")
            if te is None:
                continue
            u = te.find(f"{{{rns}}}Unicode" if rns else "Unicode")
            if u is None or not u.text:
                continue
            cleaned = unicodedata.normalize("NFC", u.text).strip()
            if cleaned:
                lines.append(cleaned)
        if not lines:
            continue
        bb = _region_bbox(reg, rns)
        # Drop isolated top-right folio-number stamp (e.g. "413")
        if len(lines) == 1 and bb[0] >= 1500 and bb[1] < 150:
            continue
        regions_info.append((bb, lines))

    def sort_key(item: tuple[tuple[int, int, int, int], list[str]]) -> tuple[int, int, int]:
        (x0, y0, _, _), lines = item
        # Centered 1-line title at top goes first
        if len(lines) == 1 and y0 < 150 and 300 <= x0 < 900:
            return (0, y0, x0)
        # Left column before right column
        col = 1 if x0 < 500 else 2
        return (col, y0, x0)

    regions_info.sort(key=sort_key)
    all_lines: list[str] = []
    meta_regs: list[dict] = []
    for bb, lines in regions_info:
        all_lines.extend(lines)
        meta_regs.append({"bbox": list(bb), "lines": len(lines)})
    text = "\n".join(all_lines) + "\n"
    return text, meta_regs


def stage(zip_path: Path, out_dir: Path, stratum: str) -> dict:
    if not zip_path.exists():
        raise FileNotFoundError(zip_path)
    zip_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    if zip_sha != ZIP_SHA256:
        raise ValueError(f"s2js1.zip SHA-256 mismatch: {zip_sha} != {ZIP_SHA256}")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pairs_path = out_dir / "source-pairs.jsonl"

    rows: list[dict] = []
    total_lines = 0
    total_chars = 0

    with zipfile.ZipFile(zip_path) as zf:
        for booklet, page_num in SELECTED_PAGES:
            img_member = f"{booklet}/{page_num}.jpg"
            xml_member = f"{booklet}/page/{page_num}.xml"
            img_bytes = zf.read(img_member)
            xml_bytes = zf.read(xml_member)

            text, _ = parse_pagexml(xml_bytes)
            txt_bytes = text.encode("utf-8")
            if "\ufffd" in text:
                raise ValueError(f"Replacement char in {xml_member}")

            page_id = f"{booklet}_{page_num}"
            stem = f"{SOURCE}__{page_id}"
            img_out = pages_dir / f"{stem}.jpg"
            txt_out = pages_dir / f"{stem}.txt"
            img_out.write_bytes(img_bytes)
            txt_out.write_bytes(txt_bytes)

            with Image.open(img_out) as im:
                width, height = im.size

            img_sha = sha256_bytes(img_bytes)
            txt_sha = sha256_bytes(txt_bytes)
            n_lines = len(text.splitlines())
            n_chars = len(text)
            total_lines += n_lines
            total_chars += n_chars

            rows.append(
                {
                    "stratum": stratum,
                    "source": SOURCE,
                    "page_id": page_id,
                    "booklet": booklet,
                    "title": f"Castrén Tundra Nenets field manuscript {booklet}, p. {page_num}",
                    "language": "Tundra Nenets (with Swedish/Russian glosses)",
                    "script": "Latn+Cyrl",
                    "era": "19th century (1842–1846)",
                    "date_note": "1842–1846",
                    "kind": "Microfilmed handwritten linguistic field manuscript (two-column parallel text)",
                    "collection": "National Library of Finland, M. A. Castrén Manuscripta, MC VIII Samoiedica 2 (Finno-Ugrian Society & University of Innsbruck)",
                    "publication_country": "Finland / Russia",
                    "licence": "CC-BY 4.0 (Zenodo 5759599; Finno-Ugrian Society & University of Innsbruck)",
                    "licence_permits_images": True,
                    "publish_image": False,
                    "image_url": f"{ZENODO_URL} ({img_member})",
                    "item_url": ZENODO_URL,
                    "work_url": ZENODO_URL,
                    "reference_url": ZENODO_URL,
                    "reference_file_sha256": sha256_bytes(xml_bytes),
                    "source_archive_sha256": ZIP_SHA256,
                    "image_sha256": img_sha,
                    "image_source_sha256": img_sha,
                    "truth_sha256": txt_sha,
                    "truth_chars": n_chars,
                    "truth_lines": n_lines,
                    "width": width,
                    "height": height,
                    "over_cap": False,
                    "convention": CONVENTION,
                    "contamination": (
                        "Public CC-BY 4.0 Zenodo dataset (DOI 10.5281/zenodo.5759599) "
                        "published 2021. General web exposure for modern LLMs/VLMs is unknown."
                    ),
                }
            )

    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    return {
        "stratum": stratum,
        "pages": len(rows),
        "total_lines": total_lines,
        "total_chars": total_chars,
        "pairs_path": str(pairs_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--zip",
        type=Path,
        default=Path(
            os.path.expanduser(
                "~/Library/Caches/ArchiveSuiteRehearsal/W52.ancient-nenets-s2js1/content"
            )
        ),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(
            os.path.expanduser(
                "~/Library/Caches/ArchiveSuiteRehearsal/W52.ancient-nenets-s2js1/stage-N210"
            )
        ),
    )
    parser.add_argument("--stratum", default=STRATUM_DEFAULT)
    args = parser.parse_args()
    summary = stage(args.zip, args.out, args.stratum)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
