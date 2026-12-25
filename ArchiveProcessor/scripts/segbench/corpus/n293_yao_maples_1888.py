#!/usr/bin/env python3
"""Deterministic builder for N293 — Yao-English Vocabulary (Maples 1888, Zanzibar).

Slices 12 consecutive, crisp, two-column dictionary pages (printed pp. 1–12,
scan/PDF pages 17–28, letters A through CHINY) from:
  - Public-domain scan: Digi-Hub / Bayerische Staatsbibliothek `BV045290969`
    (137-page Universities' Mission Press Zanzibar 1888 imprint, exact 1-to-1
     match with Wikimedia Commons `File:Yao-English vocabulary - Maples - 1888.pdf`;
     served via IIIF `full/1200,/0/default.jpg` -> 1200x1972 RGB JPEG)
  - Human-proofread transcription: English Wikisource
    `Index:Yao-English vocabulary - Maples - 1888.pdf` (quality level 3,
    proofread by Treebitt; offset pdf page = printed page + 16)

Ground-truth convention per page:
  - Two-column dictionary reading order: left column top-to-bottom, then right
    column top-to-bottom (running headers `A | ALA`, `2 | ALA | ANG`, etc. and
    page numbers excluded).
  - Opening page (printed p. 1 / scan p. 17) includes the title
    `YAO-ENGLISH VOCABULARY.` above the two columns.
  - Inline section letter headings (`B.`, `CH.`) are included in reading order.
  - Diplomatic to the 1888 Zanzibar print: `{{SIC|orig|corr}}` and
    `{{hwe|orig|corr}}` keep `orig` (the printed form), e.g. `annot` on p. 6
    and `dance` on p. 11.
  - NFC normalized with trailing newline.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/yao-maples-1888"
WS_RAW_PATH = SCRATCH / "wikisource_raw.json"
SCANS_DIR = SCRATCH / "scans"
PACK_DIR = SCRATCH / "pack" / "N293"
PDF_OFFSET = 16

# 12 consecutive proofread (level 3) two-column Yao-English vocabulary pages
# Printed pp. 1–12 == scan/PDF pp. 17–28
SCAN_PAGES: list[int] = list(range(17, 29))

# Verified visual Check 1 typo fixes against the 1888 Zanzibar letterpress scans
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    17: [
        ("2. a son in low.", "2. a son in law."),
    ],
    27: [
        ("Chinjila ku, v. a. To parry.", "Chinjila ku-, v. a. To parry."),
    ],
}


def clean_wikitext(wt: str, scan_p: int) -> str:
    # Remove ProofreadPage header/footer metadata
    s = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    # Remove running header Limits section table on opening page p017
    s = re.sub(r'<section begin="Limits"\s*/>.*?<section end="Limits"\s*/>', "", s, flags=re.S)
    # Remove remaining section markers
    s = re.sub(r"</?section[^>]*>", "", s)
    # Remove layout/spacing templates
    s = re.sub(r"\{\{(?:dhr|nop|hi/s|hi/e)(?:\|[^{}]*)?\}\}", "\n", s)
    # Keep printed original text for {{SIC|orig|corr}}, {{hws|orig|full}}, and {{hwe|orig|full}}
    s = re.sub(r"\{\{(?:SIC|hws|hwe)\|([^{}|]*)\|[^{}]*\}\}", r"\1", s)
    # Keep link display text for {{al2|work|page|anchor|display}}
    s = re.sub(r"\{\{al2\|[^{}|]*\|[^{}|]*\|[^{}|]*\|([^{}|]*)\}\}", r"\1", s)
    # Unwrap formatting templates (handle optional named params like nomargin=yes)
    s = re.sub(r"\{\{c\|([^{}|]*)(?:\|[^{}]*)?\}\}", r"\1", s)
    # Unwrap {{italic block|...}} which spans many lines and may contain inner {{...}}
    # Remove opening tag and its matching closing }}
    while "{{italic block|" in s:
        idx = s.index("{{italic block|")
        depth = 0
        pos = idx
        end_pos = -1
        while pos < len(s) - 1:
            two = s[pos : pos + 2]
            if two == "{{":
                depth += 1
                pos += 2
            elif two == "}}":
                depth -= 1
                if depth == 0:
                    end_pos = pos
                    break
                pos += 2
            else:
                pos += 1
        if end_pos == -1:
            # Unclosed italic block after stripping <noinclude>
            s = s[:idx] + s[idx + len("{{italic block|") :]
        else:
            inner = s[idx + len("{{italic block|") : end_pos]
            s = s[:idx] + inner + s[end_pos + 2 :]
    # Unwrap {{fs|size|text}} and {{center inline|text}}
    for _ in range(4):
        prev = s
        s = re.sub(r"\{\{fs\|[^{}|]*\|([^{}]*)\}\}", r"\1", s)
        s = re.sub(r"\{\{center inline\|([^{}]*)\}\}", r"\1", s)
        if s == prev:
            break
    # Strip trailing orphaned }} left when <noinclude> wrapped closing italic block
    s = re.sub(r"^\s*\}\}\s*$", "", s, flags=re.M)
    # Strip MediaWiki italic/bold apostrophe markup
    s = s.replace("'''", "").replace("''", "")
    # Normalize lines and NFC
    lines = []
    for line in s.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)
    text = unicodedata.normalize("NFC", "\n".join(lines))

    # Apply visually verified Check 1 typo fixes
    for old, new in CHECK1_FIXES.get(scan_p, []):
        if old in text:
            text = text.replace(old, new)

    # Sanity check: no residual MediaWiki/HTML markers
    for bad in ("{{", "}}", "{|", "|}", "<noinclude", "<section", "<ref", "[[", "]]"):
        if bad in text:
            raise AssertionError(f"p{scan_p:03d}: residual markup {bad!r} in cleaned text")

    return text + "\n"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    raw = json.loads(WS_RAW_PATH.read_text(encoding="utf-8"))
    pages_by_num: dict[int, dict] = {}
    for p in raw["query"]["pages"].values():
        num = int(p["title"].rsplit("/", 1)[1])
        pages_by_num[num] = p

    total_chars = 0
    pairs = []
    for scan_p in SCAN_PAGES:
        p = pages_by_num[scan_p]
        rev = p["revisions"][0]
        wt = rev["slots"]["main"]["*"]
        m_q = re.search(r'quality\s+level="(\d)"', wt)
        quality = int(m_q.group(1)) if m_q else -1
        assert quality in (3, 4), f"p{scan_p:03d}: unexpected quality {quality}"

        txt = clean_wikitext(wt, scan_p)
        src_jpg = SCANS_DIR / f"p{scan_p:03d}.jpg"
        dst_jpg = PACK_DIR / f"p{scan_p:03d}.jpg"
        dst_jpg.write_bytes(src_jpg.read_bytes())
        im = Image.open(dst_jpg)
        w, h = im.size

        txt_path = PACK_DIR / f"p{scan_p:03d}.txt"
        txt_path.write_text(txt, encoding="utf-8")
        n_chars = len(txt.rstrip("\n"))
        total_chars += n_chars

        printed_p = scan_p - PDF_OFFSET
        pairs.append(
            {
                "id": f"p{scan_p:03d}",
                "printed_page": printed_p,
                "scan_page": scan_p,
                "width": w,
                "height": h,
                "image": f"p{scan_p:03d}.jpg",
                "image_sha256": sha256_file(dst_jpg),
                "text": f"p{scan_p:03d}.txt",
                "text_sha256": sha256_file(txt_path),
                "chars": n_chars,
                "source_scan_url": f"https://www.digi-hub.de/viewer/api/v1/records/BV045290969/files/images/{scan_p:08d}.tif/full/1200,/0/default.jpg",
                "source_commons_pdf": "https://commons.wikimedia.org/wiki/File:Yao-English_vocabulary_-_Maples_-_1888.pdf",
                "source_gt_url": f"https://en.wikisource.org/wiki/Page:Yao-English_vocabulary_-_Maples_-_1888.pdf/{scan_p}",
                "source_gt_revid": rev["revid"],
                "source_gt_user": rev.get("user", ""),
                "source_gt_quality": quality,
            }
        )
        print(f"p{scan_p:03d} (printed p.{printed_p:2d}): {n_chars:4d} chars, {w}x{h}, rev={rev['revid']}")

    pairs_path = PACK_DIR / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in pairs) + "\n",
        encoding="utf-8",
    )
    print(f"\nBuilt {len(pairs)} pages in {PACK_DIR}")
    print(f"Total chars: {total_chars} (mean {total_chars / len(pairs):.1f}/page)")


if __name__ == "__main__":
    main()
