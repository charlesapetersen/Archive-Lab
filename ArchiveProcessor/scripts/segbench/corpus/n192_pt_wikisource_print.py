#!/usr/bin/env python3
"""Stage proofread pages of three Portuguese printed books (1614-1789).

Truth is Portuguese Wikisource ProofreadPage quality level 3 or 4 wikitext (Tier 2:
most pages have one proofreader and no second validator), extracted deterministically
from pinned revisions. Selection never looks at any OCR: within each book the eligible
pages are ordered by sha256(f"{SOURCE}:{slug}:{page}") and taken round-robin.

`meta_dir` holds `pt-pinned.json` (revision histories and image URLs) and `img/`.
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

STRATUM = "N192"
SOURCE = "pt-wikisource-print-1614-1789"
PAGES = 36
BOOKS = {
    "peregrinacam": ("Fernão Mendes Pinto, Peregrinaçam", "1614", "Lisbon"),
    "barros": ("João de Barros, Da Asia, Decada I", "1778", "Lisbon"),
    "porto": ("Descripção topografica, e historica da Cidade do Porto", "1789", "Porto"),
}
LICENCE = (
    "Page scans: public domain editions hosted by Wikimedia. Transcriptions: Portuguese "
    "Wikisource (pt.wikisource.org, ProofreadPage quality levels 3 and 4), CC BY-SA 4.0."
)
CONVENTION = (
    "Single page of a Portuguese printed book. Main text only; running headers, page numbers, "
    "signature marks and catchwords excluded. Original spelling and long s kept; words split "
    "across pages keep the printed half. NFC."
)
CONTAMINATION = (
    "Public-domain books from pinned Portuguese Wikisource revisions. Images stay outside the "
    "published repo (publish_image: false)."
)

# Templates that show their first positional parameter, and templates that show nothing.
SHOWN = {
    "c", "larger", "smaller", "x-larger", "xx-larger", "xxx-larger", "xx-smaller", "right", "fine",
    "sc", "smallcaps", "cursivo", "dropcap", "capitular", "gcapitular", "dropinitial",
    "término de palavra hifenizada", "hífen-fim",
}
HIDDEN = {"dhr", "nop"}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip().lower()
    args = [p.strip() for p in parts[1:] if not re.match(r"\s*[\w -]+\s*=", p)]
    if name == "s":
        return "ſ"
    if name == "st":
        return "ﬅ"
    if name in HIDDEN:
        return ""
    if name == "w" and args:
        return args[-1]
    if name in {"começo de palavra hifenizada", "hífen"} and args:
        return args[0] + "-"
    if name in SHOWN and args:
        return args[0]
    raise ValueError(f"unreviewed template {name!r}")


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) not in ("3", "4"):
        raise ValueError("not proofread")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<section\b[^>]*/>|<nowiki\s*/>", "", text)
    if re.search(r"<(ref|ol|ul|li|table|gallery|math|score|includeonly|nowiki)\b", text, re.I) or "{|" in text:
        raise ValueError("footnote, list, table or media on page")
    text = re.sub(r"\[\[\s*w:[^\[\]|]*\|([^\[\]|]*)\]\]", r"\1", text)
    if "[[" in text:
        raise ValueError("wiki link on page")
    text = text.replace("'''", "").replace("''", "")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = re.sub(r"</?br\s*/?>|</?(?:div|poem|p|center)\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:small|big|b|i|span|sup)\b[^>]*>|<hr[^>]*>", "", text, flags=re.I)
    text = unescape(text).replace("\xa0", " ")
    if re.search(r"[<>{}|=]", text):
        raise ValueError("leftover markup")
    text = unicodedata.normalize("NFC", text)
    text = "\n".join(re.sub(r" {2,}", " ", line.lstrip(":").strip()) for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 500:
        raise ValueError("under 500 characters")
    return text


def proofreader(revisions: list[dict]) -> str:
    """Return who first proofread the final level-3/4 run; revisions are oldest first."""
    user = None
    for rev in revisions:
        found = re.search(r'<pagequality\s+level="(\d+)"', rev["content"])
        if found and found.group(1) in ("3", "4"):
            user = user or rev["user"]
        else:
            user = None
    if not user or re.search(r"bot\b", user, re.I):
        raise ValueError(f"no human proofreader: {user!r}")
    return user


def select(books: dict) -> list[tuple[str, int, str]]:
    queues = {}
    for slug in BOOKS:
        book = books[slug]
        eligible = []
        for page, revisions in book["pages"].items():
            try:
                proofreader(revisions)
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
    pinned = meta_dir / "pt-pinned.json"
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
        work, year, city = BOOKS[slug]
        rows.append({
            "stratum": STRATUM, "track": "breadth", "source": SOURCE, "page_id": pid,
            "source_page": number, "source_reference": f"Página:{index}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": work,
            "language": "Portuguese", "script": "Latn", "era": "1614–1789 (Portuguese printed books)",
            "document_date": year, "document_type": "printed book",
            "publication_city": city, "publication_country": "Brazil" if city == "Rio de Janeiro" else "Portugal",
            "kind": f"Portuguese printed book, {city} ({year})",
            "item_url": "https://pt.wikisource.org/wiki/" + urllib.parse.quote(f"Galeria:{index}"),
            "image_url": book["images"][str(page)],
            "reference_url": f"https://pt.wikisource.org/wiki/Special:PermanentLink/{revid}",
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
