#!/usr/bin/env python3
"""Stage proofread pages of 1947 Greek official gazette (ΦΕΚ A 35, 28.02.1947).

Truth is Greek Wikisource (el.wikisource.org) ProofreadPage wikitext (quality levels
3 and 4, Tier 2), extracted deterministically from pinned revisions of
*Εφημερίς της Κυβερνήσεως (Τεύχος Πρώτον)* No. 35, 28 February 1947 (polytonic
Katharevousa Greek, dense 2-column official gazette print).

`meta_dir` holds `el-fek1947-pinned.json` (pinned revision histories and source URLs)
and `rendered/` containing `<pid>.jpg` 1280 px renders from the Wikimedia Commons PDF.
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

STRATUM = "N214"
SOURCE = "el-wikisource-fek-a35-1947"
WORK = "Efimeris tis Kyverniseos (Εφημερίς της Κυβερνήσεως, Τεύχος Πρώτον), ΦΕΚ Α 35, 28 February 1947"
LICENCE = (
    "Page scans: public domain (Greek official government gazette, 1947; scan hosted by "
    "Wikimedia Commons). Transcriptions: Greek Wikisource (el.wikisource.org), CC BY-SA 4.0."
)
CONVENTION = (
    "Single full interior page of ΦΕΚ Α 35 (28 February 1947, dense 2-column polytonic "
    "Katharevousa Greek official government gazette). Main text in column reading order as "
    "proofread on el.wikisource; running header (ΕΦΗΜΕΡΙΣ ΤΗΣ ΚΥΒΕΡΝΗΣΕΩΣ) and page number "
    "excluded; {{c|...}} and {{κσγ|...}} unwrap their text; {{sic|printed|corrected}} keeps "
    "the printed reading; {{nop}} dropped. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain 1947 Greek official gazette issue from "
    "pinned Greek Wikisource revisions paired with Wikimedia Commons PDF renders. Images stay "
    "outside the published repo (publish_image: false)."
)

HIDDEN_TEMPLATES = {"nop"}
SHOWN_FIRST = {"c", "κσγ"}


def _split_top_level(inner: str) -> list[str]:
    """Split a template body on top-level `|` characters."""
    parts, buf, depth = [], [], 0
    i = 0
    n = len(inner)
    while i < n:
        if inner[i : i + 2] == "{{":
            depth += 1
            buf.append("{{")
            i += 2
        elif inner[i : i + 2] == "}}" and depth > 0:
            depth -= 1
            buf.append("}}")
            i += 2
        elif inner[i] == "|" and depth == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
        else:
            buf.append(inner[i])
            i += 1
    parts.append("".join(buf))
    return parts


def _expand_templates(text: str) -> str:
    """Iteratively expand templates from the outside in."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i : i + 2] == "{{":
            depth = 1
            j = i + 2
            while j < n and depth > 0:
                if text[j : j + 2] == "{{":
                    depth += 1
                    j += 2
                elif text[j : j + 2] == "}}":
                    depth -= 1
                    j += 2
                else:
                    j += 1
            if depth != 0:
                raise ValueError(f"unbalanced template at {text[i:i+60]!r}")
            inner = text[i + 2 : j - 2]
            parts = _split_top_level(inner)
            name = parts[0].strip().lower()
            args = [p for p in parts[1:] if not re.match(r"^\s*[a-z0-9_-]+\s*=", p)]
            if name in HIDDEN_TEMPLATES:
                pass
            elif name == "sic":
                # Keep printed reading (first arg), never the editorial correction.
                out.append(_expand_templates(args[0]) if args else "")
            elif name in SHOWN_FIRST:
                out.append(_expand_templates(args[0]) if args else "")
            else:
                raise ValueError(f"unreviewed template {name!r} in {{{{{inner[:60]}}}}}")
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) not in ("3", "4"):
        raise ValueError("not proofread (level 3 or 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<section\s+(?:begin|end)=[^/>]*/?>", "", text, flags=re.I)
    text = re.sub(r"</?nowiki\s*/?>", "", text, flags=re.I)

    if re.search(r"<(ol|ul|li|table|gallery|math|score|includeonly|ref)\b", text, re.I):
        raise ValueError("unexpected HTML/list/table/media tag on page")
    if "[[" in text:
        raise ValueError("wiki link on page")

    # Repair two Wikisource single-line {{c|... template brace typos without altering text.
    text = re.sub(r"\{\{c\|([^\n{}]+)\}(?!\})", r"{{c|\1}}", text)
    text = re.sub(r"\{\{c\|([^\n{}]+)(?=\n)", r"{{c|\1}}", text)

    text = _expand_templates(text)
    text = text.replace("'''", "").replace("''", "")
    text = re.sub(r"^(=+)\s*(.*?)\s*\1\s*$", r"\2", text, flags=re.M)
    text = re.sub(r"<br\s*/?>|</?(?:div|poem|p|center)\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:small|big|b|i|u|span|sup|sub)\b[^>]*>|<hr[^>]*>", "", text, flags=re.I)
    text = unescape(text)
    for sp in ("\xa0", "\u202f", "\u2009", "\u2007"):
        text = text.replace(sp, " ")
    if re.search(r"[<>{}\[\]|=]", text):
        leftovers = re.findall(r".{0,15}[<>{}\[\]|=].{0,15}", text)[:3]
        raise ValueError(f"leftover markup: {leftovers}")

    text = unicodedata.normalize("NFC", text)
    lines = [re.sub(r" {2,}", " ", line.strip()) for line in text.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 500:
        raise ValueError("under 500 characters")
    return text


def proofreaders(revisions: list[dict]) -> list[str]:
    """Humans who raised the page to level 3 or 4; revisions are oldest first."""
    users, previous = [], None
    for rev in revisions:
        found = re.search(r'<pagequality\s+level="(\d+)"(?:\s+user="([^"]*)")?', rev["content"])
        level = found.group(1) if found else None
        if level in ("3", "4") and level != previous:
            users.append(rev["user"])
        previous = level
    if previous not in ("3", "4") or not users or any(u.lower().endswith("bot") for u in users):
        raise ValueError(f"no human proofreading history: {users}")
    return users


def stage(meta_dir: Path, out_dir: Path) -> None:
    pinned = meta_dir / "el-fek1947-pinned.json"
    data = json.loads(pinned.read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, item in enumerate(data["pages"], start=1):
        pid = item["pid"]
        revisions = item["revisions"]
        proofreaders(revisions)
        truth = proofread_body(revisions[-1]["content"])
        revid = revisions[-1]["revid"]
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
            "source_reference": f"Σελίδα:{idx}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned),
            "collection": WORK,
            "language": "Greek",
            "iso_639_3": "ell",
            "script": "Grek",
            "era": "1947 (mid-20c polytonic Katharevousa Greek official gazette)",
            "document_date": item["year"],
            "document_type": "gazette",
            "publication_city": "Athens",
            "publication_country": "Greece",
            "kind": "Mid-20c Greek 2-column official government gazette (polytonic Katharevousa)",
            "item_url": "https://el.wikisource.org/wiki/" + urllib.parse.quote(f"Μεταγραφή:{idx}"),
            "image_url": item["commons_url"],
            "reference_url": f"https://el.wikisource.org/wiki/Special:PermanentLink/{revid}",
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
