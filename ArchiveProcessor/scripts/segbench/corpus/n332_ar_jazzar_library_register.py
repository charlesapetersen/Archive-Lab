#!/usr/bin/env python3
"""Stage 12 single-page manuscript inventory register pages (N332) from Brill 71496.

Source:
  - Said Aljoumani, Guy Burak, and Konrad Hirschler (eds.), *The Library of Aḥmad Pasha
    al-Jazzār: Book Culture in Late Ottoman Palestine* (Leiden: Brill, 2025).
  - Open Access PDF (`CC BY-NC-ND 4.0`), DOI: `10.1163/9789004720527`
  - ISBN (e-book): `978-90-04-72052-7`
  - Local file: `9789004720527-71496.pdf`
  - Pinned SHA-256: `198805823e04ac2ab147ded2afa9d2185897f82c06da142d7715a32008bd7198`
  - Edition of the Inventory (Said Aljoumani): `doi:10.1163/9789004720527_028` (PDF pp. 496-575)
  - Facsimile of the Inventory: `doi:10.1163/9789004720527_029` (PDF pp. 576-618)

Selection (12 non-canonical secular scholarly inventory pages, 310 book-register cards):
  - Spread PDF p.605 (fac-029): pp. 56-57 (History — entries 1256-1312)
  - Spread PDF p.608 (fac-032): pp. 60-61 (History end + Lexicography — entries 1373-1422)
  - Spread PDF p.609 (fac-033): pp. 62-63 (Medicine — entries 1423-1471)
  - Spread PDF p.610 (fac-034): pp. 64-65 (Astronomy/Geometry/Occult — entries 1472-1522)
  - Spread PDF p.611 (fac-035): pp. 66-67 (Astronomy/Chemistry + Persian — entries 1523-1570)
  - Spread PDF p.612 (fac-036): pp. 68-69 (Persian end + Ottoman Turkish — entries 1571-1619)

Each two-page spread is split cleanly down the center gutter (with 18 px safety padding)
into two individual manuscript pages matching the exact entry boundaries verified visually
against the facsimile images. Brill PDF font extraction artifacts (bidi controls, tatweel,
intra-word kerning spaces, duplicate combining marks, footnote superscripts, and running
entry numbers) are cleaned deterministically.

Requires `Pillow`, `pdfimages`, and `pdftotext`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

STRATUM = "N332"
SOURCE = "brill-71496-jazzar-library-register"
EXPECTED_PDF_SHA256 = "198805823e04ac2ab147ded2afa9d2185897f82c06da142d7715a32008bd7198"
DEFAULT_PDF = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/t4-brill-jazzar-library-register"
    / "9789004720527-71496.pdf"
)

LICENCE = (
    "CC BY-NC-ND 4.0 — Said Aljoumani, Guy Burak, and Konrad Hirschler (eds., 2025), "
    "The Library of Aḥmad Pasha al-Jazzār: Book Culture in Late Ottoman Palestine, "
    "Koninklijke Brill BV, Leiden, DOI 10.1163/9789004720527. "
    "Edition by Said Aljoumani (doi:10.1163/9789004720527_028); "
    "Facsimile (doi:10.1163/9789004720527_029). Non-commercial benchmark evaluation use only."
)

CONVENTION = (
    "Single manuscript page (cropped from two-page facsimile opening spread) of an "
    "1804-1805 (1219 AH) Ottoman Palestine library waqf inventory register (Acre, "
    "al-Jazzār Mosque), arranged as a 4-column grid of structured book-register cards "
    "(title, script style, paper size, binding, condition, volume count), with section "
    "headings and angled accounting totals. Ground truth is derived from Said Aljoumani's "
    "2025 Brill scholarly edition in logical Unicode reading order (right-to-left, "
    "top-to-bottom across each row of cards), with editor apparatus (running entry numbers, "
    "footnote markers, bracketed section indices) stripped and Brill PDF font kerning "
    "artifacts normalized."
)

CONTAMINATION = (
    "Published 2025 by Brill (DOI 10.1163/9789004720527); post-2024 release, verified "
    "clean via churro_audit_stream.py. Secular scholarly inventory pages (history, "
    "lexicography, medicine, astronomy, geometry, chemistry, Persian and Ottoman Turkish "
    "literature); zero canonical or scriptural text."
)

# (spread_pdf_page, right_folio, left_folio, split_frac)
SPREADS = [
    (605, 56, 57, 0.510),
    (608, 60, 61, 0.505),
    (609, 62, 63, 0.505),
    (610, 64, 65, 0.505),
    (611, 66, 67, 0.505),
    (612, 68, 69, 0.505),
]

# Visually verified exact entry-number spans & section headers/totals per folio page.
PAGE_SPECS = [
    {
        "folio": 56,
        "entry_start": 1256,
        "entry_end": 1282,
        "prefix_lines": [],
        "suffix_lines": [],
        "section": "History (al-tarikh)",
    },
    {
        "folio": 57,
        "entry_start": 1283,
        "entry_end": 1312,
        "prefix_lines": [],
        "suffix_lines": [],
        "section": "History (al-tarikh)",
    },
    {
        "folio": 60,
        "entry_start": 1373,
        "entry_end": 1398,
        "prefix_lines": [],
        "insert_before": {1396: ["كتب علم اللغة"]},
        "suffix_lines": [],
        "section": "History (end) & Lexicography (ilm al-lugha)",
    },
    {
        "folio": 61,
        "entry_start": 1399,
        "entry_end": 1422,
        "prefix_lines": [],
        "suffix_lines": ["حسابه نمرو 27 فقط سبعة وعشرين لا غير"],
        "section": "Lexicography (ilm al-lugha)",
    },
    {
        "folio": 62,
        "entry_start": 1423,
        "entry_end": 1449,
        "prefix_lines": ["كتب علم الطب"],
        "suffix_lines": [],
        "section": "Medicine (ilm al-tibb)",
    },
    {
        "folio": 63,
        "entry_start": 1450,
        "entry_end": 1471,
        "prefix_lines": [],
        "suffix_lines": ["حسابه نمرو 49 فقط تسعة وأربعين لا غير"],
        "section": "Medicine (ilm al-tibb)",
    },
    {
        "folio": 64,
        "entry_start": 1472,
        "entry_end": 1498,
        "prefix_lines": ["كتب علم الفلك والهيئة والحرف والروحاني والرمل والهندسة والحساب والكيمياء"],
        "suffix_lines": [],
        "section": "Astronomy, Geometry, Arithmetic & Occult Sciences",
    },
    {
        "folio": 65,
        "entry_start": 1499,
        "entry_end": 1522,
        "prefix_lines": [],
        "suffix_lines": [],
        "section": "Astronomy, Geometry, Arithmetic & Occult Sciences",
    },
    {
        "folio": 66,
        "entry_start": 1523,
        "entry_end": 1546,
        "prefix_lines": [],
        "suffix_lines": [],
        "section": "Astronomy, Arithmetic & Chemistry",
    },
    {
        "folio": 67,
        "entry_start": 1547,
        "entry_end": 1570,
        "prefix_lines": [],
        "insert_before": {1553: ["حسابه نمرو 80 فقط ثمانين لا غير", "كتب الفارسي"]},
        "suffix_lines": [],
        "section": "Chemistry (end) & Persian Books (kutub al-farisi)",
    },
    {
        "folio": 68,
        "entry_start": 1571,
        "entry_end": 1592,
        "prefix_lines": [],
        "insert_before": {1575: ["كتب التركي"]},
        "suffix_lines": [],
        "section": "Persian Books (end) & Ottoman Turkish Books (kutub al-turki)",
    },
    {
        "folio": 69,
        "entry_start": 1593,
        "entry_end": 1619,
        "prefix_lines": [],
        "suffix_lines": [],
        "section": "Ottoman Turkish Books (kutub al-turki)",
    },
]

# Deterministic fixes for Brill PDF Arabic font extraction kerning splits.
_BRILL_REPLACEMENTS = [
    ("الر بع", "الربع"), ("ر بع", "ربع"),
    ("شر يف", "شريف"), ("شر يفة", "شريفة"),
    ("الشر يف", "الشريف"), ("الشر يفة", "الشريفة"),
    ("ر يحاني", "ريحاني"), ("الأر يب", "الأريب"),
    ("الجر ي", "الجري"), ("عز يز", "عزيز"),
    ("مجر بات", "مجربات"), ("تار يخ", "تاريخ"),
    ("التار يخ", "التاريخ"), ("طو يل", "طويل"),
    ("الطو يل", "الطويل"), ("و باطنا", "وباطنا"),
    ("و غيرها", "وغيرها"), ("و غيره", "وغيره"),
    ("المقر يزي", "المقريزي"), ("فار سي", "فارسي"),
    ("الفار سي", "الفارسي"), ("و في", "وفي"),
    ("تعر يف", "تعريف"), ("تقو يم", "تقويم"),
    ("الد ين", "الدين"), ("الد يوان", "الديوان"),
    ("د يوان", "ديوان"), ("مصر ي", "مصري"),
    ("تر كي", "تركي"), ("التر كي", "التركي"),
    ("أر بعة", "أربعة"), ("وعشر ين", "وعشرين"),
    ("عشر ين", "عشرين"), ("أر بعين", "أربعين"),
    ("و ذلك", "وذلك"), ("ز يجا", "زيجا"),
    ("ز يج", "زيج"), ("الز يج", "الزيج"),
    ("و ظرف", "وظرف"), ("و ظروف", "وظروف"),
    ("و سط", "وسط"), ("تر تيب", "ترتيب"),
    ("التر تيب", "الترتيب"), ("الجز ؤ", "الجزؤ"),
    ("سير ة", "سيرة"), ("السير ة", "السيرة"),
    ("الطبر ي", "الطبري"), ("الز بيدي", "الزبيدي"),
    ("القاهر ة", "القاهرة"), ("الناصر ي", "الناصري"),
    ("الحضر ة", "الحضرة"), ("القز ويني", "القزويني"),
    ("الغر يب", "الغريب"), ("الصر ف", "الصرف"),
    ("البد يع", "البديع"), ("إر شاد", "إرشاد"),
    ("الإر شاد", "الإرشاد"), ("ر سالة", "رسالة"),
    ("الر سالة", "الرسالة"), ("ر سائل", "رسائل"),
    ("ثلا ثون", "ثلاثون"), ("و ثلاثون", "وثلاثون"),
    ("القر يب", "القريب"), ("الأد يب", "الأديب"),
    ("العر بية", "العربية"), ("العر بي", "العربي"),
    ("المحر م", "المحرم"), ("بر كلي", "بركلي"),
    ("بر كلى", "بركلى"), ("خر يدة", "خريدة"),
    ("مغر بي", "مغربي"), ("طر يق", "طريق"),
    ("الإ بر يز", "الإبريز"), ("البور يني", "البوريني"),
    ("المتبحر ين", "المتبحرين"), ("المتأخر ين", "المتأخرين"),
    ("ثمرا ت", "ثمرات"), ("تصر يف", "تصريف"),
    ("م ُذ َه ّ َب", "مُذَهَّب"), ("مُجلََ ّد", "مُجَلَّد"),
    ("مُجلَد", "مُجَلَّد"), ("مُج َدْ و َل", "مُجَدْوَل"), ("مُجَدْ وَل", "مُجَدْوَل"),
    ("مُحـيَ ّر", "مُحَيَّر"), ("مُحيَر", "مُحَيَّر"),
    ("الـك", "الك"), ("الـع", "الع"), ("الـج", "الج"),
    ("مكر ّم", "مكرم"), ("و ال", "وال"),
    ("نمُرِ و", "نمرو"), ("نمُرِو", "نمرو"),
    ("السخاو ية", "السخاوية"), ("1189بخط", "1189 بخط"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_arabic(text: str) -> str:
    # Strip bidi controls, soft hyphens, BOM
    s = re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\u00ad\ufeff]", "", text)
    # Strip tatweel
    s = s.replace("\u0640", "")
    # Remove spaces before combining diacritics
    s = re.sub(r"\s+([\u064b-\u065f\u0670])", r"\1", s)
    # Apply deterministic Brill font kerning repairs
    for old, new in _BRILL_REPLACEMENTS:
        s = s.replace(old, new)
    # Strip inline footnote superscript numbers (3-digit 200-350 adjacent to Arabic or punct), preserving word space
    s = re.sub(r"(?<=[\u0600-\u06ff\u064b-\u065f\]])(?:\s*)(2[0-9]{2}|3[0-4][0-9])(?=[\s\u0600-\u06ff\.\,،]|$)", " ", s)
    # Strip trailing ".1" volume indicator artifacts -> "1"
    s = re.sub(r"\.1\s*$", " 1", s)
    # Collapse duplicate diacritics
    s = re.sub(r"\u0651{2,}", "\u0651", s)
    s = re.sub(r"\u064e{2,}", "\u064e", s)
    # Strip editor brackets around supplied words/lacunae markers
    s = s.replace("]…[", "…")
    s = re.sub(r"[\[\]]", "", s)
    # Normalize trailing punctuation & whitespace
    s = re.sub(r"[ \t]+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def extract_entries(pdf_path: Path) -> dict[int, str]:
    entries: dict[int, str] = {}
    for p in range(552, 571):
        raw = subprocess.check_output(
            ["pdftotext", "-f", str(p), "-l", str(p), str(pdf_path), "-"]
        ).decode("utf-8", errors="replace")
        txt = re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", raw)
        for line in txt.splitlines():
            l = line.strip()
            m = re.match(r"^-(\d{3,4})\s*(.+)$", l)
            if m:
                eid = int(m.group(1))
                entries[eid] = clean_arabic(m.group(2))
    return entries


def extract_spread_images(pdf_path: Path, tmp_dir: Path) -> dict[int, Path]:
    spread_paths: dict[int, Path] = {}
    for spread_page, rf, lf, frac in SPREADS:
        prefix = tmp_dir / f"sp_{spread_page}"
        subprocess.run(
            ["pdfimages", "-f", str(spread_page), "-l", str(spread_page), "-j", str(pdf_path), str(prefix)],
            check=True,
        )
        matches = sorted(tmp_dir.glob(f"sp_{spread_page}-*.jpg"))
        if not matches:
            raise RuntimeError(f"No embedded JPEG extracted for PDF page {spread_page}")
        im = Image.open(matches[0]).convert("RGB")
        w, h = im.size
        gx = int(w * frac)
        pad = 18
        right_im = im.crop((max(0, gx - pad), 0, w, h))
        left_im = im.crop((0, 0, min(w, gx + pad), h))
        rp = tmp_dir / f"p{rf:02d}.jpg"
        lp = tmp_dir / f"p{lf:02d}.jpg"
        right_im.save(rp, "JPEG", quality=92)
        left_im.save(lp, "JPEG", quality=92)
        spread_paths[rf] = rp
        spread_paths[lf] = lp
    return spread_paths


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", type=Path, default=DEFAULT_PDF, help="Path to 9789004720527-71496.pdf")
    ap.add_argument("--out", type=Path, required=True, help="Staging output directory")
    args = ap.parse_args()

    if not args.pdf.is_file():
        raise SystemExit(f"PDF not found: {args.pdf}")
    actual_sha = sha256_file(args.pdf)
    if actual_sha != EXPECTED_PDF_SHA256:
        raise SystemExit(f"SHA-256 mismatch: expected {EXPECTED_PDF_SHA256}, got {actual_sha}")

    out_dir = args.out
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    entries = extract_entries(args.pdf)
    missing = [k for k in range(1256, 1620) if k not in entries]
    if missing:
        raise RuntimeError(f"Missing edition entries: {missing[:10]}")

    pairs = []
    with tempfile.TemporaryDirectory(prefix="n332-jazzar-") as td:
        img_map = extract_spread_images(args.pdf, Path(td))
        for spec in PAGE_SPECS:
            folio = spec["folio"]
            e0, e1 = spec["entry_start"], spec["entry_end"]
            insert_before = spec.get("insert_before", {})
            lines = list(spec["prefix_lines"])
            for eid in range(e0, e1 + 1):
                if eid in insert_before:
                    lines.extend(insert_before[eid])
                lines.append(entries[eid])
            lines.extend(spec["suffix_lines"])
            gt_text = unicodedata.normalize("NFC", "\n".join(lines) + "\n")
            gt_bytes = gt_text.encode("utf-8")

            page_id = f"folio{folio:02d}"
            img_name = f"{SOURCE}__{page_id}.jpg"
            txt_name = f"{SOURCE}__{page_id}.txt"

            img_bytes = img_map[folio].read_bytes()
            (pages_dir / img_name).write_bytes(img_bytes)
            (pages_dir / txt_name).write_bytes(gt_bytes)

            with Image.open(img_map[folio]) as im:
                w, h = im.size

            pairs.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "track": "breadth",
                "page_id": page_id,
                "source_page_id": f"facsimile-folio-{folio:02d}",
                "source_page": folio,
                "source_pdf_sha256": EXPECTED_PDF_SHA256,
                "language": "Arabic (with Persian & Ottoman Turkish entries)",
                "iso_639_3": "ara",
                "script": "Arab",
                "kind": "Handwritten 18c/19c Ottoman Palestine library waqf inventory register (4-column card grid)",
                "collection": "The Library of Ahmad Pasha al-Jazzar: Book Culture in Late Ottoman Palestine (Brill, 2025)",
                "document_date": "1804-1805",
                "era": "1804-1805 (1219 AH, late Ottoman Acre)",
                "publication_city": "Acre (Akka)",
                "publication_country": "Ottoman Palestine",
                "section": spec["section"],
                "entry_range": f"{e0}-{e1}",
                "entries_count": e1 - e0 + 1,
                "image_url": "https://doi.org/10.1163/9789004720527_029",
                "item_url": "https://doi.org/10.1163/9789004720527",
                "reference_url": "https://doi.org/10.1163/9789004720527_028",
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": w,
                "height": h,
                "image_sha256": sha256_bytes(img_bytes),
                "truth_sha256": sha256_bytes(gt_bytes),
                "truth_chars": len(gt_text.strip()),
                "truth_lines": len(lines),
            })

    jsonl_path = out_dir / "source-pairs.jsonl"
    jsonl_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in pairs) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(pairs)} pages ({sum(p['entries_count'] for p in pairs)} cards, "
          f"{sum(p['truth_chars'] for p in pairs)} chars) -> {out_dir}")


if __name__ == "__main__":
    main()
