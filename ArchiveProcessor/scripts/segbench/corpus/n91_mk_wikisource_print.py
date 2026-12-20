#!/usr/bin/env python3
"""Freeze 34 double-validated historical Macedonian printed book pages (1903).

Pulls untouched human-validated ProofreadPage transcriptions (`Category:Потврдено`,
quality level 4 — proofread and independently validated by a second editor
against the scan) from Macedonian Wikisource (`mk.wikisource.org`) together with
matching public-domain page scans rendered from Wikimedia Commons DjVu.

Selection rule (fixed, non-text): all clean prose pages from Krste Petkov
Misirkov's *За македонските работи* (Sofia: Либералний Клубъ, 1903) in
`Category:Потврдено`, excluding the title page (p. 1), pages with footnotes
(`<ref>`), TOC/layout templates (`dotted TOC page listing`, `PageLayout`, `frac`,
`X-larger block`), duplicate PDF fragments, Church Slavonic `Слово за страшниот
суд` (1864), and 1939 poetry (`Бели мугри`).

Yields 34 high-resolution (1280 px wide) JPEG pages (DjVu pp. 2–8, 12–32, 38–43;
1280×1799 px JPEG) in authentic 1903 Misirkov Macedonian Cyrillic orthography.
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

STRATUM = "N91"
SOURCE = "mk-wikisource-print-1903"
REVISION_URL = "https://mk.wikisource.org/wiki/Special:PermanentLink/{revid}"

LICENCE = (
    "Page scans: Public domain (1903 Sofia edition on Wikimedia Commons). "
    "Transcriptions: Macedonian Wikisource (mk.wikisource.org, ProofreadPage "
    "quality level 4 / Потврдено), CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of a historical printed Macedonian book (Sofia, 1903, "
    "Cyrillic script, Misirkov orthography). Read the main body text top-to-bottom "
    "verbatim as published on Macedonian Wikisource (ProofreadPage quality level 4 / "
    "Потврдено). Exclude running headers and page numbers (`<noinclude>`). Preserve "
    "original 1903 Misirkov orthography (including Cyrillic `і`/`І`, grave-accented "
    "`ѐ`, apostrophe palatalizations `н'`, `г'`, `к'`, `л'`, and historical forms "
    "like `шчо`, `іет`), NFC-normalized. Accidental Latin editor homoglyphs inside "
    "Cyrillic words (`i`→`і`, `I`→`І`, `o`→`о`, `e`→`е`, `è`→`ѐ`) are normalized "
    "to Cyrillic while real Latin words (`Standard`, `Statu quo`, `Mouvement "
    "Macedonien`) are preserved verbatim."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69). "
    "Public-domain 1903 Macedonian printed book drawn from Macedonian Wikisource "
    "`Category:Потврдено` (quality level 4) with pinned `Special:PermanentLink` "
    "revisions. Bench images stay outside the published repo (`publish_image: false`)."
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
INCLUDEONLY = re.compile(r"<includeonly>.*?</includeonly>", re.S)
NOWIKI = re.compile(r"<nowiki\s*/>")
SECTION = re.compile(r"<section\s+[^>]*/>")
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")

HOMOGLYPH_MAP = {
    "i": "\u0456",  # Cyrillic small dotted i
    "I": "\u0406",  # Cyrillic capital dotted I
    "o": "\u043e",  # Cyrillic small o
    "e": "\u0435",  # Cyrillic small e
    "\u00e8": "\u0450",  # Cyrillic small ie with grave (ѐ)
}
_CYR = r"[\u0400-\u04FF]"


def _is_cyr(ch: str) -> bool:
    return bool(ch) and 0x0400 <= ord(ch) <= 0x04FF


def _normalize_homoglyphs(text: str) -> str:
    """Replace accidental Latin homoglyphs adjacent to Cyrillic letters.

    Preserves multi-letter Latin tokens such as `Standard`, `Statu quo`,
    and `Mouvement Macedonien`.
    """
    chars = list(text)
    n = len(chars)
    out = list(chars)
    for idx, ch in enumerate(chars):
        repl = HOMOGLYPH_MAP.get(ch)
        if repl is None:
            continue
        prev_ch = chars[idx - 1] if idx > 0 else ""
        next_ch = chars[idx + 1] if idx + 1 < n else ""
        prev_lat = prev_ch.isascii() and prev_ch.isalpha()
        next_lat = next_ch.isascii() and next_ch.isalpha()
        # Only normalize if not part of a Latin word (>=2 adjacent ASCII letters)
        if prev_lat or next_lat:
            continue
        if _is_cyr(prev_ch) or _is_cyr(next_ch):
            out[idx] = repl
    return "".join(out)


def _expand_template(match: re.Match[str]) -> str:
    parts = [p.strip() for p in match.group(1).split("|")]
    name = parts[0].lower()
    if name in ("nop", "rule"):
        return ""
    if name in ("center", "larger") and len(parts) == 2:
        return parts[1]
    if name == "lp" and len(parts) >= 2:
        return parts[-1]
    raise ValueError(f"Unreviewed Wikisource template: {name!r} in {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm.group(1)) != 4:
        raise ValueError("Wikisource page is not double-validated (quality != 4)")
    text = NOINCLUDE.sub("", wikitext)
    text = INCLUDEONLY.sub("", text)
    text = NOWIKI.sub("", text)
    text = SECTION.sub("", text)
    if re.search(r"<(ref|table|poem|gallery|math|center|div|span|small|big|nowiki)", text, re.I):
        raise ValueError("Disallowed XML/HTML tag in body")
    if re.search(r"\[\[(File|Податотека|Image|Category|Категорија|:)", text, re.I):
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
    text = _normalize_homoglyphs(text)
    text = unicodedata.normalize("NFC", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 500:
        raise ValueError(f"Cleaned text too short ({len(text)} chars < 500)")
    cyr = sum(1 for c in text if _is_cyr(c))
    if cyr < 400:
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
                "language": "Macedonian",
                "script": "Cyrl",
                "era": "1903 (historical printed Macedonian book, Misirkov orthography)",
                "document_date": str(item["document_date"]),
                "document_type": item["document_type"],
                "publication_city": item["publication_city"],
                "publication_country": item["publication_country"],
                "kind": f"Historical printed Macedonian book ({item['document_type']}, {item['document_date']})",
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
    ap.add_argument("--keep", action="store_true", help="Copy verified pairs into extension-v1/kept/N91")
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir, keep=args.keep)


if __name__ == "__main__":
    main()
