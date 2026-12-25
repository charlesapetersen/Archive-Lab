#!/usr/bin/env python3
"""Deterministic builder for L181 — Parker (1883) A Concise Grammar of the Malagasy Language.

Slices 15 clean, zero-table, zero-footnote, human-proofread (Wikisource quality
level 3) bilingual Malagasy–English grammar, syntax, and proverb-analysis pages
from:
  - Public-domain scan: Wikimedia Commons
    `File:A Concise Grammar of the Malagasy Language.djvu` (G. W. Parker,
    *A Concise Grammar of the Malagasy Language*, London: Trübner & Co., 1883;
    80 pp.; SHA-1 ec9ac7b2cc583ced9ff4284f2d94a34c4b0a9bc5; served at
    1280x2042 / 1280x1990 RGB JPEG)
  - Human-proofread transcription: English Wikisource
    `Index:A Concise Grammar of the Malagasy Language.djvu` (Progress=V; all
    15 selected pages at quality level 3; offset DjVu page = printed page + 4)

Selected DjVu pages (printed pages in parentheses):
  - p048–p054 (pp. 44–50): Numerals, Articles, Proverbs, Emphasis, Adverbs
  - p062–p065 (pp. 58–61): Compound Prepositions, Conjunctions
  - p067–p070 (pp. 63–66): Word Arrangement (Syntax) and Proverb Analysis

Ground-truth convention per page:
  - Single-column reading order (running headers and bottom signature marks excluded).
  - Diplomatic to the 1883 London letterpress (grave-accented Malagasy vowels
    `à è ì ò ù ỳ`, hyphens, apostrophes, and original printed spellings via the
    first argument of `{{SIC|printed|intended}}` preserved verbatim).
  - Cross-page hyphenated words keep the exact printed fragment on each page via
    the first argument of `{{hws|...}}` / `{{hwe|...}}`.
  - NFC normalized with trailing newline.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/l181_malagasy_parker_1883"
RAW_TXT_DIR = SCRATCH / "raw_txt"
RAW_IMG_DIR = SCRATCH / "raw_img"
PACK_DIR = SCRATCH / "pack" / "L181"
DJVU_OFFSET = 4  # printed p. 44 == DjVu p. 48

SCAN_PAGES: list[int] = [48, 49, 50, 51, 52, 53, 54, 62, 63, 64, 65, 67, 68, 69, 70]

# Verified visual Check 1 typo fixes against the 1883 London letterpress scans
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    48: [
        ("inbàlopòlo", "imbàlopòlo"),
    ],
}


def clean_wikitext(wt: str, scan_p: int) -> str:
    # Strip ProofreadPage header/footer metadata and section markers
    s = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    s = re.sub(r"<section\b[^>]*/?>", "", s, flags=re.I)

    # Remove layout/rule/spacer templates (including nested #ifeq inside dhr)
    s = re.sub(r"\{\{dhr\|[^\n]*\}\}\s*", "\n", s)
    s = re.sub(r"\{\{(?:nop|rule)(?:\|[^{}]*)?\}\}", "\n", s)
    s = re.sub(r"\{\{gap\|[^{}]*\}\}", " ", s)

    # Diplomatic forms: keep first argument (printed text) for SIC/hws/hwe
    s = re.sub(r"\{\{(?:SIC|hws|hwe)\|([^|{}]*)(?:\|[^{}]*)?\}\}", r"\1", s)

    # Unwrap formatting templates (may be nested)
    for _ in range(6):
        prev = s
        s = re.sub(r"\{\{(?:c|sc|uc|larger|smaller)\|([^{}]*)\}\}", r"\1", s)
        if s == prev:
            break

    # Strip MediaWiki bold/italic apostrophe markup (preserve single apostrophes!)
    s = s.replace("'''", "").replace("''", "")
    # Restore literal apostrophe template {{'}} after stripping italic/bold markup
    s = s.replace("{{'}}", "'")

    # Normalize lines, strip leading colon indents, drop empties
    lines = []
    for line in s.splitlines():
        line = re.sub(r"^:+", "", line)
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)

    text = unicodedata.normalize("NFC", "\n".join(lines))

    # Apply visually verified Check 1 typo fixes
    for old, new in CHECK1_FIXES.get(scan_p, []):
        assert old in text, f"p{scan_p:03d}: Check 1 target not found: {old!r}"
        text = text.replace(old, new)

    # Sanity check: no residual MediaWiki/HTML markers
    for bad in ("{{", "}}", "{|", "|}", "<noinclude", "<section", "<ref", "<br", "[[", "]]", "<", ">"):
        if bad in text:
            raise AssertionError(f"p{scan_p:03d}: residual markup {bad!r} in cleaned text")

    return text + "\n"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_pack() -> dict:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    revs = json.loads((SCRATCH / "wikisource_revs.json").read_text(encoding="utf-8"))

    # Remove any stray files from earlier runs
    for child in list(PACK_DIR.iterdir()):
        if child.is_file():
            child.unlink()

    records = []
    total_chars = 0
    for scan_p in SCAN_PAGES:
        raw_wt = (RAW_TXT_DIR / f"p{scan_p:03d}.wiki").read_text(encoding="utf-8")
        cleaned = clean_wikitext(raw_wt, scan_p)
        img_src = RAW_IMG_DIR / f"p{scan_p:03d}.jpg"
        assert img_src.exists(), f"Missing image {img_src}"

        stem = f"L181_p{scan_p:03d}"
        img_dst = PACK_DIR / f"{stem}.jpg"
        txt_dst = PACK_DIR / f"{stem}.txt"

        img_bytes = img_src.read_bytes()
        img_dst.write_bytes(img_bytes)
        txt_dst.write_text(cleaned, encoding="utf-8")

        with Image.open(img_dst) as im:
            w, h = im.size

        rev_info = revs[str(scan_p)]
        rec = {
            "id": stem,
            "stratum": "L181",
            "scan_page": scan_p,
            "printed_page": scan_p - DJVU_OFFSET,
            "image": img_dst.name,
            "gt": txt_dst.name,
            "width": w,
            "height": h,
            "chars": len(cleaned),
            "lines": len(cleaned.splitlines()),
            "image_sha256": sha256_file(img_dst),
            "gt_sha256": sha256_file(txt_dst),
            "wikisource_revid": rev_info["revid"],
            "wikisource_user": rev_info["user"],
            "wikisource_timestamp": rev_info["timestamp"],
        }
        records.append(rec)
        total_chars += len(cleaned)

    # Canonical source-pairs.jsonl
    pairs_path = PACK_DIR / "source-pairs.jsonl"
    pairs_lines = [json.dumps(r, ensure_ascii=False, sort_keys=True) for r in records]
    pairs_path.write_text("\n".join(pairs_lines) + "\n", encoding="utf-8")

    # Pack draw digest = sha256 of sorted "<id>:<gt_sha256>:<image_sha256>"
    digest_payload = "\n".join(
        f"{r['id']}:{r['gt_sha256']}:{r['image_sha256']}" for r in records
    )
    draw_digest = hashlib.sha256(digest_payload.encode("utf-8")).hexdigest()
    meta = {
        "stratum": "L181",
        "pages": len(records),
        "total_chars": total_chars,
        "mean_chars": round(total_chars / len(records), 1),
        "draw_digest": draw_digest,
        "source_pairs_sha256": sha256_file(pairs_path),
    }
    (PACK_DIR / "pack_meta.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return meta


if __name__ == "__main__":
    m1 = build_pack()
    m2 = build_pack()
    assert m1 == m2, f"Non-deterministic build: {m1} != {m2}"
    print(json.dumps(m1, indent=2))
