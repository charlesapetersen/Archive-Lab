#!/usr/bin/env python3
"""Stage 13 Early Roman Judean Desert documentary papyrus plates (N344).

Slot: `he-hw-judean-desert-papyri` (Tier 1.a, Hebrew + Aramaic, `Hebr`,
handwriting, 50-135 CE).

Sources:
  - Images: The Leon Levy Dead Sea Scrolls Digital Library, Israel Antiquities
    Authority (`https://www.deadseascrolls.org.il/`, public manuscript search
    API). Private local benchmark evaluation only (`publish_image: false`);
    IAA Terms & Conditions forbid redistribution or public display.
  - Transcriptions: The Comprehensive Aramaic Lexicon (CAL), Hebrew Union
    College (`https://cal.huc.edu/showsubtexts.php?subtext=50&cset=H`),
    line-by-line scholarly Hebrew-script Unicode editions.

GT normalization policy (visible-only diplomatic RTL Hebrew Unicode):
  - Parse `<table class="text-display">` row by row.
  - Remove `<cal-variant>...</cal-variant>` editorial alternative blocks.
  - For slash-separated uncertain reading tokens (`A/B/`), retain only the
    first reading `A`.
  - Strip editorial restorations in square brackets `[...]`.
  - Strip CAL unreadable-glyph placeholders (`U+0660`), combining cantillation /
    doubt dots (`U+0591-U+05C7`), stray brackets/punctuation, and line numbers.
  - Retain Hebrew letters (`U+05D0-U+05EA`), digits where printed by CAL, and
    single spaces; normalize NFC.
"""
from __future__ import annotations

import argparse
import hashlib
import html as htmllib
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image, ImageChops

STRATUM = "N344"
SOURCE = "iaa-dss-cal-judean-desert-papyri"
DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52_he_judean_papyri"
DEFAULT_OUT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n344-stage"

LICENCE = (
    "Images © Israel Antiquities Authority (Leon Levy Dead Sea Scrolls Digital Library, "
    "deadseascrolls.org.il; private evaluation only, publish_image=false). "
    "Transcriptions: Comprehensive Aramaic Lexicon (CAL), Hebrew Union College "
    "(subtext=50 Archival, cal.huc.edu)."
)

# (page_id, slug, ms_label, site, date_label, doc_type, language, trim_white, cal_url)
PAGES: list[tuple[str, str, str, str, str, str, str, bool, str]] = [
    (
        "p01_mur18_55ce",
        "mur_18",
        "Mur.18 (MUR18)",
        "Wadi Murabba'at",
        "55/56 CE (Year 2 of Nero)",
        "Acknowledgment of debt (papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50300&sub=018&cset=H",
    ),
    (
        "p02_5_6hev7_pyadin7_120ce",
        "5_6hev_7_pyadin_7",
        "5/6Hev 7 (P.Yadin 7)",
        "Nahal Hever (Cave of Letters)",
        "120 CE",
        "Deed of gift (Babatha archive, papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50305&sub=007&cset=H",
    ),
    (
        "p03_5_6hev8_pyadin8_122ce",
        "5_6hev_8_pyadin_8",
        "5/6Hev 8 (P.Yadin 8)",
        "Nahal Hever (Cave of Letters)",
        "122 CE",
        "Purchase contract (Babatha archive, papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50305&sub=008&cset=H",
    ),
    (
        "p04_5_6hev10_pyadin10_122ce",
        "5_6hev_10_pyadin_10",
        "5/6Hev 10 (P.Yadin 10)",
        "Nahal Hever (Cave of Letters)",
        "122-125 CE",
        "Marriage contract / ketubbah (Babatha archive, papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50305&sub=010&cset=H",
    ),
    (
        "p05_5_6hev42_pyadin42_132ce",
        "5_6hev_42_pyadin_42",
        "5/6Hev 42 (P.Yadin 42)",
        "Nahal Hever (Cave of Letters)",
        "132 CE",
        "Lease agreement (papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50305&sub=042&cset=H",
    ),
    (
        "p06_pyadin50_132ce",
        "pyadin_50",
        "5/6Hev 50 (P.Yadin 50)",
        "Nahal Hever (Cave of Letters)",
        "132-135 CE",
        "Bar Kokhba administrative letter (papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50550&sub=50&cset=H",
    ),
    (
        "p07_pyadin53_132ce",
        "pyadin_53",
        "5/6Hev 53 (P.Yadin 53)",
        "Nahal Hever (Cave of Letters)",
        "132-135 CE",
        "Bar Kokhba administrative letter (papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50550&sub=53&cset=H",
    ),
    (
        "p08_pyadin55_132ce",
        "pyadin_55",
        "5/6Hev 55 (P.Yadin 55)",
        "Nahal Hever (Cave of Letters)",
        "132-135 CE",
        "Bar Kokhba administrative letter (papyrus, PAM 5176 IR)",
        "Aramaic",
        False,
        "https://cal.huc.edu/get_a_chapter.php?file=50550&sub=55&cset=H",
    ),
    (
        "p09_pyadin56_132ce",
        "pyadin_56",
        "5/6Hev 56 (P.Yadin 56)",
        "Nahal Hever (Cave of Letters)",
        "132-135 CE",
        "Bar Kokhba administrative letter (papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50550&sub=56&cset=H",
    ),
    (
        "p10_pyadin63_132ce",
        "pyadin_63",
        "5/6Hev 63 (P.Yadin 63)",
        "Nahal Hever (Cave of Letters)",
        "132-135 CE",
        "Bar Kokhba administrative letter (papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50550&sub=63&cset=H",
    ),
    (
        "p11_mur23_132ce",
        "mur_23",
        "Mur.23 (MUR23)",
        "Wadi Murabba'at",
        "132 CE (Year 1 of Freedom of Israel)",
        "Deed of sale of land (papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50300&sub=023&cset=H",
    ),
    (
        "p12_mur27_1c2c",
        "mur_27",
        "Mur.27 (MUR27)",
        "Wadi Murabba'at",
        "1st-2nd c. CE",
        "Deed of sale (papyrus)",
        "Aramaic",
        True,
        "https://cal.huc.edu/get_a_chapter.php?file=50300&sub=027&cset=H",
    ),
    (
        "p13_xhev_se8a_134ce",
        "xhev_se_8a",
        "XHev/Se 8a",
        "Nahal Hever / Seiyal",
        "134 CE (Year 3 of Freedom of Israel)",
        "Deed of sale (papyrus, PAM 40.996 IR)",
        "Aramaic",
        False,
        "https://cal.huc.edu/get_a_chapter.php?file=50303&sub=08a&cset=H",
    ),
]


def parse_cal_lines(html_text: str) -> list[str]:
    m = re.search(r'<table[^>]*class="text-display"[^>]*>(.*?)</table>', html_text, re.S)
    if not m:
        raise ValueError("Missing text-display table in CAL HTML")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S)
    lines: list[str] = []
    for row in rows:
        tds = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(tds) < 2:
            continue
        cell = re.sub(r"<cal-variant>.*?</cal-variant>", "", tds[1], flags=re.S)
        tokens_out: list[str] = []
        # Process word-by-word anchor tags so A/B/ alternatives do not merge
        anchors = re.findall(r"<a[^>]*>(.*?)</a>", cell, re.S)
        raw_tokens = anchors if anchors else [re.sub(r"<[^>]+>", " ", cell)]
        for tok in raw_tokens:
            t = htmllib.unescape(re.sub(r"<[^>]+>", "", tok))
            # If CAL lists slash-separated alternative readings A/B/, keep first
            if "/" in t:
                t = t.split("/", 1)[0]
            # Strip editorial restorations [...]
            t = re.sub(r"\[[^\]]*\]", "", t)
            t = t.replace("\u0660", "")
            t = re.sub(r"[\u0591-\u05c7]", "", t)
            # Strip any leftover unmatched brackets/punctuation
            t = re.sub(r"[^\u05d0-\u05ea0-9]", "", t)
            if t:
                tokens_out.append(t)
        line = unicodedata.normalize("NFC", " ".join(tokens_out)).strip()
        if line:
            lines.append(line)
    return lines


def trim_white_margins(img: Image.Image, pad: int = 24, thresh: int = 248) -> Image.Image:
    rgb = img.convert("RGB")
    bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, bg)
    gray = diff.convert("L")
    mask = gray.point(lambda p: 255 if p > (255 - thresh) else 0)
    bbox = mask.getbbox()
    if not bbox:
        return rgb
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(rgb.width, bbox[2] + pad)
    y1 = min(rgb.height, bbox[3] + pad)
    return rgb.crop((x0, y0, x1, y1))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    cands = json.loads((args.raw.parent / "w52_he_judean_papyri_candidates.json").read_text())
    thumb_by_label = {c["cal_label"].lower(): c["thumb"] for c in cands}

    manifest_rows = []
    total_lines = 0
    total_chars = 0
    for page_id, slug, ms_label, site, date_label, doc_type, lang, trim_white, cal_url in PAGES:
        img_src = args.raw / "imgs" / f"{slug}.jpg"
        html_src = args.raw / "raw" / f"{slug}.html"
        if not img_src.exists() or not html_src.exists():
            raise FileNotFoundError(f"Missing cached input for {page_id}: {img_src} / {html_src}")

        lines = parse_cal_lines(html_src.read_text(encoding="utf-8"))
        if not lines:
            raise ValueError(f"No lines parsed for {page_id}")
        gt_text = "\n".join(lines) + "\n"
        chars = len(gt_text.strip())
        total_lines += len(lines)
        total_chars += chars

        img = Image.open(img_src).convert("RGB")
        if trim_white:
            img = trim_white_margins(img, pad=24, thresh=246)
        img_name = f"{SOURCE}__{page_id}.png"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name
        img.save(img_out, format="PNG", optimize=True)
        txt_out.write_text(gt_text, encoding="utf-8")

        img_url = thumb_by_label.get(ms_label.split(" (")[0].lower(), "")
        manifest_rows.append(
            {
                "collection": f"Israel Antiquities Authority / Leon Levy Dead Sea Scrolls Digital Library — {site}; transcription via CAL (Hebrew Union College, subtext=50 Archival).",
                "contamination": "Verified via pinned CHURRO-DS cbeaba69 audit (metadata, passage, exact image SHA-256, held-out perceptual).",
                "convention": "Logical RTL Unicode diplomatic visible-only transcription (Hebrew codepoints U+05D0-U+05EA). CAL editorial restorations [...], <cal-variant> blocks, combining doubt dots (U+0591-U+05C7), and U+0660 unreadable-trace placeholders stripped; first alternative reading retained for A/B/ slashes.",
                "doc_type": "handwriting",
                "document_date": date_label,
                "edition_url": cal_url,
                "era": "Early Roman Judea (50-135 CE documentary papyri: Bar Kokhba, Nahal Hever, Wadi Murabba'at)",
                "gt_origin": "external-human-unreviewed",
                "height": img.height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": cal_url,
                "kind": f"Early Roman Judean Desert documentary papyrus ({ms_label}: {doc_type})",
                "language": lang,
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Jerusalem / Cincinnati",
                "publication_country": "Israel / USA",
                "publish_image": False,
                "reference_url": cal_url,
                "script": "Hebr",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": ms_label,
                "source_work": f"{ms_label} — {doc_type} ({site}, {date_label})",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": len(lines),
                "truth_sha256": sha256_file(txt_out),
                "width": img.width,
            }
        )
        print(
            f"STAGED {page_id:30s} | {img.width:4d}x{img.height:4d} | "
            f"{len(lines):2d} lines | {chars:4d} chars | {lines[0][:40]}"
        )

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for row in manifest_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"DONE: {len(manifest_rows)} pages, {total_lines} lines, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
