#!/usr/bin/env python3
"""Stage double-validated Danish Fraktur book pages (1779, 1789, 1866).

Truth is Danish Wikisource ProofreadPage quality level 4 wikitext, extracted
deterministically from pinned revisions. Selection never looks at any OCR: within
each book the eligible pages are ordered by sha256(f"{SOURCE}:{slug}:{page}") and
taken round-robin until PAGES are chosen.

`meta_dir` holds `da-pinned.json` (pinned revisions per book); page renders are
downloaded from Wikimedia Commons into `meta_dir/img/`.
"""
import argparse
import hashlib
from html import unescape
import json
from pathlib import Path
import re
import shutil
import time
import unicodedata
import urllib.parse
import urllib.request

from PIL import Image

import common as corpus

STRATUM = "N185"
SOURCE = "da-wikisource-fraktur-1779-1866"
PAGES = 36
WIDTH = 1280
AGENT = "ArchiveLabBench/1.0"
BOOKS = {
    "phaedon": ("Moses Mendelssohn (tr. P. A. Heiberg), Phædon eller om Siælens Udødelighed", "1779"),
    "helvede": ("Valdemar Thisted, Breve fra Helvede", "1866"),
    "recensent": ("Niels Ditlev Riegels, Noget Spøg blandet med Alvor om Recensent-Væsen", "1789"),
}
LICENCE = (
    "Page scans: public domain editions on Wikimedia Commons. Transcriptions: Danish "
    "Wikisource (da.wikisource.org, ProofreadPage quality level 4), CC BY-SA 4.0."
)
CONVENTION = (
    "Single page of a Danish book printed in Fraktur. Main text only; running headers, page "
    "numbers and catchwords excluded. Original spelling kept, printed errors included; words "
    "split across pages keep the printed half with its hyphen. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain Danish books from pinned Danish Wikisource "
    "revisions. Images stay outside the published repo (publish_image: false)."
)

# Template name -> index of the parameter that the page shows (None: shows nothing).
TEMPLATES = {
    "sp": 1, "tt": 1, "lb": 1, "centrer": 1, "større": 1, "small": 1, "startbogstav": 1,
    "bindestreg2": 1, "rettelse": 1, "venstremargen": 2,
    "nop": None, "streg": None,
}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip().lower()
    args = [re.sub(r"^\s*\d+\s*=", "", p).strip() for p in parts[1:]]
    if name == "afstand":
        return " "
    if name == "bindestreg1":
        return args[0] + "-"
    if name not in TEMPLATES:
        raise ValueError(f"unreviewed template {name!r}")
    index = TEMPLATES[name]
    if index is None:
        return ""
    if len(args) < index:
        raise ValueError(f"template {name!r} lacks parameter {index}")
    return args[index - 1]


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) != "4":
        raise ValueError("not validated (level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    for inner in re.findall(r"<includeonly>(.*?)</includeonly>", text, re.S):
        if inner.strip():
            raise ValueError("non-blank includeonly")
    text = re.sub(r"<includeonly>.*?</includeonly>|<!--.*?-->", "", text, flags=re.S)
    if re.search(r"<(ref|ol|ul|li|table|gallery|math|score|section)\b", text, re.I) or "{|" in text:
        raise ValueError("footnote, list, table or media on page")
    if "[[" in text:
        raise ValueError("wiki link on page")
    text = text.replace("'''", "").replace("''", "")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = re.sub(r"<br\s*/?>|</?(?:div|h\d|poem|p)\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:small|big|b|i|span)\b[^>]*>|<hr[^>]*>", "", text, flags=re.I)
    text = unescape(text).replace("\xa0", " ")
    if re.search(r"[<>{}\[\]|=]", text):
        raise ValueError("leftover markup")
    text = unicodedata.normalize("NFC", text)
    text = "\n".join(line.lstrip(":").strip() for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 500:
        raise ValueError("under 500 characters")
    return text


def _fetch(url: str) -> bytes:
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=90) as resp:
                data = resp.read()
            time.sleep(1.5)
            return data
        except OSError:
            if attempt == 4:
                raise
            time.sleep(15 * (attempt + 1))
    raise AssertionError


def _image(index: str, page: int, dest: Path) -> str:
    query = urllib.parse.urlencode({
        "action": "query", "format": "json", "formatversion": "2", "titles": f"File:{index}",
        "prop": "imageinfo", "iiprop": "url", "iiurlwidth": WIDTH, "iiurlparam": f"page{page}-{WIDTH}px",
    })
    info = json.loads(_fetch(f"https://da.wikisource.org/w/api.php?{query}"))["query"]["pages"][0]["imageinfo"][0]
    if not dest.exists():
        dest.write_bytes(_fetch(info["thumburl"]))
    return info["thumburl"]


def select(books: dict) -> list[tuple[str, int, str]]:
    queues = {}
    for slug, book in books.items():
        eligible = []
        for page in book["pages"]:
            title = f"Side:{book['index']}/{page}"
            try:
                truth = proofread_body(book["revs"][title]["content"])
            except ValueError as err:
                print(f"skip {slug}/{page}: {err}")
                continue
            key = hashlib.sha256(f"{SOURCE}:{slug}:{page}".encode()).hexdigest()
            eligible.append((key, page, truth))
        queues[slug] = sorted(eligible)
        print(f"{slug}: {len(eligible)} eligible of {len(book['pages'])} validated")
    chosen: list[tuple[str, int, str]] = []
    while len(chosen) < PAGES and any(queues.values()):
        for slug in BOOKS:
            if queues[slug] and len(chosen) < PAGES:
                _, page, truth = queues[slug].pop(0)
                chosen.append((slug, page, truth))
    return sorted(chosen, key=lambda c: (c[0], c[1]))


def stage(meta_dir: Path, out_dir: Path) -> None:
    pinned = meta_dir / "da-pinned.json"
    books = json.loads(pinned.read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / "img").mkdir(exist_ok=True)
    rows = []
    for number, (slug, page, truth) in enumerate(select(books), 1):
        book = books[slug]
        index = book["index"]
        title = f"Side:{index}/{page}"
        revid = book["revs"][title]["revid"]
        pid = f"{slug}-{page:04d}"
        cached = meta_dir / "img" / f"{pid}.jpg"
        image_url = _image(index, page, cached)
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
            "source_page": number, "source_reference": f"{title}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": work,
            "language": "Danish", "script": "Latn", "era": "1779–1866 (Danish Fraktur books)",
            "document_date": year, "document_type": "printed book",
            "publication_city": "Copenhagen", "publication_country": "Denmark",
            "kind": f"Danish Fraktur printed book ({year})",
            "item_url": "https://da.wikisource.org/wiki/" + urllib.parse.quote(f"Indeks:{index}"),
            "image_url": image_url,
            "reference_url": f"https://da.wikisource.org/wiki/Special:PermanentLink/{revid}",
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
