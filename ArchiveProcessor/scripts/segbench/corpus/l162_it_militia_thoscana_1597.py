#!/usr/bin/env python3
"""Deterministic builder for L162: Ubaldini, Militia del gran duca di Thoscana (1597).

Source:
  - Scans: ProQuest EEBO PDF (34 spreads, 400 ppi 1-bit CCITT microfilm 1533:03,
    Cambridge University Library copy, DocView 2240938420).
  - Ground truth: EEBO-TCP Phase 2 XML (A14165, CC0 1.0 Universal),
    https://github.com/TextCreationPartnership/A14165

Selection rule:
  All <body> <pb> pages with >=400 chars and zero <gap>, <unclear>, <table>,
  <figure>, <g ref="char:punc">, or <g ref="char:cmbAbbrStroke"> tags.
  Yields 15 clean pages (19,729 truth chars, 930 diplomatic long-s chars).

Image processing:
  1. Extract lossless 1-bit PNG spreads via pdfimages.
  2. Detect vertical spine-shadow gutter in [0.47*w, 0.53*w] (darkest column).
  3. Detect and crop bottom ProQuest copyright footer strip.
  4. Split into L/R single-page crops, scale to 2,000 px longer edge, save
     grayscale JPEG (q=90).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image

NS = "{http://www.tei-c.org/ns/1.0}"
BLOCK_TAGS = {
    "p", "head", "item", "argument", "closer", "signed",
    "dateline", "trailer", "opener", "salute", "byline",
}
DEFAULT_CACHE = Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/it-eebo-a14165-militia-thoscana-1597")
DEFAULT_STAGING = Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/staging/it-eebo-a14165-militia-thoscana-1597")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def clean_text(raw: str) -> str:
    raw = unicodedata.normalize("NFC", raw)
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def parse_pages(xml_path: Path) -> list[dict]:
    root = ET.fromstring(xml_path.read_text(encoding="utf-8"))
    pages: list[dict] = []
    cur: dict | None = None

    def emit(s: str | None) -> None:
        if cur is not None and s:
            cur["buf"].append(s)

    def walk(el: ET.Element, in_front: bool = False, in_back: bool = False) -> None:
        nonlocal cur
        tag = el.tag.replace(NS, "")
        if tag == "front":
            in_front = True
        elif tag == "back":
            in_back = True
        if tag == "pb":
            cur = {
                "idx": len(pages),
                "n": el.attrib.get("n", ""),
                "facs": el.attrib.get("facs", ""),
                "in_front": in_front,
                "in_back": in_back,
                "buf": [],
                "gaps": 0,
                "unclear": 0,
                "tables": 0,
                "figures": 0,
                "cmb": 0,
                "punc": 0,
            }
            pages.append(cur)
            emit(el.tail)
            return
        if cur is not None:
            if tag == "gap":
                cur["gaps"] += 1
            elif tag == "unclear":
                cur["unclear"] += 1
            elif tag == "table":
                cur["tables"] += 1
            elif tag == "figure":
                cur["figures"] += 1
            elif tag == "g":
                ref = el.attrib.get("ref", "")
                if ref == "char:cmbAbbrStroke":
                    cur["cmb"] += 1
                elif ref == "char:punc":
                    cur["punc"] += 1
                elif ref in ("char:EOLhyphen", "char:EOLunhyphen"):
                    if el.tail:
                        cur["buf"].append(el.tail.lstrip())
                    return
        if tag in BLOCK_TAGS:
            emit("\n")
        if el.text and tag not in ("figDesc", "desc"):
            emit(el.text)
        for child in el:
            walk(child, in_front, in_back)
        if tag in BLOCK_TAGS:
            emit("\n")
        if el.tail:
            emit(el.tail)

    text_el = root.find(f".//{NS}text")
    assert text_el is not None, "Missing <text> element"
    walk(text_el)
    return pages


def detect_gutter_and_footer(im_l: Image.Image) -> tuple[int, int]:
    w, h = im_l.size
    px = im_l.tobytes()
    best_x, best_d = w // 2, -1.0
    for x in range(int(w * 0.47), int(w * 0.53)):
        col = px[x::w]
        d = sum(1 for b in col if b < 128) / h
        if d > best_d:
            best_d, best_x = d, x
    seen_footer = False
    footer_y = h
    white_run = 0
    for y in range(h - 1, h - 300, -1):
        row = px[y * w : (y + 1) * w]
        d = sum(1 for b in row if b < 128) / w
        if d > 0.03:
            seen_footer = True
            white_run = 0
        elif seen_footer and d < 0.01:
            white_run += 1
            if white_run >= 15:
                footer_y = y + white_run - 5
                break
    return best_x, footer_y


def crop_and_save(spread_path: Path, side: str, out_jpg: Path, max_edge: int = 2000) -> tuple[int, int, int, int]:
    im = Image.open(spread_path).convert("L")
    w, h = im.size
    gutter_x, footer_y = detect_gutter_and_footer(im)
    if side == "L":
        box = (0, 0, gutter_x, footer_y)
    else:
        box = (gutter_x, 0, w, footer_y)
    crop = im.crop(box)
    cw, ch = crop.size
    scale = max_edge / max(cw, ch)
    nw, nh = round(cw * scale), round(ch * scale)
    resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
    resized.save(out_jpg, format="JPEG", quality=90, optimize=True)
    return nw, nh, gutter_x, footer_y


def build(cache_dir: Path, staging_dir: Path) -> None:
    pdf_path = cache_dir / "A14165_Militia_Thoscana_1597.pdf"
    xml_path = cache_dir / "A14165.xml"
    assert pdf_path.is_file(), f"Missing {pdf_path}"
    assert xml_path.is_file(), f"Missing {xml_path}"

    spreads_dir = staging_dir / "spreads"
    spreads_dir.mkdir(parents=True, exist_ok=True)
    existing = sorted(spreads_dir.glob("spread-*.png"))
    if len(existing) != 34:
        subprocess.run(["pdfimages", "-png", str(pdf_path), str(spreads_dir / "spread")], check=True)
        existing = sorted(spreads_dir.glob("spread-*.png"))
    assert len(existing) == 34, f"Expected 34 spreads, got {len(existing)}"

    pack_dir = staging_dir / "pack"
    pack_dir.mkdir(parents=True, exist_ok=True)

    pdf_sha = sha256_file(pdf_path)
    xml_sha = sha256_file(xml_path)
    pages = parse_pages(xml_path)
    assert len(pages) == 68, f"Expected 68 <pb> entries, got {len(pages)}"

    convention = (
        "Fifteen clean interior <body> pages from EEBO-TCP Phase 2 A14165.xml (CC0 1.0) "
        "paired 1-to-1 with 400 ppi 1-bit CCITT microfilm two-page spreads extracted losslessly "
        "via pdfimages from ProQuest EEBO PDF A14165_Militia_Thoscana_1597.pdf (microfilm 1533:03, "
        "Cambridge University Library copy; 68 <pb> tags map 2-per-spread L/R to spreads 1-34). "
        "Selection rule: every <body> <pb> with >=400 chars and zero <gap>, <unclear>, <table>, "
        "<figure>, <g ref=\"char:punc\">, or <g ref=\"char:cmbAbbrStroke\"> tags (15 eligible). "
        "XML conversion: <g ref=\"char:EOLhyphen\"/> and <g ref=\"char:EOLunhyphen\"/> joined without "
        "hyphen or space; block tags mapped to newlines; whitespace collapsed per line; NFC normalized. "
        "Original 16th-century diplomatic long-s (ſ) and printer spellings are preserved verbatim. "
        "Images: vertical spine-shadow gutter detected in [0.47w, 0.53w], ProQuest copyright footer "
        "strip removed, scaled to 2,000 px longer edge, saved grayscale JPEG q=90."
    )

    records = []
    for p in pages:
        if p["in_front"] or p["in_back"]:
            continue
        if p["gaps"] or p["unclear"] or p["tables"] or p["figures"] or p["cmb"] or p["punc"]:
            continue
        txt = clean_text("".join(p["buf"]))
        if len(txt) < 400:
            continue
        spread_num = int(p["facs"].split(":")[-1])
        side = "L" if p["idx"] % 2 == 0 else "R"
        page_id = f"militia1597-s{spread_num:02d}{side}"
        jpg_name = f"{page_id}.jpg"
        txt_name = f"{page_id}.txt"
        out_jpg = pack_dir / jpg_name
        out_txt = pack_dir / txt_name
        spread_path = spreads_dir / f"spread-{spread_num - 1:03d}.png"
        width, height, gutter_x, footer_y = crop_and_save(spread_path, side, out_jpg)
        out_txt.write_text(txt, encoding="utf-8")
        records.append({
            "stratum": "L162",
            "track": "depth",
            "source": "eebo-tcp-a14165-militia-thoscana-1597",
            "page_id": page_id,
            "spread": spread_num,
            "side": side,
            "printed_page": p["n"],
            "tcp_facs": p["facs"],
            "language": "Italian",
            "script": "Latn",
            "era": "1597 (16th-century Renaissance Italian print on microfilm)",
            "kind": "Printed 16th-century Italian military ordinances with long-s (degraded microfilm)",
            "collection": "Petruccio Ubaldini, Militia del gran duca di Thoscana (London: R. Field, 1597; STC 24482 / ESTC S119613 / EEBO-TCP A14165)",
            "publication_city": "London",
            "publication_country": "United Kingdom",
            "item_url": "https://www.proquest.com/eebo/docview/2240938420",
            "edition_url": "https://github.com/TextCreationPartnership/A14165",
            "reference_url": "https://raw.githubusercontent.com/TextCreationPartnership/A14165/master/A14165.xml",
            "gt_origin": "external-human-verified",
            "publish_image": False,
            "licence": (
                "Transcription: EEBO-TCP Phase 2 (A14165), CC0 1.0 Universal. "
                "Images: ProQuest Early English Books Online (microfilm 1533:03, Cambridge University Library copy), "
                "private benchmark storage only; publish_image=false."
            ),
            "contamination": (
                "EEBO-TCP Phase 2 XML (A14165) is CC0 and mirrored on GitHub/OTA text corpora, so general-model "
                "text pretraining exposure is likely/unknown. ProQuest EEBO microfilm images are subscription-gated. "
                "Audited against pinned CHURRO-DS in L162-churro-audit.json."
            ),
            "convention": convention,
            "width": width,
            "height": height,
            "has_digits": bool(re.search(r"\d", txt)),
            "truth_chars": len(txt),
            "image_sha256": sha256_file(out_jpg),
            "truth_sha256": sha256_text(txt),
            "source_image_sha256": pdf_sha,
            "reference_source_sha256": xml_sha,
            "gutter_x": gutter_x,
            "footer_y": footer_y,
        })

    manifest_path = pack_dir / "manifest.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    print(f"Built {len(records)} pages into {pack_dir}")
    print(f"Total chars: {sum(r['truth_chars'] for r in records)}")
    print(f"PDF sha256: {pdf_sha}")
    print(f"XML sha256: {xml_sha}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--staging-dir", type=Path, default=DEFAULT_STAGING)
    args = ap.parse_args()
    build(args.cache_dir, args.staging_dir)


if __name__ == "__main__":
    main()
