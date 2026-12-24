#!/usr/bin/env python3
"""Stage validated pages of four Lviv Ukrainian books (1895-1903).

Truth is Ukrainian Wikisource ProofreadPage quality level 4 wikitext with a proofreader
and a different validator, both human, extracted deterministically from pinned
revisions. Selection never looks at any OCR: within each book the eligible pages are
ordered by sha256(f"{SOURCE}:{slug}:{page}") and taken round-robin until PAGES are chosen.

`meta_dir` holds `uk-pinned.json` (revision histories and image URLs) and `img/`.
"""
import argparse
import hashlib
from html import unescape
import json
from pathlib import Path
import re
import shutil
import unicodedata
import urllib.parse

from PIL import Image

import common as corpus

STRATUM = "N190"
SOURCE = "uk-wikisource-lviv-print-1895-1903"
PAGES = 36
BOOKS = {
    "makovei": ("Осип Маковей, Весняні бурі", "1895"),
    "maupassant": ("Ґі де Мопассан, Дика пані і иньші оповіданя", "1899"),
    "pontoppidan": ("Генрік Понтоппідан, Із хат", "1899"),
    "kleist": ("Генріх Кляйст, Маркіза О… (передмова Івана Франка)", "1903"),
}
LICENCE = (
    "Page scans: public domain editions hosted by Wikimedia. Transcriptions: Ukrainian "
    "Wikisource (uk.wikisource.org, ProofreadPage quality level 4), CC BY-SA 4.0."
)
CONVENTION = (
    "Single page of a Ukrainian book printed in Lviv in pre-Soviet Galician orthography. Main "
    "text only; running headers, page numbers and signature marks excluded. Original spelling "
    "kept, printed errors included; words split across pages keep the printed half with its "
    "hyphen. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain books from pinned Ukrainian Wikisource "
    "revisions. Images stay outside the published repo (publish_image: false)."
)

# Templates that show their first positional parameter, and templates that show nothing.
SHOWN = {
    "c", "sp", "sp-l", "xx-larger", "xxxx-larger", "x-larger", "larger", "smaller", "x-smaller",
    "right", "left", "bc", "block center", "narrow", "fine", "fine block", "smaller block",
    "x-smaller block", "u", "smallcaps", "dropinitial", "errata", "hwe",
}
HIDDEN = {
    "dhr", "nop", "rule", "custom rule", "asterism", "-=-", "block center/s", "block center/e",
    "fine block/s", "fine block/e",
}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip().lower()
    args = [p.strip() for p in parts[1:] if not re.match(r"\s*[a-z0-9_-]+\s*=", p)]
    if name == "gap":
        return " "
    if name in HIDDEN:
        return ""
    if name == "uc" and args:
        return args[0].upper()
    if name == "hws" and args:
        return args[0] + "-"
    if name in SHOWN and args:
        return args[0]
    raise ValueError(f"unreviewed template {name!r}")


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) != "4":
        raise ValueError("not validated (level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if re.search(r"<(ref|ol|ul|li|table|gallery|math|score|section|includeonly|nowiki)\b", text, re.I) or "{|" in text:
        raise ValueError("footnote, list, table or media on page")
    if "[[" in text:
        raise ValueError("wiki link on page")
    text = text.replace("'''", "").replace("''", "")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = re.sub(r"<br\s*/?>|</?(?:div|poem|p)\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:small|big|b|i|span)\b[^>]*>|<hr[^>]*>", "", text, flags=re.I)
    text = unescape(text).replace("\xa0", " ")
    if re.search(r"[<>{}\[\]|=]", text):
        raise ValueError("leftover markup")
    text = unicodedata.normalize("NFC", text)
    text = "\n".join(re.sub(r" {2,}", " ", line.lstrip(":").strip()) for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 500:
        raise ValueError("under 500 characters")
    return text


def validators(revisions: list[dict]) -> tuple[str, str]:
    """Return (proofreader, validator) for the final level-4 run; revisions are oldest first."""
    proofreader = validator = None
    previous = None
    for rev in revisions:
        found = re.search(r'<pagequality\s+level="(\d+)"\s+user="([^"]*)"', rev["content"])
        level = found.group(1) if found else None
        if level == "3" and previous != "3":
            proofreader = rev["user"]
        if level == "4" and previous != "4":
            validator = rev["user"]
        previous = level
    if not proofreader or not validator or previous != "4":
        raise ValueError("no proofread-then-validated history")
    if proofreader == validator or any(u.lower().endswith("bot") for u in (proofreader, validator)):
        raise ValueError(f"not two humans: {proofreader} / {validator}")
    return proofreader, validator


def select(books: dict) -> list[tuple[str, int, str]]:
    queues = {}
    for slug, book in books.items():
        eligible = []
        for page, revisions in book["pages"].items():
            try:
                validators(revisions)
                truth = proofread_body(revisions[-1]["content"])
            except ValueError as err:
                print(f"skip {slug}/{page}: {err}")
                continue
            key = hashlib.sha256(f"{SOURCE}:{slug}:{page}".encode()).hexdigest()
            eligible.append((key, int(page), truth))
        queues[slug] = sorted(eligible)
        print(f"{slug}: {len(eligible)} eligible of {len(book['pages'])} checked")
    chosen: list[tuple[str, int, str]] = []
    while len(chosen) < PAGES and any(queues.values()):
        for slug in BOOKS:
            if queues[slug] and len(chosen) < PAGES:
                _, page, truth = queues[slug].pop(0)
                chosen.append((slug, page, truth))
    return sorted(chosen, key=lambda c: (c[0], c[1]))


def stage(meta_dir: Path, out_dir: Path) -> None:
    pinned = meta_dir / "uk-pinned.json"
    books = json.loads(pinned.read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, (slug, page, truth) in enumerate(select(books), 1):
        book = books[slug]
        index = book["index"]
        revid = book["pages"][str(page)][-1]["revid"]
        pid = f"{slug}-{page:04d}"
        cached = meta_dir / "img" / f"{pid}.jpg"
        with Image.open(cached) as im:
            if im.format != "JPEG" or im.width < 800:
                raise ValueError(f"{pid}: {im.format} {im.width}px")
            width, height = im.size
            im.load()
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        shutil.copy2(cached, image)
        text.write_bytes((truth + "\n").encode("utf-8"))
        work, year = BOOKS[slug]
        rows.append({
            "stratum": STRATUM, "track": "breadth", "source": SOURCE, "page_id": pid,
            "source_page": number, "source_reference": f"Сторінка:{index}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": work,
            "language": "Ukrainian", "script": "Cyrl", "era": "1895–1903 (Galician Ukrainian books)",
            "document_date": year, "document_type": "printed book",
            "publication_city": "Lviv", "publication_country": "Ukraine",
            "kind": f"Ukrainian printed book, Lviv ({year})",
            "item_url": "https://uk.wikisource.org/wiki/" + urllib.parse.quote(f"Індекс:{index}"),
            "image_url": book["images"][str(page)],
            "reference_url": f"https://uk.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "licence": LICENCE, "licence_permits_images": True, "publish_image": False,
            "convention": CONVENTION, "contamination": CONTAMINATION,
            "width": width, "height": height,
            "truth_lines": len(truth.splitlines()), "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image), "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("meta_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir)


if __name__ == "__main__":
    main()
