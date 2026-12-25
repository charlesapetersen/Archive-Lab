#!/usr/bin/env python3
"""Stage 12 Roman & Byzantine Greek documentary papyrus plates from P. L. Bat. 37 (N350).

Track: `tier4:t1-t2-handwriting-3x` (Tier 4, Greek, `Grek`, handwriting, 2nd-7th c. CE).
Clickthrough lead: `cat3-brill-egypt-papyri-ostraca` (downloaded via Stanford EZproxy).

Source:
  - Joanne Vera Stolk & Guus A.J.C. van Loon (eds.), *Text Editions of (Abnormal)
    Hieratic, Demotic, Greek, Latin and Coptic Papyri and Ostraca: Festschrift in
    Honour of Francisca A.J. Hoogendijk (Papyrologica Lugduno-Batava 37)*,
    Leiden / Boston: Brill, 2021. ISBN 978-90-04-43900-9 (e-book).
  - Source PDF SHA-256:
    `a2367546740b22905b6df20258fc934c9d2e1e8718d1760a1eec25a19ae60f11`
  - Private local benchmark evaluation only (`publish_image: false`,
    `licence_permits_images: false`). Brill copyright applies.

Selected plates (12 distinct Greek documentary papyri across 6 collections):
  - p01: Text 26 (PDF p.141) — GWU G. 512, resale of enslaved woman, 138 CE
  - p02: Text 27 (PDF p.152) — P. Fay. inv. 346 recto, list of ousiai, Euhemeria, 2nd c. CE
  - p03: Text 28 (PDF p.158) — Report about a reservoir, Soknopaiou Nesos, 2nd/3rd c. CE
  - p04: Text 29 (PDF p.162) — P. Vindob. G 27698 verso, letter to Pekysis, 2nd/3rd c. CE
  - p05: Text 32 (PDF p.174) — P. Brit. Lib. 3057 recto, land register (3 cols), 3rd c. CE
  - p06: Text 36 (PDF p.192) — P. CtYBR inv. 1243 qua. recto, official deposition, early 5th c. CE
  - p07: Text 37 (PDF p.197) — P. Vindob. G 2142 (Stud.Pal. XX 143), receipt of sale, Hermopolis, 6th c. CE
  - p08: Text 38 (PDF p.200) — P. Vindob. G 4 recto (SB VI 9598), sale document, Hermopolis, 6th c. CE
  - p09: Text 39 (PDF p.211) — P. Vindob. G 26593 recto, loan contract, 6th c. CE
  - p10: Text 40 (PDF p.217) — P. Marshall Univ. recto, tax payment ledger (3 cols), 6th/7th c. CE
  - p11: Text 41 (PDF p.222) — P. Vindob. G 26586 recto, lease contract, 6th c. CE
  - p12: Text 42 (PDF p.227) — P. Giss. inv. 269 recto, protocol aperitionis testamenti, Alexandria, 6th c. CE

GT normalization policy (visible-only diplomatic Greek Unicode):
  - Extract edition lines from the exact PDF transcription pages via `pdftotext -layout`.
  - Strip editorial English translations (right-hand column separated by >= 4 spaces),
    line numbers, hand labels (`(H. 2)`, `(2. m.)`), apparatus criticus lines,
    and editorial metadata (`vac.`, `vacat`, `→`, `↓`, `ca. N`).
  - Strip editorial restorations in square brackets `[...]` (not visible on the papyrus).
  - Strip scribal-omission angle brackets `⟨...⟩` (omitted by scribe, not inked).
  - Strip parenthesized resolutions `(...)` while keeping the inked stem before `(`.
  - Unwrap scribal superfluity braces `{...}` (letters were inked on the papyrus).
  - Strip erased spans `⟦...⟧`.
  - Map the P. L. Bat. 37 half-solidus glyph `U+E627` to `½`, and `d` fractional
    notation in P. Marshall Univ. (Text 40) to `¼`; strip combining underdots
    (`U+0323`), soft hyphens, and replacement characters; assert zero PUA chars.
  - Normalize NFC and collapse multiple spaces per line.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

STRATUM = "N350"
SOURCE = "brill-plbat37-greek-papyri"
DEFAULT_PDF = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/cat3-brill-egypt-papyri-ostraca/9789004439009-58703.pdf"
DEFAULT_OUT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n350-stage"
EXPECTED_PDF_SHA256 = "a2367546740b22905b6df20258fc934c9d2e1e8718d1760a1eec25a19ae60f11"

LICENCE = (
    "Copyright 2021 by Joanne Vera Stolk and Guus A.J.C. van Loon; published by "
    "Koninklijke Brill NV, Leiden (P. L. Bat. 37, ISBN 978-90-04-43900-9). "
    "Images reproduced by permission of the respective holding libraries "
    "(GWU, EES/BL, ÖNB Vienna, Yale Beinecke, Marshall Univ., UB Giessen). "
    "Private local benchmark evaluation only (publish_image=false, licence_permits_images=false)."
)

# (page_id, slug, text_no, img_pdf_page, img_index, tx_pdf_pages, ms_label, date_label, doc_type, origin, format_tag)
PAGES: list[tuple[str, str, int, int, int, tuple[int, ...], str, str, str, str, str]] = [
    (
        "p01_t26_gwu_g512",
        "gwu_g512_slave_resale",
        26, 141, 0, (141,),
        "GWU G. 512",
        "138 CE",
        "Resale of an enslaved woman (documentary papyrus)",
        "Soknopaiou Nesos, Fayum",
        "contract",
    ),
    (
        "p02_t27_pfay346r",
        "pfay_346r_ousiai_list",
        27, 152, 0, (151,),
        "P. Fay. inv. 346 recto",
        "2nd c. CE",
        "List of ousiai (estates) from Euhemeria",
        "Euhemeria, Fayum",
        "list",
    ),
    (
        "p03_t28_reservoir",
        "soknopaiou_reservoir_report",
        28, 158, 0, (157, 158),
        "P. Vindob. G 27698 recto",
        "2nd/3rd c. CE",
        "Report about a reservoir",
        "Soknopaiou Nesos, Fayum",
        "report",
    ),
    (
        "p04_t29_pvindob27698v",
        "pvindob_27698v_letter_pekysis",
        29, 162, 0, (161,),
        "P. Vindob. G 27698 verso",
        "2nd/3rd c. CE",
        "Letter to Pekysis",
        "Soknopaiou Nesos, Fayum",
        "letter",
    ),
    (
        "p05_t32_pbl3057r",
        "pbl_3057r_land_register",
        32, 174, 0, (175,),
        "P. Brit. Lib. 3057 recto",
        "3rd c. CE",
        "Land register (3 columns)",
        "Oxyrhynchus / Egypt",
        "register",
    ),
    (
        "p06_t36_pctybr1243",
        "pctybr_1243_deposition",
        36, 192, 0, (193,),
        "P. CtYBR inv. 1243 qua. recto",
        "early 5th c. CE",
        "Official deposition",
        "Egypt",
        "deposition",
    ),
    (
        "p07_t37_pvindob_g2142",
        "pvindob_g2142_sale_receipt",
        37, 197, 0, (197,),
        "P. Vindob. G 2142 (Stud.Pal. XX 143)",
        "6th c. CE",
        "Receipt of sale of former temple property",
        "Hermopolis",
        "receipt",
    ),
    (
        "p08_t38_pvindob_g4r",
        "pvindob_g4r_sale_doc",
        38, 200, 0, (200,),
        "P. Vindob. G 4 recto (SB VI 9598)",
        "6th c. CE",
        "Document about sale of former temple property",
        "Hermopolis",
        "contract",
    ),
    (
        "p09_t39_pvindob26593r",
        "pvindob_26593r_loan",
        39, 211, 0, (210,),
        "P. Vindob. G 26593 recto",
        "6th c. CE",
        "Fragment of a loan contract",
        "Egypt",
        "contract",
    ),
    (
        "p10_t40_pmarshall_r",
        "pmarshall_tax_ledger",
        40, 217, 0, (214, 215, 216),
        "P. Marshall University recto",
        "6th/7th c. CE",
        "List of tax payments (3-column ledger)",
        "Egypt",
        "ledger",
    ),
    (
        "p11_t41_pvindob26586r",
        "pvindob_26586r_lease",
        41, 222, 0, (222,),
        "P. Vindob. G 26586 recto",
        "6th c. CE",
        "Lease contract subscribed by Elias son of Paulos",
        "Egypt",
        "contract",
    ),
    (
        "p12_t42_pgiss269r",
        "pgiss_269r_protocol",
        42, 227, 7, (227,),
        "P. Giss. inv. 269 recto",
        "6th c. CE",
        "Protocol aperitionis testamenti",
        "Alexandria",
        "protocol",
    ),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_greek(ch: str) -> bool:
    o = ord(ch)
    return (0x0370 <= o <= 0x03FF) or (0x1F00 <= o <= 0x1FFF)


def count_greek(s: str) -> int:
    return sum(1 for c in s if is_greek(c))


def strip_balanced(text: str, open_ch: str, close_ch: str, keep_inner: bool = False, replace_with: str = " ") -> str:
    out: list[str] = []
    depth = 0
    for ch in text:
        if ch == open_ch:
            if depth == 0 and not keep_inner and replace_with:
                out.append(replace_with)
            depth += 1
            continue
        if ch == close_ch and depth > 0:
            depth -= 1
            continue
        if depth == 0 or keep_inner:
            out.append(ch)
    return "".join(out)


def clean_leiden_line(raw: str, is_marshall_ledger: bool = False) -> str:
    # Remove right-hand English translation column when present (separated by >= 3 spaces or ellipsis)
    parts = re.split(r"\s{3,}", raw.strip())
    if is_marshall_ledger and len(parts) >= 2:
        kept = []
        for seg in parts:
            if count_greek(seg) == 0 and re.search(r"[A-Za-z]{2,}", seg) and not seg.strip().startswith("νο("):
                break
            kept.append(seg)
        s = " ".join(kept)
    else:
        kept = []
        for seg in parts:
            if count_greek(seg) == 0 and re.search(r"[A-Za-z]{2,}", seg):
                break
            if re.search(r"^(?:…|\.\.\.)\s+[A-Za-z]", seg):
                break
            kept.append(seg)
        s = " ".join(kept)
    # Strip trailing English translation fragment after '…'
    s = re.split(r"\s+…\s+[A-Za-z]", s)[0]

    # Stop/skip apparatus, header, or prose lines unconditionally
    if re.search(r"\bpap\.|\bcorr\.|\bl\.\s|\bCol\.\s*(?:i|ii|iii)|\bVo\b|\bIntroduction\b|\bTranslation\b|\bCommentary\b|\bcf\.\s|\bsb\s+[ivxlcdm]+\b|\bP\.\s+[A-Z]", s, re.IGNORECASE):
        return ""
    if re.search(r"\bex\s+[\u0370-\u03ff\u1f00-\u1fff]", s):
        return ""
    # Skip lines that are mostly Latin prose
    latin_cnt = sum(1 for c in s if "A" <= c <= "Z" or "a" <= c <= "z")
    grk_cnt = count_greek(s)
    if latin_cnt > grk_cnt and not is_marshall_ledger:
        return ""
    if grk_cnt == 0:
        return ""

    # Replace P. L. Bat. 37 half-solidus symbol U+E627 with ½ before stripping PUA
    s = s.replace("\ue627", "½")
    # Fix OCR/font Latin homoglyphs in Greek papyri (e.g. 'd' = 1/4 solidus, Latin 'A' in 'Aπ')
    s = re.sub(r"d(?=´|\s|$)", "¼", s)
    s = re.sub(r"(?<=\s)d(?=\s|$)", "¼", s)
    if is_marshall_ledger:
        s = s.replace("Aπ", "Απ")

    # Remove line numbers at start of line
    s = re.sub(r"^\s*[→↓\+\s]*\d{1,3}(?:[–-]\d{1,3})?\s+", "", s)
    # Remove hand indicators like (H. 2), (2. m.), (H. 3?)
    s = re.sub(r"\(\s*(?:H\.\s*\d+\??|\d+\.\s*m\.)\s*\)", " ", s)
    # Remove editorial directional / vacat / marker tokens
    s = s.replace("→", " ").replace("↓", " ").replace("\u00ad", "")
    s = re.sub(r"\bvac(?:at)?\.?\b", " ", s, flags=re.IGNORECASE)
    # Remove erased spans ⟦...⟧
    s = strip_balanced(s, "⟦", "⟧", keep_inner=False, replace_with=" ")
    # Remove restored lacunae [...] (insert space so adjacent inked words never fuse)
    s = strip_balanced(s, "[", "]", keep_inner=False, replace_with=" ")
    # Remove scribal omissions ⟨...⟩
    s = strip_balanced(s, "⟨", "⟩", keep_inner=False, replace_with=" ")
    # Remove editorial parenthesized resolutions (...) (keep inked stem fused to no extra space)
    s = strip_balanced(s, "(", ")", keep_inner=False, replace_with="")
    # Unwrap superfluous inked letters {...}
    s = strip_balanced(s, "{", "}", keep_inner=True)
    # Remove interlinear half-brackets ⸌...⸍ keeping inked text
    s = s.replace("⸌", "").replace("⸍", "")
    # Remove editorial ca. N, dashes, stray brackets, replacement chars, underdots
    s = re.sub(r"\bca\.\s*\d+(?:[–-]\d+)?\??", " ", s)
    s = re.sub(r"[±–—―]+", " ", s)
    s = s.replace("\u0323", "").replace("\ufffd", "")
    s = s.replace("[", "").replace("]", "").replace("(", "").replace(")", "")
    s = s.replace("⟨", "").replace("⟩", "").replace("{", "").replace("}", "")
    s = s.replace("⟦", "").replace("⟧", "")
    # Drop any remaining PUA characters
    s = "".join(c for c in s if not (0xE000 <= ord(c) <= 0xF8FF))
    # Drop isolated dots / question marks / stray editorial punctuation
    s = re.sub(r"(?<!\S)[\.\?,·;:+/]+(?!\S)", " ", s)
    # Fix stray space before combining marks or inside broken accent runs
    s = re.sub(r"\s+", " ", s).strip()
    # Normalize NFC
    s = unicodedata.normalize("NFC", s)
    # Must contain at least 3 Greek letters to be a real papyrus line
    if count_greek(s) < 3:
        return ""
    return s


def extract_transcription_block(pdf_path: Path, tx_pages: tuple[int, ...], text_no: int) -> list[str]:
    is_marshall = (text_no == 40)
    raw_lines: list[str] = []
    for p in tx_pages:
        txt = subprocess.check_output(
            ["pdftotext", "-layout", "-f", str(p), "-l", str(p), str(pdf_path), "-"],
            text=True,
        )
        lines = txt.splitlines()
        in_tx = False
        # For continuation pages of Text 40 (p215, p216), start in transcription
        if is_marshall and p in (215, 216):
            in_tx = True
        if text_no == 32 and p == 175:
            in_tx = True
        if text_no == 28 and p == 158:
            in_tx = True
        for ln in lines:
            stripped = ln.strip()
            if re.search(r"\bTrans(?:cr|kr)iption\b", stripped):
                in_tx = True
                continue
            if not in_tx:
                continue
            # Stop at apparatus / translation / commentary headings
            if re.match(r"^(?:Translation|Übersetzung|Commentary|Kommentar|Notes|Interpretation|Table of|Index)\b", stripped):
                if is_marshall and p == 215:
                    continue
                if text_no in (27, 28, 29, 36):
                    continue
                break
            if re.match(r"^(?:Text \d+|©|\d+\s+[A-Z])", stripped):
                continue
            if re.match(r"^\d+\.\s+(?:l\.|pap\.|corr\.)", stripped):
                if is_marshall and "Col." not in stripped:
                    continue
                if text_no == 36:
                    break
                continue
            # Ignore footnotes separated by long rule or page footer
            if re.match(r"^[–—―]{5,}$", stripped):
                continue
            if re.match(r"^\d+\s+[A-Za-z]+\s+.*,\s*\d{4}\)", stripped):
                continue
            if is_marshall and re.match(r"^Col\.\s*(?:i|ii|iii)\b", stripped, re.IGNORECASE):
                continue
            if text_no == 32 and re.match(r"^Col\.\s*(?:i|ii|iii)\b", stripped, re.IGNORECASE):
                continue
            cleaned = clean_leiden_line(ln, is_marshall_ledger=is_marshall)
            if cleaned:
                raw_lines.append(cleaned)
    return raw_lines


def extract_plate_png(pdf_path: Path, pdf_page: int, img_index: int, out_png: Path, tmp_dir: Path) -> tuple[int, int]:
    prefix = tmp_dir / f"p{pdf_page}"
    subprocess.run(
        ["pdfimages", "-f", str(pdf_page), "-l", str(pdf_page), "-png", str(pdf_path), str(prefix)],
        check=True,
    )
    src = tmp_dir / f"p{pdf_page}-{img_index:03d}.png"
    if not src.exists():
        raise FileNotFoundError(f"Expected extracted image {src} not found")
    im = Image.open(src).convert("L")
    im.save(out_png, format="PNG", optimize=True)
    return im.size


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    pdf_path = args.pdf
    if not pdf_path.exists():
        raise SystemExit(f"Source PDF missing: {pdf_path}")
    got_sha = sha256_file(pdf_path)
    if got_sha != EXPECTED_PDF_SHA256:
        raise SystemExit(f"PDF SHA-256 mismatch: got {got_sha}, expected {EXPECTED_PDF_SHA256}")

    out_dir = args.out
    imgs_dir = out_dir / "images"
    out_text_dir = out_dir / "gt"
    tmp_dir = out_dir / "_tmp"
    for d in (imgs_dir, out_text_dir, tmp_dir):
        d.mkdir(parents=True, exist_ok=True)

    items = []
    total_chars = 0
    total_lines = 0

    for (
        page_id, slug, text_no, img_pdf_page, img_index,
        tx_pdf_pages, ms_label, date_label, doc_type, origin, format_tag,
    ) in PAGES:
        out_img = imgs_dir / f"{page_id}.png"
        out_gt = out_text_dir / f"{page_id}.txt"
        w, h = extract_plate_png(pdf_path, img_pdf_page, img_index, out_img, tmp_dir)
        lines = extract_transcription_block(pdf_path, tx_pdf_pages, text_no)
        text = "\n".join(lines).strip()
        # Integrity assertions
        assert not any(0xE000 <= ord(c) <= 0xF8FF for c in text), f"PUA leaked in {page_id}"
        assert "[" not in text and "]" not in text, f"Brackets leaked in {page_id}"
        assert "(" not in text and ")" not in text, f"Parens leaked in {page_id}"
        assert not re.search(r"[A-Za-z]{2,}", text), f"Latin text leaked in {page_id}: {re.findall(r'[A-Za-z]{2,}', text)}"
        assert len(lines) >= 4, f"Too few lines in {page_id}: {len(lines)}"
        assert count_greek(text) >= 80, f"Too few Greek chars in {page_id}: {count_greek(text)}"

        out_gt.write_text(text + "\n", encoding="utf-8")
        n_chars = len(text)
        n_grk = count_greek(text)
        total_chars += n_chars
        total_lines += len(lines)

        items.append({
            "page_id": page_id,
            "slug": slug,
            "text_no": text_no,
            "pdf_image_page": img_pdf_page,
            "pdf_transcription_pages": list(tx_pdf_pages),
            "ms_label": ms_label,
            "date": date_label,
            "doc_type": doc_type,
            "origin": origin,
            "format_tag": format_tag,
            "image_file": f"images/{page_id}.png",
            "image_sha256": sha256_file(out_img),
            "image_bytes": out_img.stat().st_size,
            "width": w,
            "height": h,
            "gt_file": f"gt/{page_id}.txt",
            "gt_sha256": sha256_file(out_gt),
            "gt_chars": n_chars,
            "gt_greek_chars": n_grk,
            "gt_lines": len(lines),
        })
        print(f"  {page_id:24s} {w:4d}x{h:<4d}  lines={len(lines):2d}  chars={n_chars:4d}  grk={n_grk:4d}  ({ms_label})")

    meta = {
        "stratum": STRATUM,
        "source": SOURCE,
        "source_pdf_sha256": got_sha,
        "licence": LICENCE,
        "publish_image": False,
        "licence_permits_images": False,
        "language": "Ancient Greek (documentary papyri)",
        "script": "Grek",
        "modality": "handwriting",
        "page_count": len(items),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "pages": items,
    }
    meta_path = out_dir / "meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nStaged {len(items)} pages, {total_lines} lines, {total_chars} chars -> {out_dir}")


if __name__ == "__main__":
    main()
