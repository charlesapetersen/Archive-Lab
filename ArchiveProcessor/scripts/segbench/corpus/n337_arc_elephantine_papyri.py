#!/usr/bin/env python3
"""Stage 12 5th-century BCE Elephantine Imperial Aramaic papyrus pages (N337).

Source:
  - James D. Moore, *New Aramaic Papyri from Elephantine in Berlin*
    (Leiden: Brill, 2022; Culture and History of the Ancient Near East, vol. 129),
    doi:10.1163/9789004505568, Open Access CC BY-NC-ND 4.0 (private research copy;
    `publish_image=false`).
  - Cached PDF:
    `~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/t4-brill-elephantine-aramaic/brill-61396-elephantine-aramaic.pdf`
  - Documentary corpus: 4 administrative/personal letters (1.1.1-1.1.4), 1 historical/
    military report referencing Cambyses (2.1.1 P. 23967), 5 account/ration lists
    (2.2.1 Frags. a/b/d/e, 2.2.3 P. 23926), 1 Egyptian-Aramaic name list (2.2.2 P. 23924),
    and 1 emmer memorandum (2.3.1 P. 23928).

Selection & GT policy:
  - 12 crisp, single-sided **Recto** papyrus plates extracted natively via `pdfimages`
    (composite Recto+Verso plates are cropped cleanly to the Recto side only, removing
    blank or opposite-side fragments and excessive white margins).
  - Diplomatic **visible-only** Imperial Aramaic transcriptions verified line-by-line
    from Moore's edition in logical RTL Unicode (Hebrew square codepoints `U+05D0-U+05EA`
    for Aramaic letters + Imperial Aramaic numeral codepoints `U+10858-U+1085D`).
    All editorial apparatus (`[...]`, half-brackets, illegible trace dots, ellipses,
    line numbers, `tad` apparatus, and commentary) is stripped; where Moore prints
    uncertain alternative readings `{A|B}`, the primary reading `A` is retained only
    when physically visible. Non-final medial forms follow Moore's diplomatic convention
    (5c BCE Imperial Aramaic has no final-form distinction).

Requires `Pillow` and `pdfimages`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unicodedata

from PIL import Image

STRATUM = "N337"
SOURCE = "brill-moore-2022-elephantine-papyri"
DEFAULT_PDF = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/t4-brill-elephantine-aramaic"
    / "brill-61396-elephantine-aramaic.pdf"
)
DEFAULT_OUT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n337-stage"

LICENCE = (
    "CC BY-NC-ND 4.0 — James D. Moore, New Aramaic Papyri from Elephantine in Berlin "
    "(Leiden: Brill, 2022; doi:10.1163/9789004505568). "
    "Non-commercial benchmark evaluation use only; publish_image=false."
)

# (page_id, pdf_img_page, crop_box_frac (x0,y0,x1,y1) or None, title, lines)
# Crop fractions isolate the single Recto side on composite Recto+Verso plates.
PAGES: list[tuple[str, int, tuple[float, float, float, float] | None, str, list[str]]] = [
    (
        "p01_1-1-1_P23148_recto",
        45,
        None,
        "1.1.1 Pap. Ber. P. 23148 (+) P. 13445 (Recto, administrative letter)",
        [
            "ירח ירח פקי",
            "אל אחי מ",
            "𐡘𐡘𐡘 פ",
            "𐡜𐡛 חטה 𐡘𐡘 לה",
            "בש משכ 𐡘 ח ר 𐡘 חרש",
            "נע הנ",
            "אמ",
            "תג מ",
            "תצ ח בת 𐡘 ב",
            "לא",
        ],
    ),
    (
        "p02_1-1-2_P23149_recto",
        49,
        (0.0, 0.0, 1.0, 0.50),
        "1.1.2 Pap. Ber. P. 23149 a-c (Recto, community letter)",
        [
            "אורי ויתרה",
            "הושע ואחי ש",
            "אמתא ושא יע",
            "בדמי הירא עמ זי תנ",
            "מנ מדינתא ערבנ חסינ",
        ],
    ),
    (
        "p03_1-1-3_P23150_recto",
        52,
        (0.0, 0.0, 1.0, 0.50),
        "1.1.3 Pap. Ber. P. 23150 (Recto, family letter)",
        [
            "נ ומתנ ת א",
            "בכספ שלמ אחתי תקותיא שלמ",
        ],
    ),
    (
        "p04_1-1-4_P23151_recto",
        54,
        (0.50, 0.0, 1.0, 1.0),
        "1.1.4 Pap. Ber. P. 23151 a-b (Recto, letter)",
        [
            "שי",
            "לי",
            "י פי",
            "דבא זילכ לא",
            "עד תחזה גלכי",
            "לבשכ ולא תהכ",
            "לת פתגמ שלח",
        ],
    ),
    (
        "p05_2-1-1_P23967_recto",
        171,
        None,
        "2.1.1 Pap. Ber. P. 23967 (Recto, historical/military report mentioning Cambyses)",
        [
            "מ בגדת בר",
            "אתו ליב בירתא",
            "בגו חילי אלכ מצרי",
            "שמהת גבריא זי אביתנצר",
            "צ בר פטנתר שמ 𐡘 פיא בר ח",
            "גבריא זי ש התהמ כתיב",
            "גברנ מננ אח ו אסרו בכבלנ",
            "דמ כנבוזי סבל בבלינ חרס",
        ],
    ),
    (
        "p06_2-2-1a_P23923a_recto",
        173,
        None,
        "2.2.1 Pap. Ber. P. 23923 Frag. a (Recto ii', account/list)",
        [
            "בר יור",
            "אנתתה נשנ ר",
            "בלה ברתה ח נשנ רבה",
        ],
    ),
    (
        "p07_2-2-1b_P23923b_recto",
        174,
        None,
        "2.2.1 Pap. Ber. P. 23923 Frag. b (Recto iii', account/list)",
        [
            "ר 𐡘𐡘𐡘 נשנ ר בגו",
            "יור",
            "ת פחפי ה נשנ רבה",
            "מס את",
            "כל נפ 𐡘",
            "יור 𐡘 נשנ רבה",
            "רת חור נשנ רבה",
            "ת",
        ],
    ),
    (
        "p08_2-2-1d_P23923d_recto",
        176,
        None,
        "2.2.1 Pap. Ber. P. 23923 Frag. d (Recto v', account/list)",
        [
            "א",
            "פחנומ בר",
            "תטחרור בר",
            "תתפ ברתה",
            "חור ברה",
            "𐡜𐡜𐡛 תחי ברתה",
        ],
    ),
    (
        "p09_2-2-1e_P23923e_recto",
        177,
        None,
        "2.2.1 Pap. Ber. P. 23923 Frag. e (Recto vi', account/list)",
        [
            "𐡘 חסילנ",
            "𐡛 לחור",
            "𐡘𐡘 שנ רבה",
            "חור ו",
            "נפשא זי בסונ בירח מ",
            "גנכמ בגו",
            "מאספ בנ",
            "לעלימנ",
        ],
    ),
    (
        "p10_2-2-2_P23924_recto",
        189,
        (0.48, 0.0, 1.0, 1.0),
        "2.2.2 Pap. Ber. P. 23924 (Recto, Egyptian-Aramaic name list)",
        [
            "נ בר פסמ",
            "בה בר כב",
            "בר אגז",
            "בר פטח",
            "כ בר אכ",
            "פרע בר",
            "פחר בר",
        ],
    ),
    (
        "p11_2-2-3_P23926_recto",
        191,
        None,
        "2.2.3 Pap. Ber. P. 23926 (Recto col. iii, ration account list)",
        [
            "וזי יהיב פתפ לחילא מדינת",
            "𐡛𐡜𐡜𐡜𐡜 𐡝 𐡘𐡘𐡘 𐡘𐡘𐡘 תשט לפ",
            "למחיר שנת",
            "במכלא א ומנ א",
            "𐡘 𐡘𐡘𐡘 𐡘𐡘𐡘 𐡛𐡜𐡜𐡜𐡜 𐡝 𐡘",
        ],
    ),
    (
        "p12_2-3-1_P23928_recto",
        195,
        (0.50, 0.0, 1.0, 1.0),
        "2.3.1 Pap. Ber. P. 23928 (Recto, emmer memorandum)",
        [
            "דכרנ כנ",
            "ספרא ביד",
            "כנתנ פרס",
            "וליד א",
            "נ א",
        ],
    ),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def trim_white_margin(im: Image.Image, thresh: int = 248, pad: int = 16) -> Image.Image:
    gray = im.convert("L")
    mask = gray.point(lambda p: 255 if p < thresh else 0)
    bbox = mask.getbbox()
    if not bbox:
        return im
    x0, y0, x1, y1 = bbox
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(im.width, x1 + pad)
    y1 = min(im.height, y1 + pad)
    return im.crop((x0, y0, x1, y1))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    if not args.pdf.is_file():
        raise FileNotFoundError(f"PDF not found: {args.pdf}")

    pdf_sha = sha256_file(args.pdf)
    out_pages = args.out / "pages"
    out_pages.mkdir(parents=True, exist_ok=True)
    pairs_path = args.out / "source-pairs.jsonl"

    rows: list[dict] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for page_id, pdf_page, crop_frac, title, lines in PAGES:
            prefix = tmp_dir / page_id
            subprocess.check_call(
                ["pdfimages", "-f", str(pdf_page), "-l", str(pdf_page), "-png", str(args.pdf), str(prefix)]
            )
            extracted = sorted(tmp_dir.glob(f"{page_id}-*.png"))
            if not extracted:
                raise RuntimeError(f"No image extracted from PDF page {pdf_page}")
            im = Image.open(extracted[0]).convert("RGB")
            if crop_frac is not None:
                x0, y0, x1, y1 = crop_frac
                im = im.crop((int(im.width * x0), int(im.height * y0), int(im.width * x1), int(im.height * y1)))
            im = trim_white_margin(im)

            img_name = f"{SOURCE}__{page_id}.png"
            txt_name = f"{SOURCE}__{page_id}.txt"
            img_path = out_pages / img_name
            txt_path = out_pages / txt_name

            im.save(img_path, format="PNG", optimize=True)
            gt_text = unicodedata.normalize("NFC", "\n".join(lines).strip()) + "\n"
            txt_path.write_text(gt_text, encoding="utf-8")

            img_sha = sha256_file(img_path)
            txt_sha = sha256_file(txt_path)
            rows.append(
                {
                    "collection": "Ägyptisches Museum und Papyrussammlung, Berlin (James D. Moore, New Aramaic Papyri from Elephantine in Berlin, Brill 2022).",
                    "contamination": "Verified via pinned CHURRO-DS cbeaba69 audit (metadata, passage, exact image SHA-256, held-out perceptual).",
                    "convention": "Logical RTL Unicode diplomatic visible-only transcription (Hebrew square codepoints U+05D0-U+05EA for 5c BCE Imperial Aramaic letters + Imperial Aramaic numeral codepoints U+10858-U+1085D). Non-final medial forms follow Moore's diplomatic convention. Editorial restorations [...], half-brackets, illegible trace dots, ellipses, line numbers, tad apparatus, and commentary stripped; primary alternative A kept only where visibly supported.",
                    "doc_type": "handwriting",
                    "document_date": "c. 499-400 BCE",
                    "doi_url": "https://doi.org/10.1163/9789004505568",
                    "edition_url": "https://brill.com/display/title/61396",
                    "era": "Achaemenid Egypt (5th century BCE Imperial Aramaic documentary papyri)",
                    "gt_origin": "external-human-unreviewed",
                    "height": im.height,
                    "image": f"pages/{img_name}",
                    "image_sha256": img_sha,
                    "image_url": f"https://brill.com/display/title/61396#pdf-page-{pdf_page}",
                    "item_url": f"https://brill.com/display/title/61396#pdf-page-{pdf_page}",
                    "kind": f"5th c. BCE Elephantine Imperial Aramaic papyrus ({title})",
                    "language": "Imperial Aramaic",
                    "licence": LICENCE,
                    "licence_permits_images": False,
                    "page_id": page_id,
                    "publication_city": "Leiden",
                    "publication_country": "Netherlands",
                    "publish_image": False,
                    "reference_url": f"https://brill.com/display/title/61396#pdf-page-{pdf_page}",
                    "script": "Armi",
                    "source": SOURCE,
                    "source_filename": img_name,
                    "source_page": f"pdf p. {pdf_page}",
                    "source_pdf_sha256": pdf_sha,
                    "source_work": f"Moore 2022, New Aramaic Papyri from Elephantine in Berlin — {title}",
                    "stratum": STRATUM,
                    "tier4_track": "forms-mixed-ephemera",
                    "truth": f"pages/{txt_name}",
                    "truth_chars": len(gt_text.strip()),
                    "truth_lines": len(lines),
                    "truth_sha256": txt_sha,
                    "width": im.width,
                }
            )
            print(f"staged {page_id}: {im.width}x{im.height}, {len(lines)} lines, {len(gt_text.strip())} chars")

    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"DONE: {len(rows)} pages, {sum(r['truth_lines'] for r in rows)} lines, {sum(r['truth_chars'] for r in rows)} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
