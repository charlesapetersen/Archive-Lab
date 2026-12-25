#!/usr/bin/env python3
"""Build L202: A Descriptive Vocabulary of the Language in Common Use Amongst
the Aborigines of Western Australia (George Fletcher Moore, 1842).

Source:
  George Fletcher Moore,
  A Descriptive Vocabulary of the Language in Common Use Amongst the Aborigines
  of Western Australia (London: W. S. Orr & Co., 1842).
  - Public-domain scan DjVu (Wikimedia Commons, SHA-1 a6932bfda0e3ce3c091e456c6d689932ad84c667):
      File:A_Descriptive_Vocabulary_of_the_Language_in_Common_Use_Amongst_the_Aborigines_of_Western_Australia.djvu
  - Human-proofread transcription (English Wikisource ProofreadPage q3/q4,
    Tier 2 external-human-unreviewed, CC BY-SA 4.0):
      Index:A_Descriptive_Vocabulary_of_the_Language_in_Common_Use_Amongst_the_Aborigines_of_Western_Australia.djvu

Pages kept (10 clean zero-stamp q3/q4 linguistic & dictionary pages):
  - DjVu 11–17 (Preface pp. vii–xiii; 4 q4 validated + 3 q3 proofread):
    Noongar orthography, phonology (Ng, aspirated Marh-ra/Warh-rang, b/p d/t g/k),
    Perth vs. King George's Sound vs. northern/eastern dialect comparisons, and syntax.
  - DjVu 83 (printed p. 63, q3): Noongar–English dictionary (Kundu .. Kwela).
  - DjVu 122 (printed p. 102, q3): Noongar–English dictionary (Warran-ăng .. Waubbaniranwin).
  - DjVu 157 (printed p. 137, q3): English–Noongar dictionary (Grass .. Gum).
  (Skipped DjVu 21 due to a perforated library stamp in the upper right margin.)

Check 1 visual verification restorations (applied against the 1842 DjVu scans):
  - p. vii (djvu 11): `0, as in` -> `O, as in`, `used Both` -> `used both`,
    `a vowel\n` -> `a vowel.\n`, `words :--A` -> `words:—A`, `consonant;-- the` -> `consonant;—the`.
  - p. viii (djvu 12): `Ngin ring` -> `Ng in ring`, `two r's, Marh-ra` -> `two r's, as in Marh-ra`,
    `When this the case` -> `When this is the case`, `as well the frequent` -> `as well as the frequent`.
    Retained 1842 printed typo `atttempted`.
  - p. ix (djvu 13): `Katta--Kal` -> `Katta—Kal`, `0 is used for U` -> `O is used for U`,
    `Gott for Gurt` -> `Gort for Gurt`.
  - p. xiii (djvu 17): `tile same tongue` -> `the same tongue`,
    `which might otherwise` -> `which he might otherwise`.
  - p. 102 (djvu 122): `Worran-ăng` -> `Warran-ăng`, `Watto-djin imp. verb.` -> `Watto-djin, imp. verb.`.
  - p. 137 (djvu 157): `Gum, edible of the Wattle-tree` -> `Gum, edible, of the Wattle-tree`.
  Running heads and page numbers are omitted from truth text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from PIL import Image

STRATUM = "L202"
SOURCE = "noongar-moore-1842"
DJVU_NAME = "moore_1842.djvu"
REVS_NAME = "revs.json"
COMMONS_FILE = (
    "A_Descriptive_Vocabulary_of_the_Language_in_Common_Use_Amongst_"
    "the_Aborigines_of_Western_Australia.djvu"
)
DJVU_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/5/59/"
    "A_Descriptive_Vocabulary_of_the_Language_in_Common_Use_Amongst_"
    "the_Aborigines_of_Western_Australia.djvu"
)
EDITION_URL = f"https://en.wikisource.org/wiki/Index:{COMMONS_FILE}"
COLLECTION = (
    "George Fletcher Moore, A Descriptive Vocabulary of the Language in Common Use "
    "Amongst the Aborigines of Western Australia (London: W. S. Orr & Co., 1842; "
    "Wikimedia Commons DjVu / English Wikisource ProofreadPage)"
)
CONVENTION = (
    "10 visually verified English Wikisource q3/q4 pages from the 1842 London edition: "
    "7 consecutive linguistic preface pages (djvu 11-17 / pp. vii-xiii, incl. 4 q4 validated) "
    "and 3 dictionary pages (djvu 83 / p. 63 KUN-KWI, djvu 122 / p. 102 WAR-WAU, "
    "djvu 157 / p. 137 GRA-GUM); wikitext formatting stripped ({{hi}}, {{sc}}, {{right}}, "
    "italic/bold quotes); ASCII '--' normalized to em-dash; running heads and page numbers "
    "omitted; Check 1 visual restorations fix OCR/transcriber slips against the 1842 scans "
    "(e.g., Gott->Gort, Worran-ăng->Warran-ăng, tile->the, missing 'as in'/'is'/'he'/'as', "
    "'0'->'O'); 1842 printed typo 'atttempted' preserved."
)
CONTAMINATION = (
    "Public Wikimedia Commons 1842 scan and English Wikisource q3/q4 transcriptions. "
    "See L202-churro-audit.json."
)
LICENCE = (
    "1842 W. S. Orr & Co. edition (public domain; Wikimedia Commons) and "
    "English Wikisource ProofreadPage transcriptions (CC BY-SA 4.0)"
)

# (djvu_page, printed_label, quality_level, section)
PAGE_SPECS: list[tuple[int, str, str, str]] = [
    (11, "vii", "q3", "preface-orthography"),
    (12, "viii", "q4", "preface-phonology"),
    (13, "ix", "q4", "preface-dialects"),
    (14, "x", "q4", "preface-phonology-dialects"),
    (15, "xi", "q4", "preface-dialect-continuum"),
    (16, "xii", "q3", "preface-syntax"),
    (17, "xiii", "q3", "preface-conclusion"),
    (83, "63", "q3", "dict-noongar-english"),
    (122, "102", "q3", "dict-noongar-english"),
    (157, "137", "q3", "dict-english-noongar"),
]

CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    11: [
        ("words :--A", "words:—A"),
        ("0, as in old", "O, as in old"),
        ("used Both as a consonant and a vowel\n", "used both as a consonant and a vowel.\n"),
        ("consonant;-- the same", "consonant;—the same"),
    ],
    12: [
        ("Ngin ring, wing", "Ng in ring, wing"),
        ("two r's, Marh-ra", "two r's, as in Marh-ra"),
        ("When this the case", "When this is the case"),
        ("as well the frequent", "as well as the frequent"),
    ],
    13: [
        ("Katta--Kal", "Katta—Kal"),
        ("0 is used for U", "O is used for U"),
        ("Gott for Gurt", "Gort for Gurt"),
    ],
    14: [],
    15: [],
    16: [],
    17: [
        ("tile same tongue", "the same tongue"),
        ("which might otherwise", "which he might otherwise"),
    ],
    83: [],
    122: [
        ("Worran-ăng", "Warran-ăng"),
        ("Watto-djin imp. verb.", "Watto-djin, imp. verb."),
    ],
    157: [
        ("Gum, edible of the Wattle-tree", "Gum, edible, of the Wattle-tree"),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_wikitext(raw: str) -> str:
    # Remove <noinclude>...</noinclude>
    text = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    # Strip wiki templates cleanly inside-out: {{sc|X}}, {{hi|X}}, {{right|X}}, etc.
    for _ in range(8):
        new = re.sub(r"\{\{(?:sc|hi|right|center|smaller|larger|x-larger)\|([^{}]*)\}\}", r"\1", text, flags=re.S)
        if new == text:
            break
        text = new
    # Remove any leftover rule/rh templates
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    # Strip bold/italic apostrophes
    text = text.replace("'''", "").replace("''", "")
    # Normalize CRLF
    text = text.replace("\r\n", "\n")
    # Collapse inline whitespace per line, drop trailing spaces, keep paragraph breaks
    out_lines: list[str] = []
    blank_run = 0
    for ln in text.splitlines():
        s = re.sub(r"[ \t]+", " ", ln.strip())
        if not s:
            blank_run += 1
            if blank_run == 1 and out_lines:
                out_lines.append("")
        else:
            blank_run = 0
            out_lines.append(s)
    # De-hyphenate line-break soft hyphens only for prose lines ending with "-" followed by lowercase?
    # Wait: keep original line breaks for single-column pages so visual line alignment matches!
    return "\n".join(out_lines).strip() + "\n"


def clean_page(djvu_page: int, raw: str) -> tuple[str, int]:
    text = strip_wikitext(raw)
    fixes = 0
    for old, new in CHECK1_FIXES.get(djvu_page, []):
        if old not in text:
            raise ValueError(f"djvu {djvu_page}: expected Check 1 target not found: {old!r}")
        fixes += text.count(old)
        text = text.replace(old, new)
    if "{{" in text or "}}" in text or "<" in text or ">" in text:
        raise ValueError(f"djvu {djvu_page}: leftover markup in cleaned text:\n{text[:400]}")
    return text, fixes


def render_djvu_page(djvu_path: Path, djvu_page: int, out_png: Path) -> tuple[int, int]:
    pnm = out_png.with_suffix(".pnm")
    subprocess.run(["ddjvu", "-format=pnm", f"-page={djvu_page}", str(djvu_path), str(pnm)], check=True)
    im = Image.open(pnm)
    # Save deterministic PNG (no timestamp/metadata)
    im.save(out_png, "PNG", optimize=False)
    size = im.size
    pnm.unlink()
    return size


def build(src_dir: Path, out_dir: Path) -> dict:
    djvu_path = src_dir / "commons" / DJVU_NAME
    revs_path = src_dir / "ws_check" / REVS_NAME
    if not djvu_path.is_file():
        raise FileNotFoundError(djvu_path)
    if not revs_path.is_file():
        raise FileNotFoundError(revs_path)

    djvu_sha = sha256_file(djvu_path)
    revs_sha = sha256_file(revs_path)
    revs_data = json.loads(revs_path.read_text(encoding="utf-8"))["query"]["pages"]
    by_page: dict[int, tuple[str, str]] = {}
    for p in revs_data.values():
        t = p["title"].rsplit("/", 1)[1]
        if t.isdigit():
            by_page[int(t)] = (p["title"], p["revisions"][0]["*"])

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict] = []
    total_fixes = 0
    for djvu_page, printed_label, quality, section in PAGE_SPECS:
        title, raw = by_page[djvu_page]
        page_id = f"p{djvu_page:03d}"
        stem = f"{SOURCE}__{page_id}"
        truth_text, fixes = clean_page(djvu_page, raw)
        total_fixes += fixes
        truth_path = pages_dir / f"{stem}.txt"
        truth_path.write_text(truth_text, encoding="utf-8")

        img_path = pages_dir / f"{stem}.png"
        width, height = render_djvu_page(djvu_path, djvu_page, img_path)
        img_sha = sha256_file(img_path)
        truth_sha = sha256_file(truth_path)
        truth_lines = len([ln for ln in truth_text.splitlines() if ln.strip()])
        ws_page_url = f"https://en.wikisource.org/wiki/{title.replace(' ', '_')}"

        records.append(
            {
                "collection": COLLECTION,
                "contamination": CONTAMINATION,
                "convention": CONVENTION,
                "edition_url": EDITION_URL,
                "era": "1842",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image_sha256": img_sha,
                "image_url": DJVU_URL,
                "item_url": ws_page_url,
                "kind": "19th-century printed Noongar-English vocabulary & orthography/dialect preface (Western Australia)",
                "language": "Noongar (Nyungar) / English",
                "licence": LICENCE,
                "licence_permits_images": True,
                "page_id": page_id,
                "printed_page": printed_label,
                "proofread_quality": quality,
                "publish_image": False,
                "reference_url": ws_page_url,
                "script": "Latn",
                "section": section,
                "source": SOURCE,
                "source_djvu_sha256": djvu_sha,
                "source_page": djvu_page,
                "source_revs_sha256": revs_sha,
                "stratum": STRATUM,
                "truth_chars": len(truth_text),
                "truth_lines": truth_lines,
                "truth_sha256": truth_sha,
                "width": width,
            }
        )

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode("utf-8")
    )
    return {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(records),
        "total_chars": sum(r["truth_chars"] for r in records),
        "total_lines": sum(r["truth_lines"] for r in records),
        "check1_fixes": total_fixes,
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest_local": draw_digest,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    summary = build(args.src, args.out)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
