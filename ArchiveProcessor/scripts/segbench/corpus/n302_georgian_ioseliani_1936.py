#!/usr/bin/env python3
"""Deterministic builder for N302 — Platon Ioseliani, *Cxovreba Giorgi Mecametisa* (1936).

Slices 12 clean, footnote-free, illustration-free, pure Georgian Mkhedruli printed book pages
(printed pp. 24, 25, 26, 27, 28, 36, 37, 39, 40, 41, 44, 45; PDF pp. 64, 65, 66, 67, 68, 76, 77,
79, 80, 81, 84, 85; exact offset PDF = printed + 40) from:
  - Public-domain / NPLG Iverieli scan: `dspace.nplg.gov.ge/bitstream/1234/65059/1/Cxovreba_Giorgi_Mecametisa.pdf`
    (Platon Ioseliani, *ცხოვრება გიორგი მეცამეტისა*, ed. Akaki Gatserelia, Tbilisi, 1936;
     361 pages, zero embedded text layer; native 300 DPI embedded RGB JPEGs 762x1201 px
     extracted losslessly via `pdfimages -j` with zero resampling;
     PDF SHA-256 c1537941c26faaaf8d588f1614a99b929a090395fa133134682341f015376ec4)
  - Independent human transcription: Georgian Wikisource (`ka.wikisource.org`),
    `პლატონ იოსელიანი - "ცხოვრება მეფის გიორგის მეათცამეტისა"`
    (revid 74958, timestamp 2025-02-12T10:20:37Z; human-entered from 2012-07-06 by user `Giako`).

Ground-truth convention per page:
  - Page numbers printed at the bottom corner ("24", "25", ...) and NPLG watermark excluded.
  - Wiki markup stripped deterministically: `<ref>...</ref>` (modern editor notes not in the 1936
    book), `<references/>`, `[url label]` -> `label`, `[[target|label]]` -> `label`, bold/italic
    quotes, horizontal rules.
  - Section headers `==N==` mapped to their printed Roman numeral (`XIV`..`XXIX`) on their own line.
  - Transcriber ASCII underscore `_` used in place of em-dash normalized to `—` matching the printed
    1936 typography.
  - NFC Unicode normalized.
  - Kept conservatively at Tier 2 (`external-human-unreviewed`): a few minor transcriber slips
    relative to the 1936 print (e.g., `საუკთესოჲსა საჭლმისა` on p. 25, `მქადაგებელთაგან` on p. 39,
    `ამასვე` on p. 44, and `ქართველთა` vs print notes) are preserved untouched rather than silently
    edited against the scan so GT remains independent human text.
  - Fills Tier 1.b slot `ka-type-mkhedruli` (1880-1940 Georgian Mkhedruli printed book).
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-5-ka_NoBackup"
PDF_PATH = SCRATCH / "Cxovreba_Giorgi_Mecametisa_1936.pdf"
WIKI_PATH = SCRATCH / "ioseliani_ka_wikisource.wiki"
PACK_DIR = SCRATCH / "pack" / "N302"
PDF_OFFSET = 40

ARABIC_TO_ROMAN = {
    "14": "XIV",
    "15": "XV",
    "16": "XVI",
    "20": "XX",
    "21": "XXI",
    "22": "XXII",
    "23": "XXIII",
    "24": "XXIV",
    "25": "XXV",
    "27": "XXVII",
    "28": "XXVIII",
    "29": "XXIX",
}

# (printed_page, start_anchor, end_anchor_inclusive)
# Every anchor is verified against both the 1936 native JPEG scan and cleaned revid 74958 text.
PAGE_SLICES: list[tuple[int, str, str]] = [
    (
        24,
        "ლება მისი, მწერლობა და მწიგნობრობა",
        "ძველისა და ახლისა, პირველ მეფეს მიერთ-",
    ),
    (
        25,
        "მეოდა კერძი და რადგანაც",
        "ზაფხულისა თთვეთა. აქა ჰქონდა სა-",
    ),
    (
        26,
        "დგურად გურამიშვილის ზაალის",
        "პარაკლისისა გარდახდითა. დღესა",
    ),
    (
        27,
        "ამას იყო დიდი პატიჟობა",
        "გასცა ქარვისა და მარჯ-",
    ),
    (
        28,
        "ნისა კრიანესული",
        "მანვე მეფისა ასულმან ნინა.",
    ),
    (
        36,
        "სა გრძნობასა ლექსითა:",
        "შევუდგეთ მცნებათა ამათ და გვეკმავება“. — ესე ვითა-",
    ),
    (
        37,
        "რი მისი ჰაზრი იყო",
        "მშვენიერ ნაქსოვისა ფარჩებითა გა-",
    ),
    (
        39,
        "==22==\n",
        "საშინელსა მას მეორედ",
    ),
    (
        40,
        "მოსვლასა ქრისტესა",
        "დიდად სუსტი მტერია ქრის-",
    ),
    (
        41,
        "ტესი.",
        "აქა მწუხარენი, ვითარცა",
    ),
    (
        44,
        "==27==\n",
        "მეფემან სცნო ესე",
    ),
    (
        45,
        "და იწყინა, გარნა არ იყო",
        "სადაცა უმასპინძლეს მას",
    ),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_wiki(raw: str) -> str:
    s = re.sub(r"<ref(?:\s+[^>/]*)?>.*?</ref>", "", raw, flags=re.S)
    s = re.sub(r"<ref(?:\s+[^>]*)?/>", "", s)
    s = re.sub(r"<references\s*/>", "", s)
    s = re.sub(r"\[https?://\S+\s+([^\]]+)\]", r"\1", s)
    s = re.sub(r"\[\[[^\]|]*\|([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("'''", "").replace("''", "")
    s = re.sub(r"-{4,}", "", s)
    # Normalize transcriber ASCII underscore em-dash markers to printed em-dash.
    s = re.sub(r"(?<=[\s„“\.])_(?=[\s])", "—", s)
    s = re.sub(r"(?<=[\s])_(?=[\s„“])", "—", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return unicodedata.normalize("NFC", s)


def format_section_headers(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        num = m.group(1)
        return ARABIC_TO_ROMAN.get(num, num)

    return re.sub(r"^==\s*(\d+)\s*==\s*$", repl, text, flags=re.M)


def extract_page(cleaned: str, printed_page: int, start_anchor: str, end_anchor: str) -> str:
    s_key = start_anchor.rstrip("-")
    e_key = end_anchor.rstrip("-")
    # Search in body after intro metadata (offset 30000 skips frontmatter and TOC).
    i1 = cleaned.find(s_key, 30000)
    if i1 == -1:
        raise ValueError(f"p{printed_page}: start anchor not found: {s_key!r}")
    i2 = cleaned.find(e_key, i1)
    if i2 == -1:
        raise ValueError(f"p{printed_page}: end anchor not found: {e_key!r}")
    body = cleaned[i1 : i2 + len(e_key)]
    body = format_section_headers(body)
    lines = []
    for ln in body.splitlines():
        ln = " ".join(ln.split())
        if ln:
            lines.append(ln)
    return unicodedata.normalize("NFC", "\n".join(lines)) + "\n"


def extract_native_jpeg(pdf_page: int, out_jpg: Path) -> tuple[int, int]:
    tmp_prefix = out_jpg.with_suffix("")
    subprocess.run(
        ["pdfimages", "-j", "-f", str(pdf_page), "-l", str(pdf_page), str(PDF_PATH), str(tmp_prefix)],
        check=True,
    )
    matches = sorted(out_jpg.parent.glob(f"{tmp_prefix.name}-*.jpg"))
    assert len(matches) == 1, f"Expected 1 JPEG on PDF p.{pdf_page}, got {matches}"
    if out_jpg.exists():
        out_jpg.unlink()
    matches[0].rename(out_jpg)
    with Image.open(out_jpg) as im:
        return im.size


def main() -> None:
    assert PDF_PATH.exists(), f"Missing PDF: {PDF_PATH}"
    assert WIKI_PATH.exists(), f"Missing wikitext: {WIKI_PATH}"

    img_dir = PACK_DIR / "images"
    out_gt = PACK_DIR / "gt"
    img_dir.mkdir(parents=True, exist_ok=True)
    out_gt.mkdir(parents=True, exist_ok=True)

    cleaned = clean_wiki(WIKI_PATH.read_text(encoding="utf-8"))
    pdf_sha = sha256_file(PDF_PATH)
    wiki_sha = sha256_file(WIKI_PATH)

    manifest_rows: list[dict] = []
    digest_h = hashlib.sha256()
    total_chars = 0
    total_archaic = 0
    archaic_set = set("ჱჲჳჴჵჶ")

    for printed_page, start_a, end_a in PAGE_SLICES:
        page_id = f"p{printed_page:02d}"
        pdf_page = printed_page + PDF_OFFSET
        text = extract_page(cleaned, printed_page, start_a, end_a)

        gt_path = out_gt / f"{page_id}.txt"
        gt_path.write_text(text, encoding="utf-8")

        img_path = img_dir / f"{page_id}.jpg"
        w, h = extract_native_jpeg(pdf_page, img_path)

        img_sha = sha256_file(img_path)
        gt_sha = sha256_file(gt_path)
        archaic_cnt = sum(1 for ch in text if ch in archaic_set)
        total_chars += len(text)
        total_archaic += archaic_cnt
        digest_h.update(f"{page_id}:{img_sha}:{gt_sha}\n".encode("utf-8"))

        manifest_rows.append(
            {
                "stratum": "N302",
                "page_id": page_id,
                "printed_page": printed_page,
                "pdf_page": pdf_page,
                "image": f"images/{page_id}.jpg",
                "image_sha256": img_sha,
                "width": w,
                "height": h,
                "gt": f"gt/{page_id}.txt",
                "gt_sha256": gt_sha,
                "chars": len(text),
                "archaic_geor_chars": archaic_cnt,
                "source_id": "nplg-dspace-1234-65059-1936",
                "source_pdf_sha256": pdf_sha,
                "gt_source": "ka.wikisource:revid:74958",
                "gt_source_sha256": wiki_sha,
                "publish_image": False,
            }
        )

    draw_digest = digest_h.hexdigest()
    (PACK_DIR / "manifest.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in manifest_rows),
        encoding="utf-8",
    )

    pack_meta = {
        "stratum": "N302",
        "title": "Cxovreba Giorgi Mecametisa (Platon Ioseliani, ed. Akaki Gatserelia, Tbilisi, 1936)",
        "language": "Georgian (ISO 639-3: kat / ka)",
        "script": "Georgian Mkhedruli (Geor; 1936 Tbilisi printed book preserving 19c orthography)",
        "pages": len(manifest_rows),
        "printed_pages": "24-28, 36-37, 39-41, 44-45",
        "pdf_pages": "64-68, 76-77, 79-81, 84-85",
        "total_chars": total_chars,
        "total_archaic_geor_chars": total_archaic,
        "draw_digest": draw_digest,
        "source_pdf": "Cxovreba_Giorgi_Mecametisa_1936.pdf",
        "source_pdf_url": "https://dspace.nplg.gov.ge/bitstream/1234/65059/1/Cxovreba_Giorgi_Mecametisa.pdf",
        "source_pdf_sha256": pdf_sha,
        "gt_source": "ioseliani_ka_wikisource.wiki",
        "gt_source_url": "https://ka.wikisource.org/w/index.php?oldid=74958",
        "gt_source_sha256": wiki_sha,
        "license": "1936 Georgian printed edition (NPLG Iverieli digital library); ka.wikisource.org CC BY-SA 4.0",
        "publish_image": False,
    }
    (PACK_DIR / "pack_meta.json").write_text(
        json.dumps(pack_meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(
        f"Staged N302: {len(manifest_rows)} pages, {total_chars} chars, "
        f"{total_archaic} archaic chars, draw_digest={draw_digest}"
    )


if __name__ == "__main__":
    main()
