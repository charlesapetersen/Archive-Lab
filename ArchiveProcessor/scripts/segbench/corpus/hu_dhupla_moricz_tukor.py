#!/usr/bin/env python3
"""Stage the Móricz Zsigmond "Tükör 1914" notebook pages (dHUpla) for freeze_stratum.py."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image

SLUG = "o_mzs-tukor.tei.1914"
SOURCE = "dhupla-pim-moricz-tukor"
CACHE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/hu-dhupla-moricz-tukor-wwi"
ITEM_URL = "https://dhupla.hu/collection/moricz-zsigmond-tukor"
FIRST, LAST = 1, 30
MIN_NON_SPACE = 150


def extract(segment: str) -> tuple[str, set[str]]:
    soup = BeautifulSoup(segment, "html.parser")
    flags: set[str] = set()
    lines: list[str] = []
    cur: list[str] = []

    def flush() -> None:
        text = re.sub(r"[ \t\r\n\xa0]+", " ", "".join(cur).replace("¬", "")).strip()
        if text:
            lines.append(text)
        cur.clear()

    def walk(node) -> None:
        if isinstance(node, NavigableString):
            if type(node) is NavigableString:
                cur.append(str(node))
            return
        if not isinstance(node, Tag):
            return
        cls = set(node.get("class") or [])
        if cls & {"note", "vm_label", "modal"} or node.name == "img":
            return
        if {"noteicon", "sup"} <= cls:
            return
        if node.name == "a" and node.get_text(strip=True).startswith("[betoldás"):
            return
        if "gap" in cls:
            flags.add("gap")
            return
        if "unclear" in cls:
            flags.add("unclear")
        block = node.name in ("p", "br") or bool(cls & {"paragraph", "milestone", "div"})
        if block:
            flush()
        for child in node.children:
            walk(child)
        if block:
            flush()

    walk(soup)
    flush()
    return unicodedata.normalize("NFC", "\n".join(lines)), flags


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=Path, required=True)
    ap.add_argument("--stratum", required=True)
    args = ap.parse_args()

    raw = (CACHE / f"{SLUG}.html").read_text(encoding="utf-8")
    segments = {}
    for part in raw.split('<br class="pagebreak"')[1:]:
        m = re.match(r'\s*data-ref="#o:mzs-tukor1914\.facs/(IMAGE\d+)\.jpg"\s*/>', part)
        if m:
            segments[m.group(1)] = part[m.end():]

    pages = args.stage / "pages"
    if args.stage.exists():
        shutil.rmtree(args.stage)
    pages.mkdir(parents=True)
    rows = []
    for number in range(FIRST, LAST + 1):
        page = f"IMAGE{number:05d}"
        text, flags = extract(segments[page])
        non_space = len(re.sub(r"\s+", "", text))
        if flags or "[" in text or "]" in text or non_space < MIN_NON_SPACE:
            print("excluded", page, sorted(flags), non_space)
            continue
        image = pages / f"{SOURCE}__{page}.jpg"
        truth = pages / f"{SOURCE}__{page}.txt"
        shutil.copyfile(CACHE / "images" / f"{page}.jpg", image)
        truth.write_bytes((text + "\n").encode("utf-8"))
        with Image.open(image) as im:
            width, height = im.size
        rows.append({
            "stratum": args.stratum,
            "page_id": page,
            "source": SOURCE,
            "collection": "Móricz Zsigmond, Tükör 1914 (digital source edition, Petőfi Literary Museum, dHUpla 2021)",
            "language": "Hungarian",
            "script": "Latn",
            "kind": "Handwritten paper (pencil notebook, wartime diary and literary jottings)",
            "material": "paper",
            "era": "1914 CE",
            "era_bucket": "1850_1950",
            "publication_city": "Budapest",
            "publication_country": "Hungary",
            "findspot": "Budapest (PIM)",
            "host": "dhupla.hu",
            "item_url": ITEM_URL,
            "image_url": f"https://dhupla.hu/s/moricz-zsigmond-tukor/images/o:mzs-tukor1914.facs/{page}.jpg",
            "reference_url": ITEM_URL,
            "gt_tier": "external-human-verified",
            "licence": "In Copyright (rightsstatements.org InC 1.0, stated by the edition); private research bench copy, never published.",
            "licence_permits_images": False,
            "publish_image": False,
            "contamination": "Not a CHURRO-DS source. Exclude any HTR model trained on dHUpla/OSZK Hungarian literary manuscripts (including Transkribus models built from them).",
            "convention": "One notebook page image with the edition's transcription for that page break; historical spelling kept; the editor's in-text expansions of abbreviations are kept; notes, sic markers and insertion-point links removed. Pages with gaps, unclear readings or under 150 non-space characters excluded.",
            "width": width,
            "height": height,
            "truth_lines": len(text.splitlines()),
            "truth_chars": len(text),
            "image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
            "truth_sha256": hashlib.sha256(truth.read_bytes()).hexdigest(),
        })
    (args.stage / "source-pairs.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    print(len(rows), "pages", sum(r["truth_chars"] for r in rows), "chars", sum(r["truth_lines"] for r in rows), "lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
