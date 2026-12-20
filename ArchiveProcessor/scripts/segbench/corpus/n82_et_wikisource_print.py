#!/usr/bin/env python3
"""Freeze 40 double-validated historical Estonian printed book pages (1879–1926).

Pulls untouched human-validated ProofreadPage transcriptions (`Kategooria:Heakskiidetud`,
quality level 4 — proofread and independently validated by a second editor
against the scan) from Estonian Wikisource (`et.wikisource.org`) together with
matching public-domain page scans rendered from Wikimedia Commons DjVu files.

Selection rule (fixed, non-text): 12 explicitly dated pre-1929 public-domain
Estonian books represented in `Kategooria:Heakskiidetud` with native scan width
>= 800 px (excluding post-1950 `Dorian Gray portree. Wilde-Tammsaare 1957.pdf`,
undated Tammsaare scans, and low-resolution scans `Libahunt Kitzberg 1912.pdf`
and `Mahtra sõda 1902 Vilde.djvu`). Within each book, `Heakskiidetud` page
numbers are shuffled deterministically by
`sha256(f"et-wikisource-print-1879-1928:{slug}:{page}")` and filtered for clean
Estonian Latin prose (no `<ref>`, tables, poems, galleries, images, `<small>`,
`<nowiki>`, interwiki links, unreviewed templates, or leftover markup;
>= 500 NFC chars; Latin letters >= 300). Round-robin selection across the
12 books yields the first 40 high-resolution (1280 px wide) JPEG pages across
7 distinct books (1879–1926).
"""
import argparse
from html import unescape
import json
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "N82"
SOURCE = "et-wikisource-print-1879-1928"
REVISION_URL = "https://et.wikisource.org/wiki/Special:PermanentLink/{revid}"

LICENCE = (
    "Page scans: Public domain (pre-1929 Estonian editions on Wikimedia Commons). "
    "Transcriptions: Estonian Wikisource (et.wikisource.org, ProofreadPage "
    "quality level 4 / Heakskiidetud), CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of a historical printed Estonian book (1879–1926, Latin script; "
    "the 1879 Hurt page is Fraktur/blackletter, 1910–1926 volumes are Antiqua). "
    "Read the main body text top-to-bottom verbatim as published on Estonian Wikisource "
    "(ProofreadPage quality level 4 / Heakskiidetud). Exclude running headers, page numbers, "
    "and signature lines (`<noinclude>`). Preserve original historical orthography "
    "(including older `w` spellings where printed), Estonian diacritics (`ä`, `ö`, `ü`, "
    "`õ`, `š`, `ž`), occasional inline scholarly citations (e.g. Cyrillic references), "
    "punctuation (`„“`, `–`, `—`), and printed cross-page hyphenation fragments, "
    "NFC-normalized."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69). "
    "Public-domain pre-1929 Estonian printed books drawn from Estonian Wikisource "
    "`Kategooria:Heakskiidetud` (quality level 4) with pinned `Special:PermanentLink` "
    "revisions. Bench images stay outside the published repo (`publish_image: false`)."
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
INCLUDEONLY = re.compile(r"<includeonly>.*?</includeonly>", re.S)
NOWIKI = re.compile(r"<nowiki\s*/>")
SECTION = re.compile(r"<section\s+[^>]*/>")
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")


def _parse_params(parts: list[str]) -> tuple[list[str], dict[str, str]]:
    pos: list[str] = []
    kw: dict[str, str] = {}
    for p in parts:
        if "=" in p:
            k, v = p.split("=", 1)
            kw[k.strip().lower()] = v.strip()
        else:
            pos.append(p.strip())
    return pos, kw


def _expand_template(match: re.Match[str]) -> str:
    parts = [p.strip() for p in match.group(1).split("|")]
    name = parts[0].lower()
    pos, kw = _parse_params(parts[1:])
    if name == "nop":
        return ""
    if name in ("sõrendus", "keskel", "paremal", "suurem", "x-suurem", "xx-suurem", "xxx-suurem", "väiksem"):
        if len(pos) == 1:
            return pos[0]
        if "1" in kw:
            return kw["1"]
    raise ValueError(f"Unreviewed Wikisource template: {name!r} in {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm.group(1)) != 4:
        raise ValueError("Wikisource page is not double-validated (quality != 4)")
    text = NOINCLUDE.sub("", wikitext)
    text = INCLUDEONLY.sub("", text)
    text = NOWIKI.sub("", text)
    text = SECTION.sub("", text)
    if re.search(r"<(ref|table|poem|gallery|math|center|div|span|small|nowiki)", text, re.I):
        raise ValueError("Disallowed XML/HTML tag in body")
    if re.search(r"\[\[(File|Pilt|Image|Category|Kategooria|:)", text, re.I):
        raise ValueError("Disallowed media/category/interwiki link in body")
    if "{|" in text:
        raise ValueError("Disallowed wikitable in body")
    text = text.replace("'''", "").replace("''", "")
    text = re.sub(r"</?br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</?p\s*/?>", "\n", text, flags=re.I)
    while TEMPLATE.search(text):
        text = TEMPLATE.sub(_expand_template, text)
    text = unescape(text)
    if re.search(r"[<>{}\[\]|]", text):
        raise ValueError("Leftover markup characters after cleaning")
    text = unicodedata.normalize("NFC", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 500:
        raise ValueError(f"Cleaned text too short ({len(text)} chars < 500)")
    lat = sum(1 for c in text if c.isalpha() and ord(c) < 0x0250)
    if lat < 300:
        raise ValueError(f"Text not Latin-dominant (lat={lat})")
    return text


def stage(meta_dir: Path, out_dir: Path, *, keep: bool = False) -> list[dict]:
    selected_path = meta_dir / "selected-40.json"
    revs_path = meta_dir / "pinned-revs-40.json"
    img_dir = meta_dir / "img"
    selected = json.loads(selected_path.read_text(encoding="utf-8"))
    revs = json.loads(revs_path.read_text(encoding="utf-8"))
    meta_sha256 = corpus.sha256(selected_path)

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = corpus.CACHE / "extension-v1" / "kept" / STRATUM
    if keep:
        kept_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for idx, item in enumerate(selected, 1):
        pid = item["page_id"]
        title = item["title"]
        rev = revs[title]
        if rev["revid"] != item["revid"]:
            raise ValueError(f"{pid}: revid mismatch {rev['revid']} != {item['revid']}")
        truth = proofread_body(rev["content"])

        src_img = img_dir / f"{pid}.jpg"
        if not src_img.exists():
            raise FileNotFoundError(f"Missing image: {src_img}")
        with Image.open(src_img) as im:
            if im.format != "JPEG":
                raise ValueError(f"{pid}: expected JPEG, got {im.format}")
            width, height = im.size
            if width < 800:
                raise ValueError(f"{pid}: width {width} < 800 px")
            im.load()

        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        shutil.copy2(src_img, dst_img)
        dst_txt.write_bytes((truth + "\n").encode("utf-8"))
        if keep:
            shutil.copy2(dst_img, kept_dir / dst_img.name)
            shutil.copy2(dst_txt, kept_dir / dst_txt.name)

        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "source_reference": f"{title}@{rev['revid']}",
                "source_metadata_sha256": meta_sha256,
                "collection": item["collection"],
                "language": "Estonian",
                "script": "Latn",
                "era": "1879–1926 (historical printed Estonian books)",
                "document_date": str(item["document_date"]),
                "document_type": item["document_type"],
                "publication_city": item["publication_city"],
                "publication_country": item["publication_country"],
                "kind": f"Historical printed Estonian book ({item['document_type']}, {item['document_date']})",
                "item_url": item["item_url"],
                "image_url": item["image_url"],
                "reference_url": REVISION_URL.format(revid=rev["revid"]),
                "licence": LICENCE,
                "licence_permits_images": True,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": width,
                "height": height,
                "truth_lines": len(truth.splitlines()),
                "truth_chars": len(truth),
                "image_sha256": corpus.sha256(dst_img),
                "truth_sha256": corpus.sha256(dst_txt),
            }
        )

    if len(rows) < 20:
        raise RuntimeError(f"Only {len(rows)} pages staged, need >= 20")

    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    digest = corpus.sha256(out_dir / "source-pairs.jsonl")
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")
    print(f"source-pairs.jsonl sha256: {digest}")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("meta_dir", type=Path, help="Directory with selected-40.json, pinned-revs-40.json, img/")
    ap.add_argument("out_dir", type=Path, help="Staging output directory")
    ap.add_argument("--keep", action="store_true", help="Copy verified pairs into extension-v1/kept/N82")
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir, keep=args.keep)


if __name__ == "__main__":
    main()
