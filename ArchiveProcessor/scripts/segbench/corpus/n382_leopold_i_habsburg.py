#!/usr/bin/env python3
"""Deterministic extractor & stager for N382: Autograph Letters of Emperor Leopold I (1657–1666).

Source:
  HTR Winter School 2025 - Early Modern German, Autograph Letters of Emperor Leopold I
  DOI: 10.5281/zenodo.17911243 (released 2025-12-12, CC-BY 4.0 transcriptions)
  Archives:
    - OÖLA (Oberösterreichisches Landesarchiv, Linz), HA Steyr, Sch. 1232, Fasz. 21 (1657–1658, to Count Lamberg)
    - ÖStA HHStA (Haus-, Hof- und Staatsarchiv, Wien), Große Korrespondenz, K. 33.1, Buch 1666–1667 (1666, to Count Pötting)

Selects 12 clean, 0-cipher, 0-gap pages (>=10 lines each; 9 with 0 unclear tags and 3 with 1
editor-transcribed unclear tag). Applies PIL.ImageOps.exif_transpose so EXIF-rotated HHStA
scans (orientation 6) are physically upright in the staged JPEGs.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import pathlib
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from typing import Any

from PIL import Image, ImageOps

STRATUM = "N382"
SOURCE_SLUG = "zenodo-17911243-leopold-i"
ZENODO_DOI = "10.5281/zenodo.17911243"
ZENODO_URL = "https://zenodo.org/records/17911243"

NS = {"p": "http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"}

# (subdir_match, prefix, doc_year, signature, recipient)
SELECTED_PAGES = [
    ("OÖLA_HA_Steyr", "0043_", 1657, "OÖLA, HA Steyr, Sch. 1232, Fasz. 21, Nr. 325-18_1", "Count Johann Maximilian von Lamberg"),
    ("OÖLA_HA_Steyr", "0047_", 1657, "OÖLA, HA Steyr, Sch. 1232, Fasz. 21, Nr. 325-19_1", "Count Johann Maximilian von Lamberg"),
    ("OÖLA_HA_Steyr", "0051_", 1657, "OÖLA, HA Steyr, Sch. 1232, Fasz. 21, Nr. 325-20_1", "Count Johann Maximilian von Lamberg"),
    ("OÖLA_HA_Steyr", "0065_", 1657, "OÖLA, HA Steyr, Sch. 1232, Fasz. 21, Nr. 325-47_1", "Count Johann Maximilian von Lamberg"),
    ("OÖLA_HA_Steyr", "0075_", 1657, "OÖLA, HA Steyr, Sch. 1232, Fasz. 21, Nr. 325-50_1", "Count Johann Maximilian von Lamberg"),
    ("OÖLA_HA_Steyr", "0087_", 1658, "OÖLA, HA Steyr, Sch. 1232, Fasz. 21, Nr. 325-73_1", "Count Johann Maximilian von Lamberg"),
    ("OÖLA_HA_Steyr", "0099_", 1658, "OÖLA, HA Steyr, Sch. 1232, Fasz. 21, Nr. 325-78_1", "Count Johann Maximilian von Lamberg"),
    ("ÖStA_HHStA", "0018_", 1666, "HHStA, GK, K. 33.1, Buch 1666-1667, fol. 18r", "Count Franz Eusebius von Pötting"),
    ("ÖStA_HHStA", "0029_", 1666, "HHStA, GK, K. 33.1, Buch 1666-1667, fol. 27v", "Count Franz Eusebius von Pötting"),
    ("ÖStA_HHStA", "0042_", 1666, "HHStA, GK, K. 33.1, Buch 1666-1667, fol. 41r", "Count Franz Eusebius von Pötting"),
    ("ÖStA_HHStA", "0044_", 1666, "HHStA, GK, K. 33.1, Buch 1666-1667, fol. 44r", "Count Franz Eusebius von Pötting"),
    ("ÖStA_HHStA", "0050_", 1666, "HHStA, GK, K. 33.1, Buch 1666-1667, fol. 50v", "Count Franz Eusebius von Pötting"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_index(custom: str) -> int:
    m = re.search(r"readingOrder\s*\{\s*index\s*:\s*(\d+)\s*;", custom or "")
    return int(m.group(1)) if m else 999999


def extract_page_text(xml_path: pathlib.Path) -> tuple[str, int, dict[str, int]]:
    tree = ET.parse(xml_path)
    page = tree.getroot().find("p:Page", NS)
    if page is None:
        raise ValueError(f"No Page element in {xml_path}")

    # Build region order from ReadingOrder if present
    region_order: dict[str, int] = {}
    ro = page.find("p:ReadingOrder", NS)
    if ro is not None:
        for ref in ro.findall(".//p:RegionRefIndexed", NS):
            rid = ref.attrib.get("regionRef", "")
            idx = int(ref.attrib.get("index", "999999"))
            if rid:
                region_order[rid] = idx

    regions = list(page.findall("p:TextRegion", NS))
    regions.sort(key=lambda r: (region_order.get(r.attrib.get("id", ""), parse_index(r.attrib.get("custom", ""))), r.attrib.get("id", "")))

    lines: list[str] = []
    tag_counts: dict[str, int] = {"unclear": 0, "gap": 0, "cipher": 0, "abbrev": 0}
    for reg in regions:
        tls = list(reg.findall("p:TextLine", NS))
        tls.sort(key=lambda tl: (parse_index(tl.attrib.get("custom", "")), tl.attrib.get("id", "")))
        for tl in tls:
            cust = tl.attrib.get("custom", "")
            for k in tag_counts:
                if f"{k} {{" in cust:
                    tag_counts[k] += 1
            te = tl.find("p:TextEquiv/p:Unicode", NS)
            if te is not None and te.text:
                s = unicodedata.normalize("NFC", te.text.replace("\xa0", " "))
                s = re.sub(r"[ \t]+", " ", s).strip()
                if s:
                    lines.append(s)

    if tag_counts["cipher"] > 0 or tag_counts["gap"] > 0:
        raise ValueError(f"Disallowed cipher/gap tag in {xml_path}: {tag_counts}")
    return "\n".join(lines), len(lines), tag_counts


def find_pair(extracted_root: pathlib.Path, subdir_match: str, prefix: str) -> tuple[pathlib.Path, pathlib.Path]:
    sub = None
    for d in sorted(extracted_root.iterdir()):
        if d.is_dir() and subdir_match in d.name:
            sub = d
            break
    if sub is None:
        raise FileNotFoundError(f"Subdir matching {subdir_match!r} not found in {extracted_root}")
    imgs = [p for p in sorted(sub.iterdir()) if p.is_file() and p.name.startswith(prefix) and p.suffix.lower() in (".jpg", ".jpeg")]
    xmls = [p for p in sorted((sub / "page").iterdir()) if p.is_file() and p.name.startswith(prefix) and p.suffix.lower() == ".xml"]
    if len(imgs) != 1 or len(xmls) != 1:
        raise FileNotFoundError(f"Expected 1 img and 1 xml for {subdir_match}/{prefix}, got {imgs} / {xmls}")
    return imgs[0], xmls[0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--extracted-root",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/leopold-i-17911243/extracted",
    )
    ap.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/N382",
    )
    args = ap.parse_args()

    pages_dir = args.out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []

    for idx, (subdir_match, prefix, year, signature, recipient) in enumerate(SELECTED_PAGES, 1):
        img_path, xml_path = find_pair(args.extracted_root, subdir_match, prefix)
        text, n_lines, tag_counts = extract_page_text(xml_path)
        archive_tag = "oola" if "OÖLA" in subdir_match else "hhsta"
        page_num = prefix.rstrip("_")
        page_id = f"{STRATUM}-{archive_tag}-{page_num}"

        # Normalize EXIF orientation physically so all readers see upright images.
        with Image.open(img_path) as im:
            exif_orient = im.getexif().get(274, 1) if im.getexif() else 1
            if exif_orient and exif_orient != 1:
                im_out = ImageOps.exif_transpose(im).convert("RGB")
                buf = io.BytesIO()
                im_out.save(buf, format="JPEG", quality=92, optimize=True)
                img_bytes = buf.getvalue()
                w, h = im_out.size
                rotated = True
            else:
                img_bytes = img_path.read_bytes()
                w, h = im.size
                rotated = False

        txt_bytes = (text + "\n").encode("utf-8")
        img_rel = f"pages/{SOURCE_SLUG}__{page_id}.jpg"
        txt_rel = f"pages/{SOURCE_SLUG}__{page_id}.txt"
        (args.out_dir / img_rel).write_bytes(img_bytes)
        (args.out_dir / txt_rel).write_bytes(txt_bytes)

        img_sha = sha256_bytes(img_bytes)
        txt_sha = sha256_bytes(txt_bytes)
        ref_url = f"{ZENODO_URL}#{archive_tag}:{page_num}"

        source_pairs.append({
            "stratum": STRATUM,
            "source": SOURCE_SLUG,
            "page_id": page_id,
            "archive": archive_tag,
            "signature": signature,
            "year": year,
            "recipient": recipient,
            "exif_transposed": rotated,
            "tag_counts": tag_counts,
            "image_file": img_rel,
            "image_sha256": img_sha,
            "width": w,
            "height": h,
            "truth_file": txt_rel,
            "truth_sha256": txt_sha,
            "truth_lines": n_lines,
            "truth_chars": len(text),
            "collection": "HTR Winter School 2025 - Early Modern German, Autograph Letters of Emperor Leopold I (Zenodo 17911243)",
            "contamination": (
                f"Source: {ZENODO_DOI} (released 2025-12-12, post-cutoff for most pretraining). "
                "7/12 pages are OÖLA HA Steyr Lamberg letters (1657–1658, not in the 1903 Pribram & Landwehr Pötting edition); "
                "5/12 pages are ÖStA HHStA Pötting letters (1666). Verified clean via pinned CHURRO-DS audit (see N382-churro-audit.json)."
            ),
            "convention": (
                "High-res colour archival photographs of autograph letters (OÖLA 2,406–2,501 x 3,598–3,743 px; HHStA 1,944 x 2,592 px, "
                "EXIF orientation physically transposed upright). Line-level PAGE-XML TextLine/TextEquiv/Unicode extracted in explicit "
                "ReadingOrder, NFC-normalized. Diplomatic 17c Habsburg German Kurrent with code-switched Latin/Spanish/Italian diplomatic phrases, "
                "original spelling, and quiet resolution of standard abbreviations per dataset guidelines. Excluded all cipher and gap pages; "
                "9/12 pages have 0 unclear tags and 3/12 pages have 1 editor-transcribed unclear tag."
            ),
            "data_source": (
                f"{signature} ({year}, Emperor Leopold I to {recipient}). "
                f"Extracted deterministically by n382_leopold_i_habsburg.py from {ZENODO_DOI}."
            ),
            "document_date": str(year),
            "document_type": "Habsburg imperial autograph diplomatic letters (Early Modern German Kurrent & Latin cursive)",
            "era": f"{year} (17c Habsburg imperial diplomatic Kurrent archives)",
            "era_bucket": "1600_1699",
            "image_url": ZENODO_URL,
            "item_url": ref_url,
            "kind": "Handwritten 17c Habsburg imperial administrative/diplomatic Kurrent (Emperor Leopold I)",
            "language": "German",
            "licence": "CC-BY 4.0 (transcriptions; archival image rights remain with ÖStA HHStA Wien and OÖLA Linz)",
            "licence_permits_images": False,
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Latn",
        })

        manifest_rows.append({
            "collection": "HTR Winter School 2025 - Early Modern German, Autograph Letters of Emperor Leopold I (Zenodo 17911243)",
            "contamination": (
                f"Source: {ZENODO_DOI} (released 2025-12-12, post-cutoff for most pretraining). "
                "7/12 pages are OÖLA HA Steyr Lamberg letters (1657–1658, not in the 1903 Pribram & Landwehr Pötting edition); "
                "5/12 pages are ÖStA HHStA Pötting letters (1666). Verified clean via pinned CHURRO-DS audit (see N382-churro-audit.json)."
            ),
            "convention": (
                "High-res colour archival photographs of autograph letters (OÖLA 2,406–2,501 x 3,598–3,743 px; HHStA 1,944 x 2,592 px, "
                "EXIF orientation physically transposed upright). Line-level PAGE-XML TextLine/TextEquiv/Unicode extracted in explicit "
                "ReadingOrder, NFC-normalized. Diplomatic 17c Habsburg German Kurrent with code-switched Latin/Spanish/Italian diplomatic phrases, "
                "original spelling, and quiet resolution of standard abbreviations per dataset guidelines. Excluded all cipher and gap pages; "
                "9/12 pages have 0 unclear tags and 3/12 pages have 1 editor-transcribed unclear tag."
            ),
            "data_source": (
                f"{signature} ({year}, Emperor Leopold I to {recipient}). "
                f"Extracted deterministically by n382_leopold_i_habsburg.py from {ZENODO_DOI}."
            ),
            "document_date": str(year),
            "document_type": "Habsburg imperial autograph diplomatic letters (Early Modern German Kurrent & Latin cursive)",
            "era": f"{year} (17c Habsburg imperial diplomatic Kurrent archives)",
            "era_bucket": "1600_1699",
            "height": h,
            "image_sha256": img_sha,
            "image_url": ZENODO_URL,
            "item_url": ref_url,
            "kind": "Handwritten 17c Habsburg imperial administrative/diplomatic Kurrent (Emperor Leopold I)",
            "language": "German",
            "licence": "CC-BY 4.0 (transcriptions; archival image rights remain with ÖStA HHStA Wien and OÖLA Linz)",
            "licence_permits_images": False,
            "page_id": page_id,
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Latn",
            "signature": signature,
            "source": SOURCE_SLUG,
            "stratum": STRATUM,
            "truth_chars": len(text),
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "width": w,
        })

    sp_path = args.out_dir / "source-pairs.jsonl"
    sp_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n", encoding="utf-8")
    mr_path = args.out_dir / "manifest-rows.jsonl"
    mr_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in manifest_rows) + "\n", encoding="utf-8")

    summary = {
        "stratum": STRATUM,
        "doi": ZENODO_DOI,
        "pages": len(manifest_rows),
        "total_lines": sum(r["truth_lines"] for r in manifest_rows),
        "total_chars": sum(r["truth_chars"] for r in manifest_rows),
        "years": sorted({int(r["document_date"]) for r in manifest_rows}),
        "exif_transposed_count": sum(1 for r in source_pairs if r["exif_transposed"]),
        "script_sha256": sha256_bytes(pathlib.Path(__file__).read_bytes()),
    }
    (args.out_dir / "stage-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
