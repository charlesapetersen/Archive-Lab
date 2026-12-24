#!/usr/bin/env python3
"""Stage proofread pages of 19c-early 20c Dutch multi-column newspapers.

Truth is Dutch Wikisource (nl.wikisource.org) ProofreadPage wikitext (quality level 3,
Tier 2), extracted deterministically from pinned revisions of full-issue broadsheets
(*Algemeen Handelsblad*, *Nieuwe Rotterdamsche Courant*, *Arnhemsche Courant*,
1854-1917). Partial article-excerpt PDFs (e.g. *Kunst*, *Wetenschap*, *Letteren en
Kunst*) are excluded because they omit adjacent columns and notices.

`meta_dir` holds `nl-pinned.json` (pinned revision histories and source URLs) and
`rendered/` containing `<pid>.jpg` renders from the Wikimedia Commons originals.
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

STRATUM = "N208"
SOURCE = "nl-wikisource-newspapers-1854-1917"
WORK = "Dutch multi-column newspapers (Algemeen Handelsblad, Nieuwe Rotterdamsche Courant, Arnhemsche Courant, 1854-1917)"
LICENCE = (
    "Page scans: public domain (Dutch national and regional newspapers, 1854-1917; "
    "scans hosted by Wikimedia Commons). Transcriptions: Dutch Wikisource "
    "(nl.wikisource.org), CC BY-SA 4.0."
)
CONVENTION = (
    "Single full broadsheet page of a Dutch multi-column newspaper (1854-1917, De Vries "
    "en Te Winkel / pre-1947 orthography). Main text in column reading order as proofread "
    "on nl.wikisource; running headers and decorative rules excluded; {{SIC|printed|corr}} "
    "keeps the printed reading; faint punctuation/characters marked with {{grijs|[...]}} "
    "keep the literal character. Decorative divider/manicule image tags dropped. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain 1854-1917 Dutch newspaper issues "
    "from pinned Dutch Wikisource revisions paired with Wikimedia Commons PDF/DjVu scans. "
    "Images stay outside the published repo (publish_image: false)."
)

SHOWN = {
    "c", "center", "rechts", "links", "float right", "larger", "x-larger",
    "xx-larger", "xxx-larger", "xxxx-larger", "smaller", "underline", "sc",
    "sp", "sup", "sub", "fine", "alinea", "verkeerd-om inspringen", "rh",
}
HIDDEN = {"gap", "lijn", "clearboth", "asterisme"}
ALLOWED_FILES = {
    "Joseph Watson manicule, black, pointing right.svg",
    "Nieuwe Rotterdamsche Courant 1867 no 068 text divider.jpg",
    "Nieuwe Rotterdamsche Courant 1867 no 068 text divider (2).jpg",
}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip().lower()
    args = [p for p in parts[1:] if not re.match(r"^\s*[a-z0-9_-]+\s*=", p)]
    if name in HIDDEN:
        return ""
    if name == "sic" and args:
        return args[0]
    if name == "grijs" and args:
        raw = args[0].strip().strip("[]").replace("''", "").strip()
        if raw in (".", "f", "t", "z"):
            return raw
        raise ValueError(f"unreviewed grijs value: {match.group(0)!r}")
    if name == "rh":
        return " ".join(a.strip() for a in args if a.strip())
    if name in SHOWN:
        return args[0] if args else ""
    raise ValueError(f"unreviewed template {name!r} in {match.group(0)!r}")


def _flatten_masthead_table(text: str) -> str:
    """Flatten simple front-page masthead/subscription layout boxes ({| ... |})."""
    def repl(match: re.Match[str]) -> str:
        inner = match.group(0)[2:-2]
        out = []
        for raw in inner.splitlines():
            line = raw.strip()
            if not line or line.startswith("width=") or line.startswith("|-"):
                continue
            if line.startswith("|"):
                line = line[1:]
                # Strip cell attribute prefix like `width="20%" align="center" | `
                if "|" in line:
                    head, tail = line.split("|", 1)
                    if re.search(r'\b(?:width|align|colspan|rowspan|style)\s*=', head):
                        line = tail
                line = line.strip()
            if line:
                out.append(line)
        return "\n".join(out) + "\n"

    return re.sub(r"\{\|.*?\|\}", repl, text, flags=re.S)


def proofread_body(wikitext: str, allow_masthead_table: bool = False) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) not in ("3", "4"):
        raise ValueError("not proofread (level 3 or 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<section\s+(?:begin|end)=[^/>]*/?>", "", text, flags=re.I)
    text = re.sub(r"</?nowiki\s*/?>", "", text, flags=re.I)
    if re.search(r"<(ref|ol|ul|li|table|gallery|math|score|includeonly)\b", text, re.I):
        raise ValueError("footnote, list, table or media tag on page")

    def drop_allowed_file(m: re.Match[str]) -> str:
        fname = m.group(1).strip()
        if fname in ALLOWED_FILES:
            return ""
        raise ValueError(f"unexpected file embed: {fname!r}")

    text = re.sub(r"\[\[Bestand:([^|\]]+)(?:\|[^\]]*)?\]\]", drop_allowed_file, text, flags=re.I)
    if "[[" in text:
        raise ValueError("wiki link on page")

    if "{|" in text:
        if not allow_masthead_table:
            raise ValueError("unexpected wiki table on page")
        text = _flatten_masthead_table(text)

    text = text.replace("'''", "").replace("''", "")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = re.sub(r"<br\s*/?>|</?(?:div|poem|p|center)\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:small|big|b|i|u|span|sup|sub)\b[^>]*>|<hr[^>]*>", "", text, flags=re.I)
    text = unescape(text).replace("\xa0", " ")
    # Mask verified literal printed citation brackets before strict wiki-markup guard.
    literal_check = text.replace("[Eph. VI. 23.]", "Eph. VI. 23.")
    if re.search(r"[<>{}\[\]|=]", literal_check):
        leftovers = re.findall(r".{0,15}[<>{}\[\]|=].{0,15}", literal_check)[:3]
        raise ValueError(f"leftover markup: {leftovers}")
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
    pinned = meta_dir / "nl-pinned.json"
    data = json.loads(pinned.read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    city_map = {
        "Algemeen Handelsblad": "Amsterdam",
        "De Tijd": "Amsterdam",
        "Nieuwe Rotterdamsche Courant": "Rotterdam",
        "Arnhemsche Courant": "Arnhem",
    }
    rows = []
    for number, item in enumerate(data["pages"], 1):
        revisions = item["revisions"]
        proofreaders(revisions)
        truth = proofread_body(
            revisions[-1]["content"],
            allow_masthead_table=bool(item.get("allow_masthead_table", False)),
        )
        revid = revisions[-1]["revid"]
        pid = item["pid"]
        idx = item["index"]
        page = item["page"]
        cached = meta_dir / "rendered" / f"{pid}.jpg"
        with Image.open(cached) as im:
            if im.format != "JPEG" or im.width < 1000:
                raise ValueError(f"bad image {cached}: {im.format} {im.size}")
            width, height = im.size
            im.load()
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        shutil.copy2(cached, image)
        text.write_bytes((truth + "\n").encode("utf-8"))
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": number,
            "source_reference": f"Pagina:{idx}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned),
            "collection": WORK,
            "language": "Dutch",
            "script": "Latn",
            "era": "1854-1917 (19c-early 20c Dutch newspaper)",
            "document_date": item["date"],
            "document_type": "newspaper",
            "publication_city": "Amsterdam; Rotterdam; Arnhem",
            "publication_country": "Netherlands",
            "kind": f"19th-early 20th century Dutch multi-column newspaper ({item['newspaper']})",
            "item_url": "https://nl.wikisource.org/wiki/" + urllib.parse.quote(f"Index:{idx}"),
            "image_url": item["commons_url"],
            "reference_url": f"https://nl.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows):,} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("meta_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir)


if __name__ == "__main__":
    main()
