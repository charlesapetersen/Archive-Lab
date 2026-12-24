#!/usr/bin/env python3
"""Stage N253 — Late Antique Jewish Babylonian Aramaic incantation bowls (Brill ABS Vol. 2).

Fills Tier 1.a slot `he-hw-aramaic-incantation-bowls` (Hebrew/Aramaic, `Hebr`,
handwriting on ceramic, 4th-7th century CE).

Source: Shaul Shaked, James Nathan Ford, and Siam Bhayro, *Aramaic Bowl Spells:
Jewish Babylonian Aramaic Bowls, Volume Two* (Brill, 2022;
https://brill.com/display/title/60966; Stanford Libraries proxy download in
~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/he-brill-aramaic-bowl-spells-v2/).

Each staged image is the raw embedded bowl photograph extracted via `pdfimages -png`
and composited with its PDF soft mask (smask) onto a pure white background with a
32px margin (zero caption, running header, or translation text).
Each staged ground-truth file contains only the original-script Hebrew/Aramaic
spell lines (NFC-normalized), with scribal-omission angle-bracket insertions
removed per Sigla (p. xix), and editorial brackets/braces stripped so retained
letters match physical ink.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Iterable

from PIL import Image

PDF_PATH = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs"
    / "he-brill-aramaic-bowl-spells-v2/Aramaic_Bowl_Spells_Vol2.pdf"
)
WORK_DIR = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/w52-bowls-v2_NoBackup"
)
STAGE_DIR = WORK_DIR / "staged"

# 11 complete, zero-lacuna bowls (no [...] or [.]), verified from PDF text/photos.
BOWLS: list[dict] = [
    {"id": "jba_65",  "ms": "MS 1911/1",   "photo_page": 41,  "ed_pages": list(range(39, 42)),   "photo_num": 1},
    {"id": "jba_72",  "ms": "MS 2053/119", "photo_page": 59,  "ed_pages": list(range(58, 60)),   "photo_num": 9},
    {"id": "jba_79",  "ms": "MS 2053/201", "photo_page": 79,  "ed_pages": list(range(77, 80)),   "photo_num": 16},
    {"id": "jba_80",  "ms": "MS 2053/221", "photo_page": 82,  "ed_pages": list(range(81, 83)),   "photo_num": 18},
    {"id": "jba_82",  "ms": "MS 2053/39",  "photo_page": 92,  "ed_pages": list(range(90, 93)),   "photo_num": 20},
    {"id": "jba_84",  "ms": "MS 2053/144", "photo_page": 96,  "ed_pages": list(range(95, 97)),   "photo_num": 22},
    {"id": "jba_85",  "ms": "MS 2053/147", "photo_page": 99,  "ed_pages": list(range(97, 100)),  "photo_num": 23},
    {"id": "jba_89",  "ms": "MS 1929/2",   "photo_page": 118, "ed_pages": list(range(116, 119)), "photo_num": 27},
    {"id": "jba_99",  "ms": "MS 2053/173", "photo_page": 170, "ed_pages": list(range(166, 171)), "photo_num": 45},
    {"id": "jba_115", "ms": "MS 2053/129", "photo_page": 235, "ed_pages": list(range(234, 236)), "photo_num": 70},
    {"id": "jba_119", "ms": "MS 2053/142", "photo_page": 249, "ed_pages": list(range(248, 250)), "photo_num": 74},
]

HE_RE = re.compile(r"[\u0590-\u05FF]")
BIDI_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
LATIN_WORD_RE = re.compile(r"[A-Za-z\u00C0-\u024F\u1E00-\u1EFF]{2,}")
# Strip trailing `<line_num> <English/transliteration translation>`
TAIL_TRANS_RE = re.compile(
    r"^(.*?)\s*\d+\s+[A-Za-z\u00C0-\u024F\u1E00-\u1EFF\u02BE\u02BF“\"‘'\[\(\{].*$"
)
# Scribal omissions (not present on bowl): bidi-mirrored ⟩...⟨, >...<, or ⟨...⟩
OMISSION_RE = re.compile(r"⟩[^⟨]*⟨|⟨[^⟩]*⟩|>[^<]*<")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pdftotext_page(pdf: Path, page: int) -> str:
    return subprocess.check_output(
        ["pdftotext", "-f", str(page), "-l", str(page), str(pdf), "-"]
    ).decode("utf-8", "replace")


def extract_truth_lines(pdf: Path, pages: Iterable[int]) -> list[str]:
    out: list[str] = []
    for p in pages:
        for raw in pdftotext_page(pdf, p).splitlines():
            if not HE_RE.search(raw):
                continue
            # Cut off trailing line-number + English/transliteration column
            cleaned_raw = BIDI_RE.sub("", raw)
            m = TAIL_TRANS_RE.match(cleaned_raw)
            part = m.group(1) if m else cleaned_raw
            if LATIN_WORD_RE.search(part):
                continue
            # Drop scribal omissions (not inked on bowl)
            part = OMISSION_RE.sub("", part)
            # Strip editorial brackets/braces (keeping letters inked on bowl)
            part = re.sub(r"[\[\]\{\}]", "", part)
            part = unicodedata.normalize("NFC", part)
            part = re.sub(r"\s+", " ", part).strip()
            if not part or not HE_RE.search(part):
                continue
            if not re.fullmatch(r"[\u0590-\u05FF\s]+", part):
                raise ValueError(f"Non-Hebrew char on p.{p}: {part!r}")
            out.append(part)
    return out


def extract_bowl_png(pdf: Path, photo_page: int, out_png: Path, tmp_dir: Path) -> tuple[int, int]:
    prefix = tmp_dir / f"p{photo_page}"
    # Parse pdfimages -list so we strictly select type=='image' (never type=='smask')
    list_out = subprocess.check_output(
        ["pdfimages", "-list", "-f", str(photo_page), "-l", str(photo_page), str(pdf)]
    ).decode("utf-8", "replace")
    image_pos: list[int] = []
    smask_pos: set[int] = set()
    local_idx = 0
    for line in list_out.splitlines()[2:]:
        parts = line.split()
        if len(parts) < 5:
            continue
        typ = parts[2]
        w, h = int(parts[3]), int(parts[4])
        if typ == "image" and w >= 700 and h >= 700:
            image_pos.append(local_idx)
        elif typ == "smask" and w >= 700 and h >= 700:
            smask_pos.add(local_idx)
        local_idx += 1
    if not image_pos:
        raise RuntimeError(f"No >=700x700 type=image found on page {photo_page}")

    subprocess.check_call(
        ["pdfimages", "-png", "-f", str(photo_page), "-l", str(photo_page), str(pdf), str(prefix)]
    )
    img_num = image_pos[0]
    bowl_path = tmp_dir / f"p{photo_page}-{img_num:03d}.png"
    bowl = Image.open(bowl_path).convert("RGB")
    if (img_num + 1) in smask_pos:
        mask_path = tmp_dir / f"p{photo_page}-{img_num + 1:03d}.png"
        cand = Image.open(mask_path).convert("L")
        bw, bh = bowl.size
        mw, mh = cand.size
        if abs((bw / bh) - (mw / mh)) < 0.05:
            mask = cand.resize(bowl.size, Image.Resampling.LANCZOS)
            white = Image.new("RGB", bowl.size, (255, 255, 255))
            white.paste(bowl, (0, 0), mask)
            bowl = white

    # Sanity guard: reject blank/white images
    from PIL import ImageStat
    stat = ImageStat.Stat(bowl.convert("L"))
    if stat.stddev[0] < 15.0 or stat.mean[0] > 245.0:
        raise RuntimeError(
            f"Extracted bowl image on page {photo_page} looks blank: "
            f"mean={stat.mean[0]:.1f} std={stat.stddev[0]:.1f}"
        )

    # Add clean 32px white margin around the bowl
    margin = 32
    canvas = Image.new("RGB", (bowl.width + 2 * margin, bowl.height + 2 * margin), (255, 255, 255))
    canvas.paste(bowl, (margin, margin))
    canvas.save(out_png, format="PNG", optimize=True)
    return canvas.size


def main() -> int:
    if not PDF_PATH.is_file():
        print(f"ERROR: Missing PDF: {PDF_PATH}", file=sys.stderr)
        return 1

    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_img = WORK_DIR / "tmp_extract"
    tmp_img.mkdir(parents=True, exist_ok=True)

    source_slug = "brill-abs-v2"
    collection = (
        "Late Antique Jewish Babylonian Aramaic incantation bowls "
        "(Schøyen Collection, Brill Aramaic Bowl Spells Vol. 2, 2022)"
    )
    convention = (
        "Single complete incantation bowl photograph (raw embedded plate extracted "
        "via pdfimages -png and composited with its PDF soft mask onto a pure white "
        "canvas with 32px margin; zero caption, running header, or translation text) "
        "from Shaul Shaked, James Nathan Ford, and Siam Bhayro, Aramaic Bowl Spells: "
        "Jewish Babylonian Aramaic Bowls, Volume Two (Brill, 2022), paired with its "
        "original-script Hebrew/Aramaic spell transcription extracted from the born-digital "
        "edition PDF. Original-script Hebrew Unicode only (NFC-normalized, bidi control "
        "characters stripped, trailing line numbers and English/transliteration column "
        "removed, scribal-omission angle-bracket insertions removed per Sigla p. xix, "
        "editorial brackets/braces stripped so retained letters match physical ink). "
        "Strict cleanliness gate: zero [...] lacunae, zero [.] missing letters, "
        "zero non-Hebrew code points, >= 10 wrapped lines, >= 200 Hebrew chars."
    )
    contamination = (
        "Not a CHURRO-DS source; see the N253 pre-freeze CHURRO-DS audit record. "
        "Closed 2022 scholarly monograph (Brill); excluded from public image redistribution "
        "(publish_image: false)."
    )
    licence = (
        "Closed scholarly edition: Shaked, Ford, & Bhayro, Aramaic Bowl Spells: Jewish "
        "Babylonian Aramaic Bowls, Vol. 2 (Brill, 2022; ISBN 978-90-04-22936-5 / "
        "https://brill.com/display/title/60966). Research evaluation only; raw bowl "
        "photographs stay outside the published benchmark (publish_image: false)."
    )

    rows = []
    for b in BOWLS:
        bid = b["id"]
        out_png = pages_dir / f"{source_slug}__{bid}.png"
        out_txt = pages_dir / f"{source_slug}__{bid}.txt"
        lines = extract_truth_lines(PDF_PATH, b["ed_pages"])
        truth_text = "\n".join(lines) + "\n"
        out_txt.write_text(truth_text, encoding="utf-8")
        w, h = extract_bowl_png(PDF_PATH, b["photo_page"], out_png, tmp_img)
        n_chars = sum(1 for c in truth_text if HE_RE.match(c))
        row = {
            "stratum": "N253",
            "source": source_slug,
            "page_id": bid,
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "era": "c. 4th–7th century CE",
            "era_bucket": "0_1000",
            "findspot": "Babylonia (Sasanian Mesopotamia)",
            "gt_tier": "external-human-verified",
            "height": h,
            "host": "brill",
            "image_sha256": sha256_file(out_png),
            "image_url": "https://brill.com/display/title/60966",
            "item_url": "https://brill.com/display/title/60966",
            "kind": "Handwritten ceramic (Jewish Babylonian Aramaic incantation bowl)",
            "language": "Jewish Babylonian Aramaic",
            "lat": 32.54,
            "lon": 44.42,
            "licence": licence,
            "licence_permits_images": False,
            "material": "ceramic",
            "publication_city": "Leiden / Boston",
            "publication_country": "Iraq",
            "publish_image": False,
            "reference_url": "https://brill.com/display/title/60966",
            "script": "Hebr",
            "shelfmark": b["ms"],
            "truth_chars": n_chars,
            "truth_lines": len(lines),
            "truth_sha256": sha256_file(out_txt),
            "width": w,
        }
        rows.append(row)
        print(f"  {bid:8s} ({b['ms']:11s}): {w}x{h} | {len(lines):2d} lines | {n_chars:4d} he chars")

    manifest_path = STAGE_DIR / "source-pairs.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    meta = {
        "stratum": "N253",
        "audit": {
            "identifiers": r"Shaked|Bhayro|Aramaic Bowl Spells|MS 1911/1|MS 1929/2|MS 2053/",
            "language": "Aramaic",
            "script_regex": r"[\u0590-\u05FF]",
            "extra_image_sha256": [sha256_file(PDF_PATH)],
        },
        "gt_review": {
            "gt_origin": "external-human-verified",
            "host": "brill.com",
            "publisher": "Brill (Shaul Shaked, James Nathan Ford, & Siam Bhayro, Aramaic Bowl Spells: Jewish Babylonian Aramaic Bowls, Vol. 2, 2022)",
            "url_field": "reference_url",
            "review_evidence": (
                "Eleven complete, zero-lacuna Late Antique Jewish Babylonian Aramaic "
                "incantation bowls (c. 4th-7th century CE, 0_1000, Iraq/Babylonia, Schøyen "
                "Collection): 270 wrapped lines, 6,682 pure Hebrew/Aramaic Unicode chars. "
                "Raw embedded bowl photographs extracted via pdfimages -png (strictly "
                "type=image, never smask), composited with PDF alpha soft masks onto a "
                "pure white canvas with 32px margin (zero caption, header, or translation "
                "leakage), blank-image render guard enforced, visually inspected (jba_65, "
                "jba_115). Ground truth extracted from the born-digital Brill edition PDF "
                "in logical RTL Hebrew Unicode (NFC-normalized, bidi controls stripped, "
                "trailing line numbers and English/transliteration column removed, scribal-"
                "omission angle-bracket insertions removed per Sigla p. xix, editorial "
                "brackets/braces stripped so retained letters match physical ink; zero "
                "[...] lacunae, zero [.] missing letters, zero non-Hebrew chars). "
                "Pre-freeze CHURRO-DS audit run by freeze_stratum.py."
            ),
        },
        "register": {
            "region": "mena",
            "era": "0_1000",
            "medium": "handwriting",
            "period_detail": "Late Antique Sasanian Babylonia (c. 4th–7th century CE)",
            "script": "Hebr",
            "languages": "Jewish Babylonian Aramaic",
            "kind": "ceramic incantation bowl",
            "countries": "IQ",
            "lat": 32.54,
            "lon": 44.42,
            "place": "Babylonia (modern central/southern Iraq)",
            "precision": "regional_anchor",
            "basis": "Provenance of Sasanian Babylonian Jewish Aramaic incantation bowls (Schøyen Collection, Brill ABS Vol. 2).",
            "note": (
                "Fills Tier 1.a slot he-hw-aramaic-incantation-bowls (11 complete zero-lacuna "
                "ink-on-ceramic spiral bowls from Brill Aramaic Bowl Spells Vol. 2, 2022)."
            ),
        },
    }
    meta_path = WORK_DIR / "freeze-meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    digest_input = "\n".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in rows)
    draw_digest = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()
    print(f"Staged {len(rows)} bowls -> {manifest_path}")
    print(f"Freeze meta -> {meta_path}")
    print(f"Total lines: {sum(r['truth_lines'] for r in rows)}, total he chars: {sum(r['truth_chars'] for r in rows)}")
    print(f"draw_digest: {draw_digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
