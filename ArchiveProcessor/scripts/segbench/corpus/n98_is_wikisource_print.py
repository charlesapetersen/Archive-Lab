#!/usr/bin/env python3
"""Freeze 40 proofread historical Icelandic printed drama pages (1915).

Pulls human-proofread ProofreadPage transcriptions (`Flokkur:Prófarkalesin`,
quality level 3 — single-reader proofread by editor `Skroggur` against the
scan) from Icelandic Wikisource (`is.wikisource.org`) together with matching
public-domain page scans rendered from the Wikimedia Commons DjVu.

Selection rule (fixed, non-text): the first 40 eligible body pages (DjVu
pp. 12–51) from Jóhann Sigurjónsson's *Galdra-Loftur: leikrit í þremur
þáttum* (Reykjavík: Þorsteinn Gíslason, 1915) in `Prófarkalesin`, excluding
cover/frontmatter/cast list (pp. 1–11), end matter (pp. 140–142), pages with
disallowed markup (`<ref>`, `<table>`, `<poem>`, `<div>`, wikitables, media
links), and pages with `< 400` cleaned body chars.

Yields 40 crisp grayscale letterpress JPEG pages (960 px wide) in authentic
1915 Icelandic Latin orthography (`jeg`, `mjer`, `þjer`, `sje`, `þ`, `ð`,
`æ`, `ö`, accented vowels).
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

STRATUM = "N98"
SOURCE = "is-wikisource-galdra-loftur-1915"
REVISION_URL = "https://is.wikisource.org/wiki/Special:PermanentLink/{revid}"

LICENCE = (
    "Page scans: Public domain (1915 Reykjavík edition on Wikimedia Commons; "
    "author Jóhann Sigurjónsson died 1919). Transcriptions: Icelandic Wikisource "
    "(is.wikisource.org, ProofreadPage quality level 3 / Prófarkalesin), "
    "CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of a historical printed Icelandic play (Reykjavík, 1915, "
    "Latin script, early-20th-century orthography including `jeg`/`mjer`/`þjer` "
    "and `þ`, `ð`, `æ`, `ö`). Read the main body text top-to-bottom verbatim as "
    "published on Icelandic Wikisource (ProofreadPage quality level 3 / "
    "Prófarkalesin), including letter-spaced speaker headings and indented stage "
    "directions. Exclude running page numbers (`<noinclude>`). Strip MediaWiki "
    "definition-list leading colons (`:`), expand `{{center|…}}`, `{{sp|…}}`, "
    "and `{{smaller|…}}` to inner text, drop `{{nop}}`, and NFC-normalize. "
    "Preserve original 1915 orthography and punctuation verbatim."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69) "
    "and not included in `kgeorgii/wikisource-slavic-ocr` (Icelandic is absent). "
    "Public-domain 1915 Icelandic printed book drawn from Icelandic Wikisource "
    "`Prófarkalesin` (quality level 3) with pinned `Special:PermanentLink` "
    "revisions. Bench images stay outside the published repo "
    "(`publish_image: false`)."
)

QUALITY = re.compile(r'<pagequality\s+level="(\d+)"[^>]*/>')
NOINCLUDE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
INCLUDEONLY = re.compile(r"<includeonly>.*?</includeonly>", re.S)
NOWIKI = re.compile(r"<nowiki\s*/>")
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")


def _expand_template(match: re.Match[str]) -> str:
    parts = [p.strip() for p in match.group(1).split("|")]
    name = parts[0].lower()
    if name in ("center", "sp", "smaller") and len(parts) == 2:
        return parts[1]
    if name == "nop":
        return ""
    raise ValueError(f"Unreviewed Wikisource template: {name!r} in {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    qm = QUALITY.search(wikitext)
    if not qm or int(qm.group(1)) not in (3, 4):
        raise ValueError("Wikisource page is not proofread/validated (quality not in {3, 4})")
    text = NOINCLUDE.sub("", wikitext)
    text = INCLUDEONLY.sub("", text)
    text = NOWIKI.sub("", text)
    if re.search(r"<(ref|table|poem|gallery|math|div|span|small|big|nowiki|section)", text, re.I):
        raise ValueError("Disallowed XML/HTML tag in body")
    if re.search(r"\[\[(File|Mynd|Image|Category|Flokkur|:)", text, re.I):
        raise ValueError("Disallowed media/category/interwiki link in body")
    if "{|" in text:
        raise ValueError("Disallowed wikitable in body")
    text = text.replace("'''", "").replace("''", "")
    while TEMPLATE.search(text):
        text = TEMPLATE.sub(_expand_template, text)
    text = unescape(text)
    if re.search(r"[<>{}\[\]|]", text):
        raise ValueError("Leftover markup characters after cleaning")
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith(":"):
            line = line[1:].lstrip()
        lines.append(line)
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
                "language": "Icelandic",
                "script": "Latn",
                "era": "1915 (historical printed Icelandic play)",
                "document_date": str(item["document_date"]),
                "document_type": item["document_type"],
                "publication_city": item["publication_city"],
                "publication_country": item["publication_country"],
                "kind": f"Historical printed Icelandic play ({item['document_date']})",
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
    ap.add_argument("--keep", action="store_true", help="Copy verified pairs into extension-v1/kept/N98")
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir, keep=args.keep)


if __name__ == "__main__":
    main()
