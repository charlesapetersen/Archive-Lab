#!/usr/bin/env python3
"""Stage the pinned Arab Traders in Their Own Words Levantine Arabic letters draw (N252)."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

import extension_manifest as ext

WORK_URL = "https://brill.com/display/title/61502"
PDF_SHA256 = "0ba3b2ace272dfe96c7546b986420ef1f8ed1da33085afcf376dbabc1f55798a"
EDITION_REF = (
    "Boris Liebrenz, Arab Traders in Their Own Words: Merchant Letters from the "
    "Eastern Mediterranean around 1800, Handbook of Oriental Studies Section One, "
    "Vol. 165 (Leiden: Brill, 2022), ISBN 978-90-04-50524-7 (e-book)"
)

CONVENTION = (
    "Transcribe the handwritten ca. 1801–1804 Levantine Arabic merchant letters "
    "(Forschungsbibliothek Schloss Friedenstein Gotha, Ms. orient. A 2837, A 2838, "
    "and A 2840) in original Arabic script following the Liebrenz (2022) edition "
    "line order (recto body, second/left column or marginal postscript as edited). "
    "Preserve historical merchant orthography, dialectal spellings, and Eastern "
    "Arabic numerals. Normalize Unicode NFC, narrow no-break spaces (U+202F) and "
    "non-breaking spaces (U+00A0) to ASCII spaces, strip bidi control characters, "
    "tatweel (U+0640), PDF footnote superscripts, and editorial bracket markers "
    "([كذا], angle brackets, parentheses around tentative readings); represent "
    "unreadable lacunae as an ellipsis (…). Address versos, library pencil "
    "shelfmarks, and English edition apparatus are excluded."
)

CONTAMINATION = (
    "Copyrighted Brill e-book accessed via Stanford institutional subscription "
    "(private benchmark pack only; licence_permits_images=false, do not redistribute "
    "plate scans publicly). Original manuscripts are held at Forschungsbibliothek "
    "Schloss Friedenstein Gotha (Ms. orient. A 2837, A 2838, A 2840). Exclude any "
    "model trained on Liebrenz (2022) or on the Gotha merchant-letter volumes "
    "unless provenance establishes source disjointness. Note: Brill fig. 28a (PDF "
    "p. 340, pencil 59) is actually Letter 177 (Ms. orient. A 2837, no. 59), "
    "misplaced under Letter 59 in the published PDF; paired here with Letter 177's "
    "transcription."
)

BIDI_CTRL = dict.fromkeys(
    map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\ufeff"),
    None,
)

# Exact logical-order fixes for lines where mutool emits visual-order Arabic+digits,
# verified against pdftotext and the manuscript plate images.
MANUAL_FIX: dict[str, dict[str, str]] = {
    "l006_r": {
        "اهانغبصو ٠٢ رعس ريثكةبيط ةضيب ةينامركهلاش ةفل مكـل": "لكم لفة شاله كرمانية بيضة طيبة كثير سعر ٢٠ وصبغناها",
        "متركذو مكمولعم نوكي ٦٤ هـ.. مهنع نمث درف مهلك ضيب": "بيض كلهم فرد ثمن عنهم ٤٦ هـ يكون معلومكم وذكرتم",
        "ةنس ةدعقلا يذ ١١ يف اعدلاو مقرو": "ورقم والدعا في ١١ ذي القعدة سنة ١٢١٥",
        "٥١٢١": "",
    },
    "l016_r": {
        "لطرلا ةضف ةسمخ دوزب ناك اذا ٠٣ ةضف لطرلا رعس هاعم": "معاه سعر الرطل فضة ٣٠ اذا كان بزود خمسة فضة الرطل",
        "قباسلب هيلع مكانفرع يذلاو ساب الو ٥٣ ةضف نوكيب مكفرط": "طرفكم بيكون فضة ٣٥ ولا باس والذي عرفناكم عليه بلسابق",
        "نالا هيمل هينودعس دوخ ٠١ ـ رعس هيابعلا اوعاب ريتك رصم": "مصر كتير باعوا العبايه سعر ١٠ خود سعدونيه لميه الان",
        "ناضمر ٥١ يف ررح": "حرر في ١٥ رمضان",
    },
    "l017_r": {
        "ةنس كرابملا ًاضمر ٨١ يف ررح": "حرر في ١٨ رمضان المبارك سنة ١٢١٦",
        "٦١٢١": "",
        "دحل نوكيب ناكنا ودوخ ٣٢ لاير رعس مكتفرع ام لتم": "متل ما عرفتكم سعر ريال ٢٣ خودو انكان بيكون لحد",
    },
    "l029_r": {
        "ةنس نابعش ٤٢ يف ررح ىعدلاو": "والدعى حرر في ٢٤ شعبان سنة ١٢١٧",
        "٧١٢١": "",
        "دمحا ىلع ٠١ ـع يدادغب فحل دوخ لفق رضحيب ناك نا": "ان كان بيحضر قفل خود لحف بغدادي ع ١٠ على احمد",
        "كبلاط هام هزاع هال ول شرغ ٥٣ هـ يف": "في هـ ٣٥ غرش لو لاه عازه ماه طالبك",
    },
    "l037_r": {
        "٩٢ يف ررحم ليلدلا تبحص يذلا مكبوتكم زيزع": "عزيز مكتوبكم الذي صحبت الدليل محرر في ٢٩",
        "اهيخا بساحي يلخ ٢٣ ـ ينم دوخام هاروك": "مزكوراه ماخود مني ٣٢ خلي يحاسب اخيها",
        "٠٥ ـ نيسمخ مهل تعفد هلق هربج لازغ دمحما": "امحمد غزال جبره قله دفعت لهم خمسين ٥٠",
    },
    "l050_r": {
        "٩١٢١": "",
        "مرحم ٥١ يف": "حرر في ١٥ محرم ١٢١٩",
    },
}

# (page_id, plate_pdf_page, edition_letter, shelfmark, witness_date, date_note, layout, tr_pages, start_re, end_re, png_sha256)
DRAW = (
    ("l006_r", 176, "6", "Ms. orient. A 2837, no. 2", "1801-03-26", "11.11.1215 = 26.3.1801", "two-column",
     (179, 180), r"\nrecto\s*\n", r"\nLetter 7\b|\nTranslation\b|\Z",
     "3aeb3c719f8371c46551cb4ed02bbb22d775adeb2057ea19d6ec679337f548e4"),
    ("l016_r", 204, "16", "Ms. orient. A 2840, no. 3", "ca. 1801", "15 Ramadan (undated year)", "two-column",
     (207, 209), r"\nRecto\s*\n", r"\nLetter 17\b|\nTranslation\b|\Z",
     "16ce5e79bc206633e84fada9c5be12b5314e5e0fef67a43576dd2d12cc873c68"),
    ("l017_r", 212, "17", "Ms. orient. A 2837, no. 57", "1802-01-22", "18.9.1216 = 22.1.1802", "two-column",
     (214, 216), r"\nتعالى\s*\n\s*حفظه الله امين", r"\nLetter 18\b|\nTranslation\b|\Z",
     "ed26ed39d1fb115192da9e047eb11f4cfabffb705a5de06e8764f4ae491c4173"),
    ("l029_r", 240, "29", "Ms. orient. A 2837, no. 66", "1802-12-18", "24.8.1217 = 18.12.1802", "two-column",
     (242, 244), r"\nRecto\s*\n", r"\nLetter 30\b|\nTranslation\b|\Z",
     "99753cdad5ca5a47717e2dae036c75dd1f9429ba66ddbe4f736d9aaf84aad700"),
    ("l037_r", 266, "37", "Ms. orient. A 2837, no. 71", "1803-02-04", "11.10.1217 = 4.2.1803", "two-column",
     (269, 270), r"\nRecto\s*\n", r"\nLetter 38\b|\nTranslation\b|\Z",
     "f8fa1cb49ed63f5d1154616a2adc1fd50ef27dfda476af292f12055b588ad957"),
    ("l050_r", 303, "50", "Ms. orient. A 2837, no. 19", "1804-04-26", "15.1.1219 = 26.4.1804", "single-column",
     (305, 306), r"\nRecto\s*\n", r"\nLetter 51\b|\nTranslation\b|\Z",
     "adfd4c440ec1f5a41ccfe89be90591ba6095498cb90a369f4810db3abb0c187d"),
    ("l177_r", 340, "177", "Ms. orient. A 2837, no. 59", "before 1802-12-09", "New Year, before 13.8.1217 (printed as fig. 28a under Letter 59)", "single-column",
     (611, 612), r"\nRecto\s*\n", r"\nLetter 178\b|\nTranslation\b|\Z",
     "f097aea7164a50a6c7c2da821ffafaaf1f84d2fd19d57d3e51314b21add40197"),
    ("l067_r", 360, "67", "Ms. orient. A 2838, no. 300", "1804-08-18", "11.5.1219 = 18.8.1804", "single-column",
     (362, 363), r"\nRecto\s*\n", r"\nLetter 68\b|\nTranslation\b|\Z",
     "3a7e12f14f31e6e72902bbdbc59b34b3f430843d6ac7a0c0814ead23e9e0173d"),
    ("l084_r", 403, "84", "Ms. orient. A 2838, no. 298", "ca. 1804", "eve of Feast of St. John", "single-column+margin",
     (405, 406), r"\nRecto\s*\n", r"\nLetter 85\b|\nTranslation\b|\Z",
     "9ab71a3f08d4341b853551bf87bdf9ec7c980fad33d54bb2c3b824c5c6903d24"),
    ("l181_r", 628, "181", "Ms. orient. A 2837, no. 61", "before 1802-12-09", "1 Ramadan, before 13.8.1217", "single-column+margin",
     (630, 632), r"\nRecto\s*\n", r"\nLetter 182\b|\nTranslation\b|\Z",
     "b82b2dc880f3c04cb018a05a970c84faec6dcc99edac26360d4682cbb6999cbc"),
)


def clean_line(s: str) -> str:
    s = unicodedata.normalize("NFC", s).translate(BIDI_CTRL)
    s = s.replace("\u00a0", " ").replace("\u202f", " ").replace("\u0640", "")
    s = s.replace("]كذا[", "").replace("[كذا]", "")
    s = re.sub(r"\]\.+\[|\[\.+\]", "…", s)
    s = re.sub(r"\)\s*…\s*\(|\(\s*…\s*\)", "…", s)
    s = s.replace("[", "").replace("]", "").replace("⟨", "").replace("⟩", "")
    s = s.replace("(", "").replace(")", "")
    s = re.sub(r"([؀-ۿ])([0-9]{1,3})(?=[؀-ۿ\s]|$)", r"\1 ", s)
    s = re.sub(r"(?:^|\s)[0-9]{1,3}(?=[؀-ۿ])", " ", s)
    s = " ".join(s.split()).strip()
    return s


def extract_plate_jpeg(pdf_path: Path, plate_page: int, work_dir: Path, expected_png_prefix: str) -> tuple[bytes, str]:
    stem = work_dir / f"p{plate_page}"
    subprocess.run(
        ["pdfimages", "-f", str(plate_page), "-l", str(plate_page), "-png", str(pdf_path), str(stem)],
        check=True,
    )
    png_path = Path(f"{stem}-000.png")
    png_bytes = png_path.read_bytes()
    actual_sha = sha256(png_bytes).hexdigest()
    if not actual_sha.startswith(expected_png_prefix):
        raise ValueError(f"p{plate_page}: png sha256 {actual_sha} != {expected_png_prefix}")
    with Image.open(BytesIO(png_bytes)) as im:
        im.load()
        rgb = im.convert("RGB")
        buf = BytesIO()
        rgb.save(buf, format="JPEG", quality=95, optimize=True)
        return buf.getvalue(), actual_sha


def extract_truth(pdf_path: Path, page_id: str, tr_pages: tuple[int, int], start_re: str, end_re: str) -> str:
    raw = "\n".join(
        subprocess.check_output(
            ["mutool", "draw", "-F", "text", "-o", "-", str(pdf_path), str(p)],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        for p in range(tr_pages[0], tr_pages[1] + 1)
    )
    m = re.search(start_re, raw, re.S)
    if not m:
        raise RuntimeError(f"{page_id}: transcription start marker not found")
    rest = raw[m.end():]
    me = re.search(end_re, rest, re.S)
    sub = rest[:me.start()] if me else rest
    fixes = MANUAL_FIX.get(page_id, {})
    lines: list[str] = []
    for raw_ln in sub.splitlines():
        s = raw_ln.strip()
        if not s or s.startswith("A necklace of pearls"):
            continue
        if not any("\u0600" <= c <= "\u06ff" for c in s):
            continue
        if s in fixes:
            s = fixes[s]
            if not s:
                continue
        c = clean_line(s)
        if not c or c == "…":
            continue
        if re.search(r"[0-9A-Za-z]", c):
            raise ValueError(f"{page_id}: residual ASCII in line: {c!r}")
        lines.append(c)
    if not lines:
        raise ValueError(f"{page_id}: no Arabic lines extracted")
    return "\n".join(lines)


def stage(pdf_path: Path, out_dir: Path, work_dir: Path, stratum: str = "N252") -> None:
    pdf_sha = sha256(pdf_path.read_bytes()).hexdigest()
    if pdf_sha != PDF_SHA256:
        raise ValueError(f"PDF sha256 {pdf_sha} != pinned {PDF_SHA256}")
    work_dir.mkdir(parents=True, exist_ok=True)
    pages: list[ext.StagedPage] = []
    for page_id, plate_p, lnum, shelf, wdate, dnote, layout, tr_pages, s_re, e_re, png_sha in DRAW:
        jpeg_bytes, actual_png_sha = extract_plate_jpeg(pdf_path, plate_p, work_dir, png_sha)
        truth = extract_truth(pdf_path, page_id, tr_pages, s_re, e_re)
        pages.append(
            ext.StagedPage(
                page_id=page_id,
                image=jpeg_bytes,
                truth=truth,
                fields={
                    "work_url": WORK_URL,
                    "item_url": f"{WORK_URL}#letter-{lnum}",
                    "image_source_sha256": actual_png_sha,
                    "image_credit": "Forschungsbibliothek Schloss Friedenstein Gotha / Brill (private benchmark pack)",
                    "reference_file_sha256": pdf_sha,
                    "reference_edition": EDITION_REF,
                    "witness_date": wdate,
                    "date_source": f"Liebrenz (2022), Letter {lnum}: {dnote}",
                    "shelfmark": shelf,
                    "edition_letter": lnum,
                    "plate_pdf_page": plate_p,
                    "layout": layout,
                },
            )
        )

    ext.stage_stratum(
        out_dir,
        pages,
        min_pages=10,
        fields={
            "stratum": stratum,
            "source": "brill_arab_traders_gotha",
            "collection": "Arab Traders in Their Own Words (Gotha Ms. orient. A 2837, A 2838, A 2840)",
            "kind": "early nineteenth-century Levantine Arabic handwritten merchant letters",
            "language": "Arabic",
            "era": "early nineteenth century (ca. 1801–1804)",
            "script": "Arab",
            "publication_country": "Ottoman Empire (Levant / Egypt)",
            "licence": "All rights reserved — Brill e-book via Stanford subscription (private benchmark pack)",
            "licence_permits_images": False,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--stratum", default="N252")
    args = parser.parse_args()
    stage(args.pdf, args.out, args.work, args.stratum)


if __name__ == "__main__":
    main()
