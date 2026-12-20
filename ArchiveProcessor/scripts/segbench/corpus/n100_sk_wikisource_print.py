#!/usr/bin/env python3
"""Freeze 40 proofread historical Slovak printed prose pages (1846).

Pulls human-proofread ProofreadPage transcriptions (`Kategória:Korektúra:Skontrolované`,
quality level 3 — single-reader proofread by editor `Martin Fundárek` against the
scan) from Slovak Wikisource (`sk.wikisource.org`) together with matching
public-domain page scans rendered from the Wikimedia Commons DjVu.

Selection rule (fixed, non-text): the first 40 eligible body pages (DjVu
pp. 12–73, disjoint from the 30 Slovak pages in
`kgeorgii/wikisource-slavic-ocr` `test/items.jsonl`) from Ľudovít Štúr's
*Nárečja Slovenskuo; alebo, Potreba písaňja v tomto nárečí* (Prešporok /
Bratislava: K. F. Wigand, 1846) in `Korektúra:Skontrolované`, excluding
frontmatter/dedication (pp. 1–10), pages overlapping
`kgeorgii/wikisource-slavic-ocr` `test/items.jsonl`, pages with `<ref>` or
`<br>` or other disallowed markup, and pages with `< 400` cleaned body chars.

Yields 40 crisp grayscale letterpress JPEG pages (960 px wide) in authentic
1846 Štúr Slovak Latin orthography (`ň`, `ť`, `ď`, `ľ`, `uo`, `ja`/`je`).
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

STRATUM = "N100"
SOURCE = "sk-wikisource-narecja-slovenskuo-1846"
REVISION_URL = "https://sk.wikisource.org/wiki/Special:PermanentLink/{revid}"
COMMONS_FILE = "File:Nárečja Slovenskuo.djvu"
ITEM_URL = "https://sk.wikisource.org/wiki/Index:N%C3%A1re%C4%8Dja_Slovenskuo.djvu"

LICENCE = (
    "Page scans: Public domain (1846 Prešporok/Bratislava edition on Wikimedia Commons; "
    "author Ľudovít Štúr died 1856). Transcriptions: Slovak Wikisource "
    "(sk.wikisource.org, ProofreadPage quality level 3 / Korektúra:Skontrolované), "
    "CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of a historical printed Slovak treatise (Prešporok/Bratislava, "
    "1846, Latin script, authentic Štúr orthography including `ň`/`ť`/`ď`, `uo`, "
    "`ja`/`je`, and occasional quoted German/Latin/Greek phrases). Read the main "
    "body text top-to-bottom verbatim as published on Slovak Wikisource "
    "(ProofreadPage quality level 3 / Korektúra:Skontrolované, single-reader Tier 2 "
    "`external-human-unreviewed`). Exclude running page numbers, `<noinclude>` blocks, "
    "and the navigation header `Naspäť na [[Index:Nárečja Slovenskuo.djvu]]`. "
    "Render cross-page hyphenated-word templates verbatim to the printed page: "
    "`{{hws|start|end}}` -> `start-`, `{{hwe|s=start|e=end}}` -> `end`. "
    "NFC-normalize and preserve original 1846 orthography and punctuation verbatim."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69). "
    "Disjoint from `kgeorgii/wikisource-slavic-ocr`: Slovak is absent from `sft/train` "
    "and `sft/val.jsonl`, and all 30 Slovak pages in `test/items.jsonl` are explicitly "
    "excluded by page number before selection. Public-domain 1846 Slovak printed book "
    "drawn from Slovak Wikisource `Korektúra:Skontrolované` (quality level 3, Tier 2 "
    "`external-human-unreviewed`) with pinned `Special:PermanentLink` revisions. "
    "Bench images stay outside the published repo (`publish_image: false`)."
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
INCLUDEONLY = re.compile(r"<includeonly>.*?</includeonly>", re.S)
NAV_HEADER = re.compile(r"^\s*Naspäť na \[\[Index:Nárečja Slovenskuo\.djvu\]\]\s*")
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")


def _expand_template(match: re.Match[str]) -> str:
    parts = [p.strip() for p in match.group(1).split("|")]
    name = parts[0].lower()
    if name == "hws" and len(parts) == 3:
        return parts[1] + "-"
    if name == "hwe" and len(parts) == 3:
        kv = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
        if "e" in kv:
            return kv["e"]
        return parts[2]
    raise ValueError(f"Unreviewed Wikisource template: {name!r} in {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm.group(1)) not in (3, 4):
        raise ValueError("Wikisource page is not proofread/validated (quality not in {3, 4})")
    text = NOINCLUDE.sub("", wikitext)
    text = INCLUDEONLY.sub("", text)
    text = NAV_HEADER.sub("", text)
    if re.search(r"<(ref|table|poem|gallery|math|div|span|small|big|nowiki|section|br)", text, re.I):
        raise ValueError("Disallowed XML/HTML tag in body")
    if re.search(r"\[\[(File|Súbor|Image|Category|Kategória|:)", text, re.I):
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
        page_num = int(item["page"])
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
                "collection": "Ľudovít Štúr, Nárečja Slovenskuo; alebo, Potreba písaňja v tomto nárečí (1846)",
                "language": "Slovak",
                "script": "Latn",
                "era": "1846 (historical printed Slovak treatise, Štúr orthography)",
                "document_date": "1846",
                "document_type": "printed_book",
                "publication_city": "Bratislava",
                "publication_country": "Slovakia",
                "kind": "Historical printed Slovak treatise (1846)",
                "item_url": ITEM_URL,
                "image_url": f"https://commons.wikimedia.org/wiki/File:N%C3%A1re%C4%8Dja_Slovenskuo.djvu#page={page_num}",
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
    ap.add_argument("--keep", action="store_true", help="Copy verified pairs into extension-v1/kept/N100")
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir, keep=args.keep)


if __name__ == "__main__":
    main()
