#!/usr/bin/env python3
"""Stage proofread/validated pages of the Armenian newspaper Mshak (Tiflis, 1873).

Truth is Armenian Wikisource ProofreadPage wikitext (quality level 3 or 4, Tier 2),
extracted deterministically from pinned revisions across 8 issues (issues 3-6, 8-11;
10 crisp interior pages, excluding front pages with masthead templates, pages with
footnotes/links, and the faint scan issue 4 p. 3).

`meta_dir` holds `hy-pinned.json` (pinned revision histories and source URLs) and `rendered/`.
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

STRATUM = "N207"
SOURCE = "hy-wikisource-mshak-1873"
WORK = "Մշակ (Mshak, weekly newspaper, ed. Grigor Artsruni, Tiflis, 1873)"
LICENCE = (
    "Page scans: public domain (Tiflis, 1873; National Library of Armenia scans hosted by "
    "Wikimedia Commons). Transcriptions: Armenian Wikisource (hy.wikisource.org), CC BY-SA 4.0."
)
CONVENTION = (
    "Single interior broadsheet page of the 4-column Armenian newspaper Mshak printed in Tiflis "
    "in 1873 (classical Armenian orthography). Main text in column reading order as proofread on "
    "hy.wikisource; running headers and decorative rules excluded; front-page mastheads and pages "
    "with footnotes or wiki links excluded. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain 1873 Armenian newspaper from pinned Armenian "
    "Wikisource revisions paired with Wikimedia Commons PDF/DjVu scans. Images stay outside the "
    "published repo (publish_image: false)."
)

SHOWN = {
    "x-larger", "larger", "smaller", "աջաթև", "կենտրոն", "լայն",
}
HIDDEN = {
    "rule", "nop", "dhr",
}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip().lower()
    args = [p.strip() for p in parts[1:] if not re.match(r"\s*[a-z0-9_-]+\s*=", p)]
    if name in HIDDEN:
        return ""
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
    if "[[" in text:
        raise ValueError("wiki link on page")
    # Inline styled capitals in hy.wikisource sometimes start on a single newline inside a sentence.
    text = re.sub(r"(?<!\n)\n(?=<big>)", " ", text)
    text = text.replace("'''", "").replace("''", "")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = re.sub(r"<br\s*/?>|</?(?:div|poem|p|center)\b[^>]*>", "\n", text, flags=re.I)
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
    pinned = meta_dir / "hy-pinned.json"
    data = json.loads(pinned.read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, item in enumerate(data["pages"], 1):
        revisions = item["revisions"]
        proofreaders(revisions)
        truth = proofread_body(revisions[-1]["content"])
        revid = revisions[-1]["revid"]
        pid = item["pid"]
        idx = item["index"]
        page = item["page"]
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
            "source_page": number, "source_reference": f"Էջ:{idx}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": WORK,
            "language": "Armenian", "script": "Armn", "era": "1873 (19c Armenian newspaper)",
            "document_date": item["date"], "document_type": "newspaper",
            "publication_city": "Tbilisi", "publication_country": "Georgia",
            "kind": "19th-century Armenian 4-column newspaper, Tiflis (1873)",
            "item_url": "https://hy.wikisource.org/wiki/" + urllib.parse.quote(f"Ինդեքս:{idx}"),
            "image_url": item["file_url"],
            "reference_url": f"https://hy.wikisource.org/wiki/Special:PermanentLink/{revid}",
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
