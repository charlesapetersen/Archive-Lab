#!/usr/bin/env python3
"""Stage double-validated Tamil (1917) and Malay (1897) verse-book pages.

Truth is Wikisource ProofreadPage quality level 4 wikitext, extracted
deterministically from pinned revisions. Selection never looks at any OCR: the
eligible pages are ordered by sha256(f"{source}:{page}") and the first PAGES taken.

`meta_dir` holds `pinned.json`; page renders are downloaded from Wikimedia
Commons into `meta_dir/img/`.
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

PAGES = 36
WIDTH = 1280
AGENT = "ArchiveLabBench/1.0"
BOOKS = {
    "meyyaram": {
        "source": "ta-wikisource-meyyaram-1917", "language": "Tamil", "script": "Taml",
        "era": "1900–1950 (Tamil print)", "date": "1917", "city": "Madras", "country": "India",
        "kind": "Tamil printed verse book on ethics (1917)",
        "work": "V. O. Chidambaram Pillai, Meyyaram", "site": "ta.wikisource.org", "index_ns": "அட்டவணை",
        "licence": "Page scans: public domain on Wikimedia Commons. Transcription: Tamil Wikisource "
                   "(ProofreadPage quality level 4), CC BY-SA 4.0.",
        "convention": "Single page of a Tamil printed book, Tamil numerals kept. Main text including "
                      "right-margin verse numbers; running headers, page numbers and signature marks "
                      "excluded. Original spelling. NFC.",
    },
    "pantoen": {
        "source": "id-wikisource-pantoen-1897", "language": "Malay", "script": "Latn",
        "era": "1750–1900 (Sino-Malay print)", "date": "1897", "city": "Batavia", "country": "Indonesia",
        "kind": "Sino-Malay printed pantun book (1897)",
        "work": "Si Nona Boedjang, Boekoe pantoen karang-karangan (2nd ed.)", "site": "id.wikisource.org",
        "index_ns": "Indeks",
        "licence": "Page scans: public domain on Wikimedia Commons (KITLV microfilm). Transcription: "
                   "Indonesian Wikisource (ProofreadPage quality level 4), CC BY-SA 4.0.",
        "convention": "Two-page opening per image, left page then right. Printed page numbers and headings "
                      "kept as transcribed; ornaments kept as the transcriber rendered them. Original "
                      "spelling. NFC.",
    },
}

# Template name -> which argument the page shows ("join": all non-empty, None: nothing).
TEMPLATES = {
    "center": 0, "c": 0, "sp": 0, "larger": 0, "x-larger": 0, "xx-larger": 0, "float_right": 0,
    "right": 0, "block_center": 0, "letter-spacing": -1, "left margin": -1, "rh": "join",
    "dhr": None, "nop": None, "rule": None, "custom rule": None,
}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip().lower()
    args = parts[1:]
    if name not in TEMPLATES:
        raise ValueError(f"unreviewed template {name!r}")
    rule = TEMPLATES[name]
    if rule is None:
        return ""
    if rule == "join":
        return "\n" + " ".join(a.strip() for a in args if a.strip()) + "\n"
    return args[rule]


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) != "4":
        raise ValueError("not validated (level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if re.search(r"<(ref|ol|ul|li|table|gallery|math|score|section)\b", text, re.I) or "{|" in text:
        raise ValueError("footnote, list, table or media on page")
    if "[[" in text or "__" in text or "MICROFORM" in text:
        raise ValueError("wiki link or microfilm target page")
    text = text.replace("'''", "").replace("''", "")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = re.sub(r"<br\s*/?>[ \t]*\n?", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:div|poem|p)\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:small|big|b|i|span)\b[^>]*>|<hr[^>]*>", "", text, flags=re.I)
    text = re.sub(r"^\s*={2,}\s*(.*?)\s*={2,}\s*$", r"\1", text, flags=re.M)
    text = unescape(text).replace("\xa0", " ")
    if re.search(r"[<>{}\[\]|=]", text):
        raise ValueError("leftover markup")
    text = unicodedata.normalize("NFC", text)
    text = "\n".join(line.lstrip(":").strip() for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 300:
        raise ValueError("under 300 characters")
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


def _image(site: str, index: str, page: int, dest: Path) -> str:
    query = urllib.parse.urlencode({
        "action": "query", "format": "json", "formatversion": "2", "titles": f"File:{index}",
        "prop": "imageinfo", "iiprop": "url", "iiurlwidth": WIDTH, "iiurlparam": f"page{page}-{WIDTH}px",
    })
    info = json.loads(_fetch(f"https://{site}/w/api.php?{query}"))["query"]["pages"][0]["imageinfo"][0]
    if not dest.exists():
        dest.write_bytes(_fetch(info["thumburl"]))
    return info["thumburl"]


def select(key: str, book: dict) -> list[tuple[int, str]]:
    source = BOOKS[key]["source"]
    eligible = []
    for page in book["pages"]:
        title = f"{book['nsname']}:{book['index']}/{page}"
        try:
            truth = proofread_body(book["revs"][title]["content"])
        except ValueError as err:
            print(f"skip {key}/{page}: {err}")
            continue
        eligible.append((hashlib.sha256(f"{source}:{page}".encode()).hexdigest(), page, truth))
    print(f"{key}: {len(eligible)} eligible of {len(book['pages'])} validated")
    return sorted((page, truth) for _, page, truth in sorted(eligible)[:PAGES])


def stage(meta_dir: Path, out_dir: Path, key: str, stratum: str) -> None:
    pinned = meta_dir / "pinned.json"
    book = json.loads(pinned.read_text(encoding="utf-8"))[key]
    spec = BOOKS[key]
    source, site, index = spec["source"], spec["site"], book["index"]
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / "img").mkdir(exist_ok=True)
    rows = []
    for number, (page, truth) in enumerate(select(key, book), 1):
        title = f"{book['nsname']}:{index}/{page}"
        revid = book["revs"][title]["revid"]
        pid = f"{key}-{page:04d}"
        cached = meta_dir / "img" / f"{key}-{page}.jpg"
        image_url = _image(site, index, page, cached)
        with Image.open(cached) as im:
            if im.format != "JPEG" or im.width < 800:
                raise ValueError(f"{pid}: {im.format} {im.width}px")
            width, height = im.size
            im.load()
        image = pages_dir / f"{source}__{pid}.jpg"
        text = pages_dir / f"{source}__{pid}.txt"
        shutil.copy2(cached, image)
        text.write_bytes((truth + "\n").encode("utf-8"))
        rows.append({
            "stratum": stratum, "track": "breadth", "source": source, "page_id": pid,
            "source_page": number, "source_reference": f"{title}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": spec["work"],
            "language": spec["language"], "script": spec["script"], "era": spec["era"],
            "document_date": spec["date"], "document_type": "printed book",
            "publication_city": spec["city"], "publication_country": spec["country"],
            "kind": spec["kind"],
            "item_url": f"https://{site}/wiki/" + urllib.parse.quote(f"{spec['index_ns']}:{index}"),
            "image_url": image_url,
            "reference_url": f"https://{site}/wiki/Special:PermanentLink/{revid}",
            "licence": spec["licence"], "licence_permits_images": True, "publish_image": False,
            "convention": spec["convention"],
            "contamination": "Not a CHURRO-DS upstream corpus. Public-domain book from pinned Wikisource "
                             "revisions. Images stay outside the published repo (publish_image: false).",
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
    ap.add_argument("--book", choices=sorted(BOOKS), required=True)
    ap.add_argument("--stratum", required=True)
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir, args.book, args.stratum)


if __name__ == "__main__":
    main()
