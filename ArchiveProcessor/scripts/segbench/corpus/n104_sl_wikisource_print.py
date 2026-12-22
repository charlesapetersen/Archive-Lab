#!/usr/bin/env python3
"""Freeze 23 proofread historical Slovenian printed prose pages (1865).

Pulls human-proofread ProofreadPage transcriptions (`Kategorija:Pregledano`,
quality level 3 — single-reader proofread by editor `Spela.antloga` against
the scan) from Slovenian Wikisource (`sl.wikisource.org`) together with
matching public-domain page scans rendered from the Wikimedia Commons DjVu.

Selection rule (fixed, non-text): all 23 eligible body pages (DjVu pp. 6–74,
disjoint from all 43 `Slovenske_vecernice_1865.djvu` pages in
`kgeorgii/wikisource-slavic-ocr` `sft/train/sl.jsonl`; absent from
`test/items.jsonl` and `sft/val.jsonl`) from *Slovenske večernice za poduk in
kratek čas*, vol. 11 (Celovec / Klagenfurt: Družba sv. Mohorja; printed by
J. Blaznik in Ljubljana, 1865; Public domain) in `Kategorija:Pregledano`,
excluding frontmatter (pp. 1–4), pages in `kgeorgii/wikisource-slavic-ocr`
`sft/train/sl.jsonl`, pages with `<ref>`/`<br>`/`<div>`/`<poem>`/`<big>` or
other disallowed markup, Cyrillic homoglyphs, long-s, and `< 400` cleaned body
chars. Expands `{{razprto|text}}` -> `text`, strips `'''`/`''`, `<noinclude>`,
and `<includeonly>`, and NFC-normalizes.

Yields 23 crisp grayscale letterpress JPEG pages (960 px wide) in authentic
1865 Gajica Slovenian orthography (`č`, `š`, `ž`).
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

STRATUM = "N104"
SOURCE = "sl-wikisource-slovenske-vecernice-1865"
REVISION_URL = "https://sl.wikisource.org/wiki/Special:PermanentLink/{revid}"
COMMONS_FILE = "File:Slovenske vecernice 1865.djvu"
ITEM_URL = "https://sl.wikisource.org/wiki/Kazalo:Slovenske_vecernice_1865.djvu"

LICENCE = (
    "Page scans: Public domain (1865 Celovec/Ljubljana edition on Wikimedia Commons; "
    "Družba sv. Mohorja, vol. 11). Transcriptions: Slovenian Wikisource "
    "(sl.wikisource.org, ProofreadPage quality level 3 / Kategorija:Pregledano), "
    "CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of a historical printed Slovenian miscellany "
    "(Celovec/Ljubljana, 1865, Latin script, Gajica orthography including `č`/`š`/`ž`). "
    "Read the main body text top-to-bottom verbatim as published on Slovenian Wikisource "
    "(ProofreadPage quality level 3 / Kategorija:Pregledano, single-reader Tier 2 "
    "`external-human-unreviewed`). Exclude running page numbers and `<noinclude>` blocks. "
    "Expand letter-spaced emphasis template `{{razprto|text}}` -> `text` verbatim to "
    "the printed words. Strip `'''`/`''` emphasis markup, NFC-normalize, and preserve "
    "original 1865 orthography and punctuation verbatim."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69). "
    "Disjoint from `kgeorgii/wikisource-slavic-ocr`: `Slovenske_vecernice_1865.djvu` "
    "is absent from `test/items.jsonl` and `sft/val.jsonl`, and all 43 pages of this "
    "book present in `sft/train/sl.jsonl` are explicitly excluded by page number before "
    "selection. Public-domain 1865 Slovenian printed book drawn from Slovenian Wikisource "
    "`Kategorija:Pregledano` (quality level 3, Tier 2 `external-human-unreviewed`) with "
    "pinned `Special:PermanentLink` revisions. Bench images stay outside the published "
    "repo (`publish_image: false`)."
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
INCLUDEONLY = re.compile(r"<includeonly>.*?</includeonly>", re.S)
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")


def _expand_template(match: re.Match[str]) -> str:
    parts = [p.strip() for p in match.group(1).split("|")]
    name = parts[0].lower()
    if name == "razprto" and len(parts) == 2:
        return parts[1]
    raise ValueError(f"Unreviewed Wikisource template: {name!r} in {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm.group(1)) not in (3, 4):
        raise ValueError("Wikisource page is not proofread/validated (quality not in {3, 4})")
    text = NOINCLUDE.sub("", wikitext)
    text = INCLUDEONLY.sub("", text)
    if re.search(r"<(ref|table|poem|gallery|math|div|span|small|big|nowiki|section|br)", text, re.I):
        raise ValueError("Disallowed XML/HTML tag in body")
    if re.search(r"\[\[(File|Slika|Image|Category|Kategorija|:)", text, re.I):
        raise ValueError("Disallowed media/category/interwiki link in body")
    if "{|" in text:
        raise ValueError("Disallowed wikitable in body")
    if re.search(r"[\u0400-\u04FF]", text):
        raise ValueError("Disallowed Cyrillic homoglyph in body")
    if "ſ" in text:
        raise ValueError("Unexpected long-s in body")
    text = text.replace("'''", "").replace("''", "")
    while TEMPLATE.search(text):
        text = TEMPLATE.sub(_expand_template, text)
    text = unescape(text)
    if re.search(r"[<>{}\[\]|]", text):
        raise ValueError("Leftover markup characters after cleaning")
    lines = [raw.strip() for raw in text.splitlines()]
    text = "\n".join(lines)
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 400:
        raise ValueError(f"Cleaned text too short ({len(text)} chars < 400)")
    return text


def stage(meta_dir: Path, out_dir: Path, *, keep: bool = False) -> list[dict]:
    selected_path = meta_dir / "selected-clean.json"
    revs_path = meta_dir / "pinned-revs-all.json"
    excluded_path = meta_dir / "excluded-slavic-ocr.json"
    img_dir = meta_dir / "img"
    selected = json.loads(selected_path.read_text(encoding="utf-8"))
    revs = json.loads(revs_path.read_text(encoding="utf-8"))
    excluded = set()
    if excluded_path.exists():
        excluded = set(json.loads(excluded_path.read_text(encoding="utf-8"))["excluded_pages"])
    meta_sha256 = corpus.sha256(selected_path)

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = corpus.CACHE / "extension-v1" / "kept" / STRATUM
    if keep:
        kept_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for idx, item in enumerate(selected, 1):
        page_num = int(item["page"])
        if page_num in excluded:
            raise ValueError(f"p{page_num:03d}: overlaps wikisource-slavic-ocr sft/train/sl.jsonl")
        pid = f"p{page_num:03d}"
        title = item["title"]
        rev = revs[str(page_num)]
        if rev["revid"] != item["revid"]:
            raise ValueError(f"{pid}: revid mismatch {rev['revid']} != {item['revid']}")
        truth = proofread_body(rev["content"])

        src_img = img_dir / item["image_file"]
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
                "collection": "Slovenske večernice za poduk in kratek čas, vol. 11 (Celovec/Ljubljana, 1865)",
                "language": "Slovenian",
                "script": "Latn",
                "era": "1865 (historical printed Slovenian miscellany, Gajica orthography)",
                "document_date": "1865",
                "document_type": "printed_book",
                "publication_city": "Klagenfurt",
                "publication_country": "Austria",
                "kind": "Historical printed Slovenian prose book (1865)",
                "item_url": ITEM_URL,
                "image_url": f"https://commons.wikimedia.org/wiki/File:Slovenske_vecernice_1865.djvu#page={page_num}",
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
    ap.add_argument("--keep", action="store_true", help="Copy verified pairs into extension-v1/kept/N104")
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir, keep=args.keep)


if __name__ == "__main__":
    main()
