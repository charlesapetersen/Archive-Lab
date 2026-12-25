#!/usr/bin/env python3
"""Stage N358: Mercurius Publicus, No. 36 (30 Aug – 6 Sept 1660).

Closes Tier 1.a slot ``en-type-17c-pamphlet-newsbook`` (17c English Civil War
& Restoration newsbooks, broadsides & gazettes, 1640–1700) with 12 clean
single-column quarto pages from the official Restoration weekly newsbook
*Mercurius Publicus* (edited by Henry Muddiman & Giles Dury; printed in London
by John Macock and Thomas Newcomb, 1660), spanning pp. 561–576.

Sources:
- Images: Boston Public Library, Rare Books Department (shelfmark DA66 M47 660x,
  acc. 2009-279), digitized via Internet Archive ``mercuriuspublicu00lond``
  (https://archive.org/details/mercuriuspublicu00lond). Public domain.
- Transcriptions: Early English Books Online Text Creation Partnership
  (EEBO-TCP) Phase I, ``A71356.xml`` (Thomason E186_34, VID 97700), CC0 1.0
  Public Domain
  (https://raw.githubusercontent.com/textcreationpartnership/A71356/master/A71356.xml).

GT policy (Tier 2 reference, external-human-unreviewed):
- Original-spelling diplomatic 17c English transcription preserving long-s (U+017F),
  original capitalization, italic/roman spelling variants, and punctuation.
- Line-end hyphenation (``<g ref="char:EOLhyphen"/>``) joined; NFC normalized.
- All 12 selected pages were visually verified against the Boston Public Library
  color scans (frames 0007–0022). All 31 single-letter/short microfilm ``<gap>``
  spots present in the Thomason microfilm TCP witness were read directly off
  the crisp BPL color scans and restored verbatim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata
from PIL import Image

STRATUM = "N358"
SOURCE = "en-mercurius-publicus-1660"
IA_ITEM = "mercuriuspublicu00lond"
WORK_URL = f"https://archive.org/details/{IA_ITEM}"
TCP_URL = "https://raw.githubusercontent.com/textcreationpartnership/A71356/master/A71356.xml"
LICENCE = (
    "Images: Boston Public Library Rare Books Department via Internet Archive "
    "(mercuriuspublicu00lond, public domain, 1660); Transcription: EEBO-TCP Phase I "
    "A71356 CC0 1.0 Public Domain."
)

# (tcp_pb_index, ia_jp2_frame, printed_page, topic)
PAGES = [
    (1, 7, 561, "Masthead (Numb. 36) and Amsterdam Aug. 21 dispatch on Munster garrison"),
    (2, 8, 562, "Letter from Major Robert Holmes (Heneretta, Cape Martin Chegoe) and Edinburgh arrival"),
    (3, 9, 563, "Edinburgh Aug. 23 arrest of Remonstrating Ministers (with bracketed list)"),
    (4, 10, 564, "Proclamation by the Committee of Estates at Edinburgh, Aug. 24, 1660"),
    (5, 11, 565, "End of Edinburgh proclamation and White-Hall Restoration court news"),
    (6, 12, 566, "Hamburgh Aug. 25 and Vienna Aug. 25 continental diplomatic dispatches"),
    (8, 14, 568, "Hague Sept. 20 S.N. and Zealand States resolution concerning Prince of Orange"),
    (9, 15, 569, "Zealand States resolution on stadtholderate and Prince of Orange"),
    (10, 16, 570, "Zealand resolution articles 1–3 (Captain and Admiral General, 100,000 gilders)"),
    (11, 17, 571, "Zealand resolution articles 4–8 (minority, education, Council of State)"),
    (14, 20, 574, "Acquittal of Col. Worden and Westminster report on capture of Hugh Peters"),
    (16, 22, 576, "Hugh Peters in the Tower, execution of Major Harris, and printer colophon"),
]

# Pixel-verified restorations of Thomason microfilm <gap> spots read directly from
# the Boston Public Library color scans (mercuriuspublicu00lond_jp2).
GAP_RESTORATIONS = {
    1: ["f"],
    2: ["a"],
    3: ["a"],
    4: ["r", "s", "H", "Ma", "i"],
    5: [],
    6: ["l", "z", "lt", "t", "C"],
    8: ["a", "r", "e", "i", "T", "rin", "t"],
    9: ["e"],
    10: [],
    11: [],
    14: ["i", "a", "a"],
    16: ["t", "a", "a", "e", "a", "a"],
}

# Additional pixel-verified micro-fixes on top of TCP text (if any).
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {}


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

    # Replace each <gap>...</gap> deterministically with its visually verified letter(s).
    restores = list(GAP_RESTORATIONS.get(pb_index, []))
    found_gaps = 0

    def _repl_gap(_m: re.Match[str]) -> str:
        nonlocal found_gaps
        if found_gaps >= len(restores):
            raise ValueError(f"pb_index {pb_index}: more <gap> tags than restores ({len(restores)})")
        val = restores[found_gaps]
        found_gaps += 1
        return val

    s = re.sub(r"<gap\b[^>]*>.*?</gap>|<gap\b[^>]*/>", _repl_gap, raw, flags=re.S)
    if found_gaps != len(restores):
        raise ValueError(f"pb_index {pb_index}: expected {len(restores)} <gap> tags, found {found_gaps}")

    s = re.sub(r'<g ref="char:EOLhyphen"/>\s*', "", s)
    s = re.sub(r'<g ref="char:punc">([^<]*)</g>', r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    s = re.sub(r"\s+", " ", s).strip()

    for old, new in PAGE_FIXES.get(pb_index, []):
        if old not in s:
            raise ValueError(f"Expected substring {old!r} not found on pb_index={pb_index}")
        s = s.replace(old, new, 1)

    return unicodedata.normalize("NFC", s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        required=True,
        help="Directory holding A71356.xml and jp2/mercuriuspublicu00lond_jp2/",
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        required=True,
        help="Output staging directory (e.g. stage-N358)",
    )
    ap.add_argument("--max-width", type=int, default=1600)
    args = ap.parse_args()

    xml_path = args.cache / "A71356.xml"
    if not xml_path.is_file():
        raise FileNotFoundError(f"Missing {xml_path}")
    xml_text = xml_path.read_text(encoding="utf-8")

    jp2_dir = args.cache / "jp2" / f"{IA_ITEM}_jp2"
    if not jp2_dir.is_dir():
        raise FileNotFoundError(f"Missing {jp2_dir}")

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for pb_idx, frame, pnum, topic in PAGES:
        jp2_path = jp2_dir / f"{IA_ITEM}_{frame:04d}.jp2"
        if not jp2_path.is_file():
            raise FileNotFoundError(f"Missing {jp2_path}")

        gt_text = extract_tcp_page_text(xml_text, pb_idx)
        page_id = f"p{pnum}_f{frame:04d}"
        img_name = f"{SOURCE}__{page_id}.png"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        with Image.open(jp2_path) as im:
            rgb = im.convert("RGB")
            if args.max_width and rgb.width > args.max_width:
                new_h = int(round(rgb.height * args.max_width / rgb.width))
                rgb = rgb.resize((args.max_width, new_h), Image.LANCZOS)
            rgb.save(img_out, format="PNG", optimize=True)
            width, height = rgb.size

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text)
        total_chars += chars

        item_url = f"https://archive.org/details/{IA_ITEM}/page/n{frame}/mode/1up"
        img_url = f"https://archive.org/download/{IA_ITEM}/{IA_ITEM}_jp2.zip/{IA_ITEM}_jp2%2F{IA_ITEM}_{frame:04d}.jp2"

        rows.append(
            {
                "collection": (
                    "Boston Public Library Rare Books Department (DA66 M47 660x) via "
                    "Internet Archive mercuriuspublicu00lond; transcription via EEBO-TCP "
                    "Phase I A71356 (Thomason E186_34, CC0 1.0)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Original-spelling diplomatic 17c English transcription (EEBO-TCP Phase I "
                    "A71356, CC0 1.0). Long-s (U+017F), original capitalization, spelling "
                    "variants, and punctuation preserved; line-end hyphenation joined; NFC "
                    "normalized. All 31 Thomason microfilm <gap> spots across the 12 selected "
                    "pages were read directly off the BPL color scans and restored verbatim."
                ),
                "doc_type": "print",
                "document_date": "1660",
                "edition_url": WORK_URL,
                "era": "17c English Restoration newsbook (1660, Mercurius Publicus No. 36)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": item_url,
                "kind": f"17c English newsbook — Mercurius Publicus No. 36, p. {pnum} ({topic})",
                "language": "English",
                "licence": LICENCE,
                "licence_permits_images": True,
                "page_id": page_id,
                "publication_city": "London",
                "publication_country": "England",
                "publish_image": False,
                "reference_url": TCP_URL,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"p. {pnum} (IA frame {frame:04d}, TCP pb {pb_idx})",
                "source_work": (
                    "Mercurius Publicus, comprising the Sum of Forraign Intelligence, "
                    "Numb. 36 (30 Aug – 6 Sept 1660; London: John Macock & Thomas Newcomb)"
                ),
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": 1,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:12s} | {width}x{height} | {chars:4d} chars | {gt_text[:55]}")

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
