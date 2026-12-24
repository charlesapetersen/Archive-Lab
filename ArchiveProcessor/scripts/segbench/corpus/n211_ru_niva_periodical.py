#!/usr/bin/env python3
"""Stage proofread pages of late 19c-early 20c Russian multi-column periodical (*Niva*).

Truth is Russian Wikisource (ru.wikisource.org) ProofreadPage wikitext (quality levels
3 and 4, Tier 2), extracted deterministically from pinned revisions of *Нива* (*Niva*,
St. Petersburg, 1896-1902, pre-1918 orthography with ѣ, і, ъ, ѳ). Page `niva1896_p045`
is excluded because its bottom-right section is commented out (incomplete transcription).

`meta_dir` holds `ru-niva-pinned.json` (pinned revision histories and source URLs) and
`rendered/` containing `<pid>.jpg` 1300 px renders from the Wikimedia Commons PDF scans.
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

STRATUM = "N211"
SOURCE = "ru-wikisource-niva-1896-1902"
WORK = "Niva (Нива), St. Petersburg illustrated weekly periodical (1896-1902, pre-1918 orthography)"
LICENCE = (
    "Page scans: public domain (Russian weekly periodical, 1896-1902; scans hosted by "
    "Wikimedia Commons from Runivers Library PDFs). Transcriptions: Russian Wikisource "
    "(ru.wikisource.org), CC BY-SA 4.0."
)
CONVENTION = (
    "Single full page of *Niva* (dense 2-column pre-1918 Russian letterpress periodical, "
    "1896-1902, with pre-reform orthography ѣ, і, ъ, ѳ). Main text in column reading order "
    "as proofread on ru.wikisource; running headers, decorative rules, and embedded "
    "illustrations excluded; footnotes extracted at end of page in document order; "
    "{{ВАР|printed|modern}} keeps the printed pre-reform reading; {{перенос|a|b}} and "
    "{{перенос2|a|b}} join split words cleanly; {{опечатка2|printed|corr}} keeps the "
    "printed reading; unambiguous Latin homoglyphs inside Cyrillic words normalized to "
    "Cyrillic (I→І, i→і, e→е, k→к). NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain 1896-1902 Russian periodical issues "
    "from pinned Russian Wikisource revisions paired with Wikimedia Commons PDF scans "
    "(Runivers Library digitization). Images stay outside the published repo "
    "(publish_image: false)."
)

# Pages excluded before staging:
# - niva1896_p045: bottom-right column (3,673 chars) is inside an HTML comment (incomplete).
EXCLUDED_PIDS = {"niva1896_p045"}

# Unambiguous Latin-to-Cyrillic homoglyphs when adjacent to Cyrillic letters.
CYR_RE = r"А-Яа-яЁёѣіѳѢІѲ"
LAT_TO_CYR = str.maketrans({"I": "І", "i": "і", "e": "е", "k": "к", "a": "а", "o": "о", "c": "с", "p": "р", "x": "х"})

HIDDEN_TEMPLATES = {"nop", "---", "^", "акут", "clear"}
SHOWN_FIRST = {"c", "center", "razr2", "ц"}
SHOWN_SECOND = {"h2", "h3", "heading", "fs"}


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
    """Iteratively expand templates from the outside in (handling nested {{ВАР|...}})."""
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
            if name in HIDDEN_TEMPLATES or name == "ifloat":
                pass
            elif name == "вар":
                out.append(_expand_templates(parts[1]) if len(parts) > 1 else "")
            elif name in ("перенос", "перенос2"):
                # Keep full joined word on the page that starts it, avoid duplication on continuation.
                if name == "перенос" and len(args) >= 2:
                    out.append(args[0] + args[1])
                elif name == "перенос2":
                    # On continuation page, the split word was already started on the previous page;
                    # drop only the carried-over prefix? Actually keep printed portion args[1] for page-level OCR.
                    out.append(args[1] if len(args) >= 2 else (args[0] if args else ""))
            elif name == "опечатка2":
                # Keep printed reading (first arg)
                out.append(args[0] if args else "")
            elif name in ("heading", "fs"):
                # {{heading|size|text}} or {{fs|size|text}}
                out.append(_expand_templates(args[1]) if len(args) >= 2 else "")
            elif name in ("h2", "h3"):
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


def _normalize_cyr_homoglyphs(text: str) -> str:
    """Normalize unambiguous Latin letters immediately adjacent to Cyrillic letters."""
    prev = None
    while prev != text:
        prev = text
        text = re.sub(
            rf"(?<=[{CYR_RE}])[Iiekaocpx]|[Iiekaocpx](?=[{CYR_RE}])",
            lambda m: m.group(0).translate(LAT_TO_CYR),
            text,
        )
    return text


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) not in ("3", "4"):
        raise ValueError("not proofread (level 3 or 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<section\s+(?:begin|end)=[^/>]*/?>", "", text, flags=re.I)
    text = re.sub(r"</?nowiki\s*/?>", "", text, flags=re.I)

    # Extract footnotes cleanly so they appear at the end of the page in printed order.
    footnotes: list[str] = []

    def _pull_ref(m: re.Match[str]) -> str:
        note = m.group(1).strip()
        if note:
            footnotes.append(note)
        return ""

    text = re.sub(r"<ref[^>]*>(.*?)</ref>", _pull_ref, text, flags=re.S | re.I)

    if re.search(r"<(ol|ul|li|table|gallery|math|score|includeonly|ref)\b", text, re.I):
        raise ValueError("unexpected HTML/list/table/media tag on page")
    if "[[" in text:
        raise ValueError("wiki link on page")

    text = _expand_templates(text)
    if footnotes:
        expanded_notes = [_expand_templates(n) for n in footnotes]
        text = text.rstrip() + "\n\n" + "\n".join(expanded_notes)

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

    text = _normalize_cyr_homoglyphs(text)
    text = unicodedata.normalize("NFC", text)
    lines = []
    for line in text.splitlines():
        cleaned = re.sub(r" {2,}", " ", line.strip())
        lines.append(cleaned)
    text = "\n".join(lines)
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
    pinned = meta_dir / "ru-niva-pinned.json"
    data = json.loads(pinned.read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    number = 0
    for item in data["pages"]:
        pid = item["pid"]
        if pid in EXCLUDED_PIDS:
            continue
        number += 1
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
            "source_reference": f"Страница:{idx}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned),
            "collection": WORK,
            "language": "Russian",
            "script": "Cyrl",
            "era": "1896-1902 (late 19c-early 20c Russian pre-reform periodical)",
            "document_date": item["year"],
            "document_type": "periodical",
            "publication_city": "Saint Petersburg",
            "publication_country": "Russian Empire",
            "kind": "Late 19c-early 20c Russian multi-column illustrated weekly periodical (pre-1918 orthography)",
            "item_url": "https://ru.wikisource.org/wiki/" + urllib.parse.quote(f"Индекс:{idx}"),
            "image_url": item["commons_url"],
            "reference_url": f"https://ru.wikisource.org/wiki/Special:PermanentLink/{revid}",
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
