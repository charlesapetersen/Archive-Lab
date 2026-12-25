#!/usr/bin/env python3
"""Stage N355: William Caxton, Myrrour of the Worlde (Westminster, 1481, STC 24762).

Closes Tier 1.a slot ``en-type-incunabula-15c`` (15c-early 16c English
blackletter incunabula, 1476-1520) with 12 clean, secular, pure-prose
single-column folio pages spanning signatures b through m of the first
illustrated book printed in English.

Sources:
- Images: Cambridge University Library, Inc.2.J.1.1[3494], via Cambridge
  Digital Library (CUDL) IIIF Image API
  (https://cudl.lib.cam.ac.uk/view/PR-INC-00002-J-00001-00001-03494/1).
  CC-BY-NC (private local eval only; ``publish_image=False``).
- Transcriptions: Early English Books Online Text Creation Partnership
  (EEBO-TCP) Phase I, ``A68843.xml`` (STC 24762, ESTC S108124), CC0 1.0
  Public Domain
  (https://raw.githubusercontent.com/textcreationpartnership/A68843/master/A68843.xml).

GT policy (Tier 2 reference, external-human-unreviewed):
- Original-spelling diplomatic Late Middle English transcription keyed by
  EEBO-TCP Phase I from the same 1481 Caxton setting (STC 24762).
- Line-end hyphenation (``<g ref="char:EOLhyphen"/>``, ``<g ref="char:EOLunhyphen"/>``)
  joined; explicit combining abbreviation macrons/tildes
  (``<g ref="char:cmbAbbrStroke">`` -> U+0304) preserved; Caxton's virgule (``/``)
  and period punctuation preserved; Tironian et encoded as ``&`` per TCP
  convention; NFC normalized.
- Visual pixel checks against CUDL Inc.2.J.1.1[3494] confirmed exact 1:1
  edition/page alignment and applied two verified micro-corrections:
    1. p=21 (12r, line 2): TCP typo ``cest`` -> ``eest`` (clearly printed ``eest``).
    2. p=33 (18r, line 1): cross-page hyphenation boundary ``Athe-nes`` split
       so ``nes `` opens 18r rather than trailing 17v in the XML.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata
from PIL import Image

STRATUM = "N355"
SOURCE = "en-caxton-mirrour-1481"
WORK_URL = "https://cudl.lib.cam.ac.uk/view/PR-INC-00002-J-00001-00001-03494/1"
TCP_URL = "https://raw.githubusercontent.com/textcreationpartnership/A68843/master/A68843.xml"
IIIF_BASE = "https://images.lib.cam.ac.uk/iiif/PR-INC-00002-J-00001-00001-03494-000-{frame:05d}.jp2"
LICENCE = (
    "Images: Cambridge University Library CC-BY-NC (private local eval only, "
    "publish_image=false); Transcription: EEBO-TCP Phase I A68843 CC0 1.0 Public Domain."
)

# (tcp_pb_index, cudl_canvas_index, folio_label, cached_filename, topic)
PAGES = [
    (21, 20, "12r", "p021_c020_12r.jpg", "Ancient philosophers observing stars and lunar phases (sig. b4)"),
    (24, 23, "13v", "p024_c023_13v.jpg", "Natural philosophy and inquiry into the creation of heaven and earth"),
    (33, 32, "18r", "p033_c032_18r.jpg", "Three estates: clerks, knights, and labourers; Athens, Rome, and France (sig. c2)"),
    (42, 41, "22v", "p042_c041_22v.jpg", "Seven liberal arts, medicine, and music"),
    (53, 52, "28r", "p053_c052_28r.jpg", "Cosmology: the egg-shell sphere metaphor and ether (sig. d4)"),
    (88, 87, "45v", "p088_c087_45v.jpg", "Geography of Asia, Armenia, India, and Troy"),
    (104, 103, "53v", "p104_c103_53v.jpg", "Natural history: spiders, apes, hounds, weasels, and hedgehogs"),
    (117, 116, "60r", "p117_c116_60r.jpg", "Natural wonders: unquenchable springs, rivers, and fountains (sig. h4)"),
    (149, 148, "76r", "p149_c148_76r.jpg", "Astronomy: stars as instruments of nature and celestial motion (sig. k4)"),
    (156, 155, "79v", "p156_c155_79v.jpg", "Astronomy: star observers, instruments, and church clocks"),
    (168, 167, "85v", "p168_c167_85v.jpg", "History of science: Virgil's marvels and astronomy"),
    (182, 181, "92v", "p182_c181_92v.jpg", "Astronomy: Ptolemy's Almagest, star counts, and the twelve signs"),
]

# Visually verified corrections against CUDL Inc.2.J.1.1[3494] pixels.
PAGE_FIXES = {
    21: [("in the cest ", "in the eest ")],
    33: [("__PREPEND__", "nes ")],
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_tcp_page_text(xml_text: str, pb_index: int) -> str:
    body = xml_text[xml_text.find("<text"):]
    parts = re.split(r"(<pb\b[^>]*/>)", body)
    slot = (pb_index - 1) * 2 + 1
    if slot + 1 >= len(parts):
        raise ValueError(f"pb_index {pb_index} out of range (max {(len(parts) - 1) // 2})")
    raw = parts[slot + 1]
    # Join line-end hyphenated/unhyphenated words, keep explicit combining abbreviation strokes.
    s = re.sub(r'<g ref="char:EOLhyphen"/>\s*', "", raw)
    s = re.sub(r'<g ref="char:EOLunhyphen"/>\s*', "", s)
    s = re.sub(r'<g ref="char:cmbAbbrStroke">([^<]*)</g>', r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    s = re.sub(r"\s+", " ", s).strip()
    for old, new in PAGE_FIXES.get(pb_index, []):
        if old == "__PREPEND__":
            s = new + s
        else:
            if old not in s:
                raise ValueError(f"Expected substring {old!r} not found on pb_index={pb_index}")
            s = s.replace(old, new, 1)
    return unicodedata.normalize("NFC", s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/en-type-incunabula-15c"),
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/en-type-incunabula-15c/stage-N355"),
    )
    args = ap.parse_args()

    xml_path = args.cache / "A68843.xml"
    if not xml_path.is_file():
        raise FileNotFoundError(f"Missing {xml_path}; fetch A68843.xml first.")
    xml_text = xml_path.read_text(encoding="utf-8")

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for pb_idx, canvas_idx, folio, cached_fn, topic in PAGES:
        src_img = args.cache / "selected" / cached_fn
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing {src_img}; fetch selected images first.")

        gt_text = extract_tcp_page_text(xml_text, pb_idx)
        page_id = f"f{folio}_p{pb_idx:03d}"
        img_name = f"{SOURCE}__{page_id}.png"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        with Image.open(src_img) as im:
            rgb = im.convert("RGB")
            rgb.save(img_out, format="PNG", optimize=True)
            width, height = rgb.size

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text)
        total_chars += chars
        frame = canvas_idx + 1
        img_url = f"{IIIF_BASE.format(frame=frame)}/full/1600,/0/default.jpg"
        item_url = f"https://cudl.lib.cam.ac.uk/view/PR-INC-00002-J-00001-00001-03494/{frame}"

        rows.append(
            {
                "collection": (
                    "Cambridge University Library (Inc.2.J.1.1[3494], CUDL IIIF); "
                    "transcription via EEBO-TCP Phase I A68843 (STC 24762, CC0)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Original-spelling diplomatic Late Middle English transcription (EEBO-TCP Phase I "
                    "A68843, STC 24762). Line-end hyphenation joined; explicit combining abbreviation "
                    "strokes (U+0304) preserved; virgule (/) and period punctuation preserved; "
                    "Tironian et encoded as '&' per TCP convention; NFC normalized. Two pixel-verified "
                    "micro-corrections applied (p21: cest->eest; p33: prepend cross-page 'nes ')."
                ),
                "doc_type": "print",
                "document_date": "1481",
                "edition_url": WORK_URL,
                "era": "15c English incunabula (1481, William Caxton Westminster bastarda blackletter)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": item_url,
                "kind": f"15c English blackletter incunable — Myrrour of the Worlde, f. {folio} ({topic})",
                "language": "English",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Westminster",
                "publication_country": "England",
                "publish_image": False,
                "reference_url": TCP_URL,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"f. {folio} (CUDL canvas {canvas_idx}, TCP tcp:8571:{(pb_idx + 1) // 2})",
                "source_work": "Hier begynneth the book callid the myrrour of the worlde (William Caxton, Westminster, 1481, STC 24762)",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": 1,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:12s} | {width}x{height} | {chars:4d} chars | {gt_text[:50]}")

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
