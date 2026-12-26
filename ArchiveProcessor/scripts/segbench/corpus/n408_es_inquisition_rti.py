#!/usr/bin/env python3
"""Deterministic extractor for N408 — 17c–18c Mexican Inquisition trial dossiers.

Closes Tier 1.a Spanish slot ``es-hw-inquisition-16c-18c`` with 12 visually
inspected, unwatermarked manuscript folios spanning 6 distinct Holy Office of
the Inquisition trials from The Huntington Library (San Marino, CA) via the
scholarly digital edition *Reading the Inquisition* (readingtheinquisition.org,
directed by Karen Melvin, Bates College & Sylvia Sellers-García, Boston College):

  - Item 45 (2p, 1643, Veracruz): Trial of Catalina Enrriquez (law of Moses)
  - Item 44 (2p, 1661, Mexico City): Trial of Melchor Diaz de Possadas (blasphemy)
  - Item 42 (2p, 1775, Puebla de los Ángeles): Trial of Joseph Jorge Fernández Arévalo (heretical blasphemy)
  - Item 40 (2p, 18c, Teticpac/Mexico): Trial of Antonio Montoro (soliciting)
  - Item 39 (2p, 1735, Taxco/Zitácuaro): Trial of Bernardo Reyna (polygamy)
  - Item 37 (2p, 1778, Veracruz): Trial of Miguel de Zaragoza (printed religious images in shoes)

All 6 source manuscripts are public-domain historical records (1643–1778); The
Huntington Library requires no permission or fee to reproduce images of its
public-domain manuscripts. Frozen with ``publish_image=False`` and
``licence_permits_images=True`` (private evaluation / benchmark use).

Transcription convention: semi-diplomatic scholarly human transcription from
Reading the Inquisition (preserves original spelling, punctuation, capitalization,
and accents; expands abbreviations and separates joined words per project
guidelines). Deterministic HTML-to-UTF-8-NFC extraction strips editorial
bracket markers such as ``[signature]`` (keeping the written name).

Images are transposed upright via ``ImageOps.exif_transpose()`` (all 12 raw
JPEGs carry EXIF orientation=6) and downscaled to max 2400px long edge (JPEG
quality=90) with zero EXIF metadata retained.
"""

from __future__ import annotations

import argparse
import hashlib
import html as htmllib
import json
import pathlib
import re
import unicodedata
from PIL import Image, ImageOps

STRATUM = "N408"
SOURCE = "rti-huntington-es-inquisition"
DEFAULT_CACHE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n406-es-inquisition"
MAX_LONG_EDGE = 2400

PAGES: list[dict[str, object]] = [
    {
        "item_id": 45,
        "pid": 1524,
        "case": "Trial of Catalina Enrriquez for observing the law of Moses",
        "document_date": "1643",
        "era": "17c Mexican Inquisition trial dossier (1643; Veracruz / Mexico City)",
        "publication_city": "Veracruz / Mexico City",
    },
    {
        "item_id": 45,
        "pid": 1482,
        "case": "Trial of Catalina Enrriquez for observing the law of Moses",
        "document_date": "1643",
        "era": "17c Mexican Inquisition trial dossier (1643; Veracruz / Mexico City)",
        "publication_city": "Veracruz / Mexico City",
    },
    {
        "item_id": 44,
        "pid": 1369,
        "case": "Trial of Melchor Diaz de Possadas for blasphemy",
        "document_date": "1661",
        "era": "17c Mexican Inquisition trial dossier (1661; Mexico City)",
        "publication_city": "Mexico City",
    },
    {
        "item_id": 44,
        "pid": 1384,
        "case": "Trial of Melchor Diaz de Possadas for blasphemy",
        "document_date": "1661",
        "era": "17c Mexican Inquisition trial dossier (1661; Mexico City)",
        "publication_city": "Mexico City",
    },
    {
        "item_id": 42,
        "pid": 1206,
        "case": "Trial of Joseph Jorge Fernández Arévalo for heretical blasphemy",
        "document_date": "1775",
        "era": "18c Mexican Inquisition trial dossier (1770–1775; Puebla de los Ángeles)",
        "publication_city": "Puebla de los Ángeles",
    },
    {
        "item_id": 42,
        "pid": 1219,
        "case": "Trial of Joseph Jorge Fernández Arévalo for heretical blasphemy",
        "document_date": "1775",
        "era": "18c Mexican Inquisition trial dossier (1770–1775; Puebla de los Ángeles)",
        "publication_city": "Puebla de los Ángeles",
    },
    {
        "item_id": 40,
        "pid": 1166,
        "case": "Trial of Antonio Montoro for soliciting",
        "document_date": "18c",
        "era": "18c Mexican Inquisition trial dossier (Teticpac / Mexico City)",
        "publication_city": "Teticpac / Mexico City",
    },
    {
        "item_id": 40,
        "pid": 1171,
        "case": "Trial of Antonio Montoro for soliciting",
        "document_date": "18c",
        "era": "18c Mexican Inquisition trial dossier (Teticpac / Mexico City)",
        "publication_city": "Teticpac / Mexico City",
    },
    {
        "item_id": 39,
        "pid": 1093,
        "case": "Trial of Bernardo Reyna for polygamy",
        "document_date": "1735",
        "era": "18c Mexican Inquisition trial dossier (1733–1735; Taxco / Zitácuaro)",
        "publication_city": "Taxco / Zitácuaro",
    },
    {
        "item_id": 39,
        "pid": 1113,
        "case": "Trial of Bernardo Reyna for polygamy",
        "document_date": "1735",
        "era": "18c Mexican Inquisition trial dossier (1733–1735; Taxco / Zitácuaro)",
        "publication_city": "Taxco / Zitácuaro",
    },
    {
        "item_id": 37,
        "pid": 960,
        "case": "Trial of Miguel de Zaragoza for wearing printed religious images in his shoes",
        "document_date": "1778",
        "era": "18c Mexican Inquisition trial dossier (1778; Veracruz)",
        "publication_city": "Veracruz",
    },
    {
        "item_id": 37,
        "pid": 964,
        "case": "Trial of Miguel de Zaragoza for wearing printed religious images in his shoes",
        "document_date": "1778",
        "era": "18c Mexican Inquisition trial dossier (1778; Veracruz)",
        "publication_city": "Veracruz",
    },
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_transcription(raw_html: str) -> str:
    m = re.search(r'<div id="transcription-preview-in-translate-tab">(.*?)</div>', raw_html, re.S)
    if not m:
        raise ValueError("Missing transcription-preview-in-translate-tab div")
    body = m.group(1)
    body = re.sub(r"<(?:br\s*/?|/p|/tr|/div)>", "\n", body, flags=re.I)
    body = re.sub(r"<[^>]+>", "", body)
    text = htmllib.unescape(body)
    # Strip editorial [signature] marker while preserving the name
    text = re.sub(r"\[\s*signature\s*\]", "", text, flags=re.I)
    lines = [re.sub(r"[ \t\xa0]+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    result = unicodedata.normalize("NFC", "\n".join(lines))
    assert "[" not in result and "]" not in result, f"Unexpected editorial bracket in text: {result}"
    assert "<" not in result and ">" not in result, f"Leaked HTML tag in text: {result}"
    return result


def prepare_image(src_path: pathlib.Path, dst_path: pathlib.Path) -> tuple[int, int]:
    with Image.open(src_path) as im:
        upright = ImageOps.exif_transpose(im)
        if upright.mode != "RGB":
            upright = upright.convert("RGB")
        w, h = upright.size
        long_edge = max(w, h)
        if long_edge > MAX_LONG_EDGE:
            scale = MAX_LONG_EDGE / float(long_edge)
            new_size = (int(round(w * scale)), int(round(h * scale)))
            upright = upright.resize(new_size, Image.Resampling.LANCZOS)
        # Save without EXIF so orientation is permanently baked into pixels
        upright.save(dst_path, format="JPEG", quality=90, optimize=True)
        return upright.size


def stage(cache_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pairs_path = out_dir / "source-pairs.jsonl"

    candidates = json.loads((cache_dir / "candidates.json").read_text(encoding="utf-8"))
    cand_map = {(c["item_id"], c["pid"]): c for c in candidates}
    script_sha = sha256_file(pathlib.Path(__file__))

    pairs: list[dict[str, object]] = []
    total_lines = 0
    total_chars = 0

    for idx, spec in enumerate(PAGES, 1):
        item_id = int(spec["item_id"])
        pid = int(spec["pid"])
        cand = cand_map[(item_id, pid)]

        raw_html = (cache_dir / "raw_html" / f"item{item_id}_pid{pid}.html").read_text(encoding="utf-8")
        text = extract_transcription(raw_html)
        gt_text = text + "\n"

        page_id = f"{STRATUM}-{idx:02d}"
        img_name = f"{SOURCE}__{page_id}.jpg"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_src = cache_dir / "images" / f"rti_{item_id}_{pid}.jpg"
        img_dst = pages_dir / img_name
        txt_dst = pages_dir / txt_name

        w, h = prepare_image(img_src, img_dst)
        txt_dst.write_text(gt_text, encoding="utf-8")

        img_sha = sha256_file(img_dst)
        txt_sha = sha256_file(txt_dst)
        n_lines = len([ln for ln in text.splitlines() if ln.strip()])
        total_lines += n_lines
        total_chars += len(gt_text)

        item_url = f"https://readingtheinquisition.org/items/show/{item_id}"
        ref_url = f"https://readingtheinquisition.org/transcribe/{item_id}/{pid}"

        pairs.append({
            "collection": "The Huntington Library, San Marino, CA — Mexican Inquisition Papers (via Reading the Inquisition)",
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit "
                "(metadata, passage, exact image SHA-256, held-out perceptual)."
            ),
            "convention": (
                "Semi-diplomatic scholarly human transcription from Reading the Inquisition "
                "(readingtheinquisition.org; Karen Melvin & Sylvia Sellers-García). Preserves "
                "original 17c–18c Spanish spelling, punctuation, capitalization, and accents; "
                "abbreviations expanded and joined words separated per project guidelines. "
                "Editorial [signature] tag stripped (name preserved); NFC-normalized."
            ),
            "doc_type": "handwriting",
            "document_date": str(spec["document_date"]),
            "edition_url": item_url,
            "era": str(spec["era"]),
            "extraction_script_sha256": script_sha,
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image": f"pages/{img_name}",
            "image_sha256": img_sha,
            "image_url": str(cand["image_url"]),
            "item_url": item_url,
            "kind": "17c–18c Spanish colonial Inquisition trial dossier manuscript",
            "language": "Spanish",
            "licence": "Public domain manuscript (The Huntington Library, San Marino, CA; no permission/fee required to reproduce); scholarly edition transcription via Reading the Inquisition",
            "licence_permits_images": True,
            "page_id": page_id,
            "publication_city": "Mexico City, Veracruz, Puebla de los Ángeles, and Taxco",
            "publication_country": "MX",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Latn",
            "source": SOURCE,
            "source_filename": img_name,
            "source_page": f"Reading the Inquisition item {item_id} / file {pid} ({spec['case']})",
            "source_work": str(spec["case"]),
            "stratum": STRATUM,
            "truth": f"pages/{txt_name}",
            "truth_chars": len(gt_text),
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "width": w,
        })
        print(f"  {page_id} item={item_id} pid={pid} {w}x{h} lines={n_lines:2d} chars={len(gt_text):4d}")

    with pairs_path.open("w", encoding="utf-8") as f:
        for row in pairs:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Staged {len(pairs)} pages to {out_dir} (lines={total_lines}, chars={total_chars})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=pathlib.Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    args = ap.parse_args()
    stage(args.cache_dir, args.out)


if __name__ == "__main__":
    main()
