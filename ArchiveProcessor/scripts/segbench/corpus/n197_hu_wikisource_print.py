#!/usr/bin/env python3
"""Stage proofread pages of Tibád Antal, A román kérdés és a magyar nemzetiségi politika (Budapest, 1894).

Truth is Hungarian Wikisource ProofreadPage wikitext (quality level 3 or 4, Tier 2),
extracted deterministically from pinned revisions. Selection never looks at any OCR:
eligible pages are ordered by sha256(f"{SOURCE}:{page}") and the first PAGES are taken.

`meta_dir` holds `hu-pinned.json` (pinned revision histories and image URLs) and `img/`.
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

STRATUM = "N197"
SOURCE = "hu-wikisource-tibad-roman-kerdes-1894"
PAGES = 36
INDEX = "Tibád Antal - A román kérdés.djvu"
WORK = "Tibád Antal, A román kérdés és a magyar nemzetiségi politika"
LICENCE = (
    "Page scans: public domain (Budapest, 1894; author died 1902), hosted by Wikimedia Commons. "
    "Transcriptions: Hungarian Wikisource (hu.wikisource.org), CC BY-SA 4.0."
)
CONVENTION = (
    "Single page of a Hungarian book printed in Budapest in 1894. Main text only; running "
    "headers and page numbers excluded; pages with footnotes excluded. Original spelling kept; "
    "words split across pages keep the printed half with its hyphen. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain pamphlet from pinned Hungarian Wikisource "
    "revisions; the same Google Books scan has a public machine-OCR text online. Images stay "
    "outside the published repo (publish_image: false)."
)

# Templates that show their first positional parameter, and templates that show nothing.
SHOWN = {
    "c", "sp", "sp-l", "xx-larger", "xxxx-larger", "x-larger", "larger", "smaller", "x-smaller",
    "right", "left", "bc", "block center", "narrow", "fine", "fine block", "smaller block",
    "x-smaller block", "u", "smallcaps", "dropinitial", "errata", "hwe", "közép",
}
HIDDEN = {
    "dhr", "nop", "rule", "custom rule", "asterism", "-=-", "block center/s", "block center/e",
    "fine block/s", "fine block/e", "üres sor", "blank line",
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
    if not level or level.group(1) not in ("3", "4"):
        raise ValueError("not proofread (level 3 or 4)")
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


def proofreaders(revisions: list[dict]) -> list[str]:
    """Humans who raised the page to level 3 or 4; revisions are oldest first."""
    users, previous = [], None
    for rev in revisions:
        found = re.search(r'<pagequality\s+level="(\d+)"\s+user="([^"]*)"', rev["content"])
        level = found.group(1) if found else None
        if level in ("3", "4") and level != previous:
            users.append(rev["user"])
        previous = level
    if previous not in ("3", "4") or not users or any(u.lower().endswith("bot") for u in users):
        raise ValueError(f"no human proofreading history: {users}")
    return users


def select(pages: dict) -> list[tuple[int, str]]:
    eligible = []
    for page, revisions in pages.items():
        try:
            proofreaders(revisions)
            truth = proofread_body(revisions[-1]["content"])
        except ValueError as err:
            print(f"skip {page}: {err}")
            continue
        key = hashlib.sha256(f"{SOURCE}:{page}".encode()).hexdigest()
        eligible.append((key, int(page), truth))
    print(f"{len(eligible)} eligible of {len(pages)} checked")
    return sorted((page, truth) for _, page, truth in sorted(eligible)[:PAGES])


def stage(meta_dir: Path, out_dir: Path) -> None:
    pinned = meta_dir / "hu-pinned.json"
    book = json.loads(pinned.read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, (page, truth) in enumerate(select(book["pages"]), 1):
        revid = book["pages"][str(page)][-1]["revid"]
        pid = f"tibad-{page:04d}"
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
        rows.append({
            "stratum": STRATUM, "track": "breadth", "source": SOURCE, "page_id": pid,
            "source_page": number, "source_reference": f"Oldal:{INDEX}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": WORK,
            "language": "Hungarian", "script": "Latn", "era": "1894 (Dual Monarchy print)",
            "document_date": "1894", "document_type": "printed book",
            "publication_city": "Budapest", "publication_country": "Hungary",
            "kind": "Hungarian printed political book, Budapest (1894)",
            "item_url": "https://hu.wikisource.org/wiki/" + urllib.parse.quote(f"Index:{INDEX}"),
            "image_url": book["images"][str(page)],
            "reference_url": f"https://hu.wikisource.org/wiki/Special:PermanentLink/{revid}",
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
