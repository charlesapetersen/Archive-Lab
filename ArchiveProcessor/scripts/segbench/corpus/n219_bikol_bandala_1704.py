#!/usr/bin/env python3
"""Stage N219: fifteen 1704 CE Bikol (Latin-script) handwritten archival
testimonies regarding royal bandala requisitions in Camarines/Albay
(Polangui, Oas, Ligao, Iriga, Camalig, Bao, Guinobatan, Cagsaua, etc.).

Source: The 1762 Archive ('Repatriating a Lost Archive of the Spanish Pacific',
SOAS / Princeton University Library; physical volume LMM 071_8484 held by the
Lopez Library, Manila).

Truth is the original-language Bikol FromThePage community transcription
(schema:transcript[0] in the Omeka S API export api-items-69276.json; entry [1]
is the English translation and is excluded). HTML tags and editorial wrapper
markup are stripped by fixed deterministic rules below; nothing is authored,
checked, or corrected by an LLM or against the scans.

Ground-truth tier: Tier 2 (external-human-unreviewed) per owner 2026-12-17
hybrid rule (volunteer transcription on FromThePage lacking documented two-pass
review; under-resourced historical language with no Tier 1 edition).
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "N219"
SOURCE = "bikol-1762archive-bandala-1704"
ITEM_SET_URL = "https://data.1762archive.org/s/texts/item-set/69276"
IIIF_MANIFEST_URL = (
    "https://figgy.princeton.edu/concern/scanned_resources/"
    "9354c71b-9294-4008-b978-e2ea08d7fbd6/manifest"
)
ITEMS_JSON_SHA256 = "b8a4ec00486aa75433c07a54fe322420187d5edc5c4f39fa39fc97d9ad6f23e1"

PAGES = [
    115, 119, 123, 127, 131,
    135, 137, 138, 139, 141,
    145, 147, 150, 153, 159,
]

LICENCE = (
    "No explicit open licence statement found in api-items-69276.json "
    "(dcterms:rights and dcterms:license empty). Physical manuscripts (1704 CE) "
    "are public domain by age; digital surrogates hosted via Princeton University "
    "Library IIIF / Figgy (Lopez Library, Manila), transcriptions created via "
    "FromThePage under 'The 1762 Archive' (SOAS / Princeton University). "
    "Sealed extension holdout (publish_image: false); no redistribution."
)

CONVENTION = (
    "Single-page scan of an early-18th-century (1704 CE) colonial Bikol "
    "handwritten legal/administrative testimony (Spanish-period Latin cursive "
    "with early orthography such as gñ/ñg, yca, magña). Extracted strictly from "
    "schema:transcript[0] (Bikol original); English translation in "
    "schema:transcript[1] is excluded. Deterministic HTML-to-text rules: "
    "(1) <br/> + trailing whitespace/newline -> single newline; "
    "(2) </p> -> newline; (3) strip {Al marg[ei]n izqui?erdo: ...} editorial "
    "wrapper around marginalia spans while keeping the marginal note text; "
    "(4) strip literal [ and ] editorial uncertainty brackets inside "
    "<span class='unclear'>; (5) drop remaining HTML tags and unescape entities; "
    "(6) NFC normalize, strip trailing spaces per line, drop blank lines. "
    "Note: FromThePage volunteers silently expand some manuscript abbreviations "
    "and omit folio numbers; Tier 2 (external-human-unreviewed) status is "
    "disclosed in gt_review.json."
)

CONTAMINATION = (
    "Unique early-18th-century colonial Philippine manuscript testimonies "
    "(LMM 071_8484, Lopez Library), non-canonical and non-scriptural; web search "
    "finds only 1762archive.org. Undisclosed web scrapes cannot be excluded, "
    "though manuscript cursive pages and Bikol orthography are unlikely to be "
    "memorized. See CHURRO-DS audit n219-bikol-1762archive-bandala-1704-churro-audit.json."
)

_MARGINALIA_RE = re.compile(
    r'<span[^>]*class="marginalia"[^>]*>(.*?)</span>',
    flags=re.S | re.I,
)
_MARGIN_PREFIX_RE = re.compile(
    r"^\s*\{\s*Al\s+marg[ei]n\s+izqu?i?erdo\s*:\s*",
    flags=re.I,
)
_UNCLEAR_RE = re.compile(
    r'<span[^>]*class="unclear"[^>]*>\s*\[?(.*?)\]?\s*</span>',
    flags=re.S | re.I,
)


def extract_bikol_text(raw_html: str) -> str:
    """Convert FromThePage HTML transcript to clean plain Unicode text."""
    s = raw_html

    def _clean_marginalia(m: re.Match[str]) -> str:
        inner = _MARGIN_PREFIX_RE.sub("", m.group(1))
        inner = re.sub(r"\}\s*$", "", inner.rstrip())
        return inner

    def _clean_unclear(m: re.Match[str]) -> str:
        inner = m.group(1).strip()
        if inner.startswith("[") and inner.endswith("]"):
            inner = inner[1:-1]
        return inner

    s = _MARGINALIA_RE.sub(_clean_marginalia, s)
    s = _UNCLEAR_RE.sub(_clean_unclear, s)
    s = re.sub(r"<br\s*/?>\s*", "\n", s, flags=re.I)
    s = re.sub(r"</p\s*>\s*", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html_mod.unescape(s)
    s = unicodedata.normalize("NFC", s)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines) + "\n"


def stage(api_json: Path, images_dir: Path, manifest_json: Path, out_dir: Path) -> list[dict]:
    got_sha = corpus.sha256(api_json)
    if got_sha != ITEMS_JSON_SHA256:
        raise SystemExit(f"api-items-69276.json SHA-256 mismatch: {got_sha} != {ITEMS_JSON_SHA256}")

    items = json.loads(api_json.read_text(encoding="utf-8"))
    by_page: dict[int, dict] = {}
    for item in items:
        title = item.get("o:title", "")
        m = re.fullmatch(r"LOPEZ071-00(\d{3})\.jp2", title)
        if m:
            by_page[int(m.group(1))] = item

    iiif_urls: dict[str, str] = {}
    for entry in json.loads(manifest_json.read_text(encoding="utf-8")):
        iiif_urls[entry["filename"]] = entry["url"]

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for p in PAGES:
        if p not in by_page:
            raise SystemExit(f"Missing page {p} in {api_json}")
        rec = by_page[p]
        tr_list = rec.get("schema:transcript", [])
        if len(tr_list) < 2:
            raise SystemExit(f"Expected 2 transcript entries for page {p}, got {len(tr_list)}")
        raw_html = tr_list[0].get("@value", "")
        text = extract_bikol_text(raw_html)
        if not text.strip():
            raise SystemExit(f"Empty extracted Bikol text for page {p}")

        src_name = f"LOPEZ071-00{p:03d}.jpg"
        src_img = images_dir / src_name
        if not src_img.is_file():
            raise SystemExit(f"Missing downloaded image: {src_img}")

        pid = f"p{p:03d}"
        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        shutil.copyfile(src_img, dst_img)
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_txt.write_text(text, encoding="utf-8")

        with Image.open(dst_img) as im:
            width, height = im.size

        item_id = rec.get("o:id")
        ref_url = f"https://data.1762archive.org/s/texts/item/{item_id}" if item_id else ITEM_SET_URL

        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": p,
            "source_filename": src_name,
            "collection": (
                "The 1762 Archive: Documents pertaining to Bandalas issued in the "
                "Bikol region (1704-1713), LMM 071_8484 (Lopez Library, Manila)"
            ),
            "language": "Bikol",
            "script": "Latn",
            "era": "Early 18th century (1704 CE colonial Bikol archival manuscript)",
            "era_bucket": "1500_1750",
            "document_date": "1704 CE",
            "publication_city": "Camarines / Albay (Bikol region)",
            "publication_country": "Philippines",
            "kind": "Handwritten colonial Bikol legal/administrative bandala testimonies",
            "item_url": ITEM_SET_URL,
            "image_url": iiif_urls.get(src_name, IIIF_MANIFEST_URL),
            "reference_url": ref_url,
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(text.splitlines()),
            "truth_chars": len(text),
            "image_sha256": corpus.sha256(dst_img),
            "truth_sha256": corpus.sha256(dst_txt),
        })

    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(
        f"Staged {len(rows)} pages, {sum(r['truth_lines'] for r in rows)} lines, "
        f"{sum(r['truth_chars'] for r in rows)} chars -> {out_dir}"
    )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-json", type=Path, required=True)
    parser.add_argument("--images-dir", type=Path, required=True)
    parser.add_argument("--manifest-json", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    stage(args.api_json, args.images_dir, args.manifest_json, args.out)


if __name__ == "__main__":
    main()
