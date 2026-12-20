#!/usr/bin/env python3
"""Freeze 40 proofread historical Serbian Cyrillic printed book pages (1899).

Pulls human-proofread ProofreadPage transcriptions (`Категорија:Прегледано`,
quality level 3 — single-reader proofread by editor `M Todorovic` against the
scan) from Serbian Wikisource (`sr.wikisource.org`) together with matching
public-domain page scans rendered from Wikimedia Commons PDF.

Selection rule (fixed, non-text): the first 40 eligible body prose pages
(PDF pp. 9–61) from Simo Matavulj's *Три приповијетке* (*Tri pripovijetke*,
Mostar: Пахер и Кисић, 1899; *Мала Библиотека*, Свеска 4; digitized by
Универзитетска библиотека „Светозар Марковић“, Београд) in
`Категорија:Прегледано`, excluding cover/frontmatter (pp. 5–7), end matter
(p. 79), pages with `<ref>` or `< 350` body chars, and the 15 pages already
used in the `kgeorgii/wikisource-slavic-ocr` test split
(pp. 12, 24, 25, 27, 29, 34, 38, 42, 43, 45, 49, 51, 53, 65, 77).

Yields 40 native-resolution (300 PPI, 1076×1668 px) JPEG pages in authentic
1899 ijekavian Serbian Cyrillic orthography.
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

STRATUM = "N92"
SOURCE = "sr-wikisource-print-1899"
REVISION_URL = "https://sr.wikisource.org/wiki/Special:PermanentLink/{revid}"

LICENCE = (
    "Page scans: Public domain (1899 Mostar edition on Wikimedia Commons, "
    "digitized by Belgrade University Library 'Svetozar Marković'). "
    "Transcriptions: Serbian Wikisource (sr.wikisource.org, ProofreadPage "
    "quality level 3 / Прегледано), CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of a historical printed Serbian book (Mostar, 1899, "
    "Cyrillic script, ijekavian literary orthography). Read the main body text "
    "top-to-bottom verbatim as published on Serbian Wikisource (ProofreadPage "
    "quality level 3 / Прегледано). Exclude running headers and page numbers "
    "(`<noinclude>` or standalone leading em-dash page numbers `— N —`). "
    "Preserve original 1899 ijekavian orthography and punctuation verbatim, "
    "NFC-normalized. Accidental Latin editor homoglyphs inside Cyrillic text "
    "(10 tokens: `најrope`→`најгоре`, `j`→`ј`, `X`→`Х`, `ac`→`ас`, `o`→`о`, "
    "`Ja`→`Ја`, `e`→`е`) are normalized to Cyrillic."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69). "
    "Public-domain 1899 Serbian printed book drawn from Serbian Wikisource "
    "`Категорија:Прегледано` (quality level 3) with pinned `Special:PermanentLink` "
    "revisions. Excludes all 15 pages from this volume included in the "
    "`kgeorgii/wikisource-slavic-ocr` test split (pp. 12, 24, 25, 27, 29, 34, 38, "
    "42, 43, 45, 49, 51, 53, 65, 77). Bench images stay outside the published repo "
    "(`publish_image: false`)."
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
INCLUDEONLY = re.compile(r"<includeonly>.*?</includeonly>", re.S)
NOWIKI = re.compile(r"<nowiki\s*/>")
SECTION = re.compile(r"<section\s+[^>]*/>")
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")
PAGE_NUMBER_LINE = re.compile(r"^\s*[—–-]\s*\d+\s*[—–-]\s*$")

HOMOGLYPH_MAP = {
    "a": "\u0430",  # Cyrillic small a
    "c": "\u0441",  # Cyrillic small es
    "e": "\u0435",  # Cyrillic small ie
    "j": "\u0458",  # Cyrillic small je
    "o": "\u043e",  # Cyrillic small o
    "p": "\u0440",  # Cyrillic small er
    "x": "\u0445",  # Cyrillic small ha
    "A": "\u0410",  # Cyrillic capital A
    "C": "\u0421",  # Cyrillic capital Es
    "E": "\u0415",  # Cyrillic capital Ie
    "J": "\u0408",  # Cyrillic capital Je
    "O": "\u041e",  # Cyrillic capital O
    "P": "\u0420",  # Cyrillic capital Er
    "X": "\u0425",  # Cyrillic capital Ha
}


def _is_cyr(ch: str) -> bool:
    return bool(ch) and 0x0400 <= ord(ch) <= 0x04FF


def _normalize_homoglyphs(text: str) -> str:
    """Replace accidental Latin homoglyphs inside Cyrillic text.

    This 1899 Serbian literary draw contains zero genuine Latin words.
    """
    text = text.replace("најrope", "најгоре")
    out = [HOMOGLYPH_MAP.get(ch, ch) for ch in text]
    cleaned = "".join(out)
    leftover = re.findall(r"[A-Za-z]+", cleaned)
    if leftover:
        raise ValueError(f"Unmapped Latin token(s) remain after homoglyph normalization: {leftover}")
    return cleaned


def _expand_template(match: re.Match[str]) -> str:
    parts = [p.strip() for p in match.group(1).split("|")]
    name = parts[0].lower()
    if name in ("шп", "средина") and len(parts) == 2:
        return parts[1]
    if name in ("nop", "rule"):
        return ""
    raise ValueError(f"Unreviewed Wikisource template: {name!r} in {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm.group(1)) not in (3, 4):
        raise ValueError("Wikisource page is not proofread/validated (quality not in {3, 4})")
    text = NOINCLUDE.sub("", wikitext)
    text = INCLUDEONLY.sub("", text)
    text = NOWIKI.sub("", text)
    text = SECTION.sub("", text)
    if re.search(r"<(ref|table|poem|gallery|math|center|div|span|small|big|nowiki)", text, re.I):
        raise ValueError("Disallowed XML/HTML tag in body")
    if re.search(r"\[\[(File|Датотека|Image|Category|Категорија|:)", text, re.I):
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
    lines = [line.strip() for line in text.splitlines()]
    # Drop standalone printed page number lines (e.g. "— 14 —") at the top of a page
    while lines and (not lines[0] or PAGE_NUMBER_LINE.match(lines[0])):
        lines.pop(0)
    text = "\n".join(lines)
    text = _normalize_homoglyphs(text)
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 350:
        raise ValueError(f"Cleaned text too short ({len(text)} chars < 350)")
    cyr = sum(1 for c in text if _is_cyr(c))
    if cyr < 250:
        raise ValueError(f"Text not Cyrillic-dominant (cyr={cyr})")
    return text


def stage(meta_dir: Path, out_dir: Path, *, keep: bool = False) -> list[dict]:
    selected_path = meta_dir / "selected-clean.json"
    revs_path = meta_dir / "pinned-revs-all.json"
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
                "language": "Serbian",
                "script": "Cyrl",
                "era": "1899 (historical printed Serbian book, ijekavian orthography)",
                "document_date": str(item["document_date"]),
                "document_type": item["document_type"],
                "publication_city": item["publication_city"],
                "publication_country": item["publication_country"],
                "kind": f"Historical printed Serbian book ({item['document_type']}, {item['document_date']})",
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
    ap.add_argument("meta_dir", type=Path, help="Directory with selected-clean.json, pinned-revs-all.json, img/")
    ap.add_argument("out_dir", type=Path, help="Staging output directory")
    ap.add_argument("--keep", action="store_true", help="Copy verified pairs into extension-v1/kept/N92")
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir, keep=args.keep)


if __name__ == "__main__":
    main()
