#!/usr/bin/env python3
"""Stage proofread pages of Regulamentul Organic (Wallachia, 2nd edition, Bucharest, 1847).

Truth is Romanian Wikisource ProofreadPage wikitext (quality level 3, Tier 2),
extracted deterministically from pinned revisions. Pages with {{SIC}} (p. 14) and
table-of-contents / front-matter pages are excluded, leaving all 16 clean body pages
(PDF pages 7-8, 10-13, 15-24).

`meta_dir` holds `ro-pinned.json` (pinned revision histories and image URLs) and `rendered/`.
"""
import argparse
from html import unescape
import json
from pathlib import Path
import re
import shutil
import unicodedata
import urllib.parse

from PIL import Image

import common as corpus

STRATUM = "N204"
SOURCE = "ro-wikisource-regulamentul-organic-1847"
INDEX = "Regulamentul Organic (Wallachia, 2nd edition, 1847).pdf"
WORK = "Regulamentul Organic (Țara Românească, ed. a 2-a, Z. Carcaleki, Tipografia Curții)"
LICENCE = (
    "Page scans: public domain (Bucharest, 1847; official Wallachian constitutional text), "
    "hosted by Wikimedia Commons. Transcriptions: Romanian Wikisource (ro.wikisource.org), CC BY-SA 4.0."
)
CONVENTION = (
    "Single page of a Wallachian legal book printed in Romanian Cyrillic in Bucharest in 1847. "
    "Main text only; running headers, page numbers, and decorative rules excluded; page 14 "
    "(containing a {{SIC}} editorial correction) excluded. Original Romanian Cyrillic orthography "
    "as transcribed on ro.wikisource (including short-i rendered as Latin ĭ) kept. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain 1847 legal imprint from pinned Romanian "
    "Wikisource revisions; the underlying Wikimedia Commons PDF is a Google Books scan. "
    "Images stay outside the published repo (publish_image: false)."
)

SHOWN = {
    "c", "xxx-mai mare", "larger", "smaller", "x-larger", "x-smaller",
}
HIDDEN = {
    "interval", "nop", "dhr", "ppb", "sep", "c/s", "c/e", "an/s", "an/e", "rule",
}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip().lower()
    args = [p for p in parts[1:] if not re.match(r"\s*[a-z0-9_-]+\s*=", p)]
    if name in HIDDEN:
        return ""
    if name == "uc" and args:
        return args[0].upper()
    if name == "a+" and len(args) >= 2:
        return args[1]
    if name == "lsp" and len(args) >= 2:
        return "".join(args[1:])
    if name in SHOWN and args:
        return args[0]
    raise ValueError(f"unreviewed template {name!r} in {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) not in ("3", "4"):
        raise ValueError("not proofread (level 3 or 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if re.search(r"<(ref|ol|ul|li|table|gallery|math|score|section|includeonly|nowiki)\b", text, re.I) or "{|" in text:
        raise ValueError("footnote, list, table or media on page")
    text = re.sub(r"\[\[File:[^\]]+\]\]", "", text, flags=re.I)
    if "[[" in text:
        raise ValueError("wiki link on page")
    text = text.replace("'''", "").replace("''", "")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = re.sub(r"<br\s*/?>|</?(?:div|poem|p)\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:small|big|b|i|u|span)\b[^>]*>|<hr[^>]*>", "", text, flags=re.I)
    text = unescape(text).replace("\xa0", " ")
    if re.search(r"[<>{}\[\]|=]", text):
        raise ValueError(f"leftover markup: {re.findall(r'.{0,15}[<>{}\[\]|=].{0,15}', text)[:3]}")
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


def stage(meta_dir: Path, out_dir: Path) -> None:
    pinned = meta_dir / "ro-pinned.json"
    book = json.loads(pinned.read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, page_str in enumerate(sorted(book["pages"], key=int), 1):
        page = int(page_str)
        revisions = book["pages"][page_str]
        proofreaders(revisions)
        truth = proofread_body(revisions[-1]["content"])
        revid = revisions[-1]["revid"]
        pid = f"regorg-{page:04d}"
        cached = meta_dir / "rendered" / f"{pid}.jpg"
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
            "source_page": number, "source_reference": f"Pagină:{INDEX}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": WORK,
            "language": "Romanian", "script": "Cyrl", "era": "1847 (Wallachian Cyrillic print)",
            "document_date": "1847", "document_type": "printed legal code",
            "publication_city": "Bucharest", "publication_country": "Romania",
            "kind": "Romanian Cyrillic printed legal code, Bucharest (1847)",
            "item_url": "https://ro.wikisource.org/wiki/" + urllib.parse.quote(f"Index:{INDEX}"),
            "image_url": book["images"][page_str],
            "reference_url": f"https://ro.wikisource.org/wiki/Special:PermanentLink/{revid}",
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
