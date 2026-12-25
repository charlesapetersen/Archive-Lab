#!/usr/bin/env python3
"""Stage N304: 20th-century Korean Provisional Government handwritten mixed
Hangul-Hanja correspondence, official notices, oaths, and memos (1943-1945).

Source:
  National Memorial of the Korean Provisional Government (NMKPG),
  *Daehanminguk Imsijeongbu Jaryo Chongseo Vol. 2, Book 1: Jo So-ang Sojang
  Daehanminguk Imsijeongbu Jaryo I* (2023; KOGL Type 4 / OPEN04; idnbr=2026000770;
  PDF SHA-256 d0955d9b04ed03682afc06f0b44589222fb96b5d07ca1d0c0cf0ada5340acf3e).

Language:
  Modern Korean in mixed Hangul-Hanja script (ISO 639-3 `kor`, BCP-47 `ko-Hang`,
  coverage slot `ko-hw-20c-modern`). 10 distinct single-leaf original full-color
  pen, fountain-pen, and brush manuscripts (1943-1945) written by multiple hands
  (Cha Ri-seok, Jo Wan-gu, Son Du-hwan, Yi Chung-mo / Yi Chun-gang, Jo So-ang,
  and provisional-government secretariat/committee authors).

Truth:
  Scholarly diplomatic `원문` transcriptions printed alongside the facsimiles
  in the same NMKPG 2023 sourcebook. Kept conservatively at Tier 2
  (`external-human-unreviewed`). Note: the printed edition on p.040 omits the
  handwritten signature line `財務部長 趙琬九` and has minor slips (`作來送處`
  for `作表送交`, `總務課辦理` for `總務科辦理`); these are preserved verbatim
  from the published edition without manual editing.

Mechanical transforms:
  - Extract the native full-color embedded facsimile image from each PDF page via
    `pdfimages -png` (no modern editorial text, borders, or printed captions).
  - For p.056 (2 embedded images: envelope + letter), select `img-001.png` (letter).
  - For p.041 (full spread with blank left page), crop `x=[700, 1722]` to keep
    the complete handwritten oath leaf including `監誓人` and gutter stationery label.
  - Extract the `원문` text block using `pdftotext -bbox-layout`, sorting lines
    deterministically by column bucket (`round(x0 / 200)`) and vertical position
    `y0` so multi-column pages (notably p.069) are never interleaved.
  - Keep text strictly after the standalone `원문` label and drop standalone
    3-digit book folio lines (`070`, `071`, etc.).
  - NFC-normalize, collapse horizontal whitespace, drop empty lines, and assert
    zero leftover `□`, `{`, `}`, `<`, `>`, `[`, `]`, or ASCII Latin characters.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import shutil
import ssl
import subprocess
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

from PIL import Image

STRATUM = "N304"
SOURCE = "nmkpg-jaryo-chongseo-2-1-ko-hw-1943-1945"
EDITION_URL = "https://www.nmkpg.go.kr/archives/archive/data/folderView.do?jobdirSeq=348&jobdirType=JD003"
PDF_URL = "https://www.nmkpg.go.kr/archives/archiveFile/stream.do?idnbr=2026000770"
EXPECTED_PDF_SHA256 = "d0955d9b04ed03682afc06f0b44589222fb96b5d07ca1d0c0cf0ada5340acf3e"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

# (img_pdf_page, img_index, crop_box_or_None, txt_pdf_page, col_bucket_px, doc_no, date, author, title_ko)
PAGES: list[tuple[int, int, tuple[int, int, int, int] | None, int, int, int, str, str, str]] = [
    (37, 0, None, 37, 250, 11, "1943-09-06", "Cha Ri-seok (차리석)", "대한민국 임시정부 각부 행정보고 작성에 관한 건"),
    (39, 0, None, 39, 250, 13, "1943-09-29", "Cha Ri-seok (차리석)", "임시정부 직원 사무보조비 발급에 관한 건"),
    (40, 0, None, 40, 250, 14, "1944-06-12", "Jo Wan-gu (조완구)", "임시정부 각부의 월별 지출표 제출 요구서"),
    (41, 0, (700, 0, 1722, 1209), 41, 250, 15, "1944", "Secretariat (임시정부)", "임시정부 복무 선서문"),
    (56, 1, None, 56, 250, 23, "1944-07-01", "Son Du-hwan (손두환)", "손두환의 외교연구위원 거절문"),
    (62, 0, None, 62, 250, 28, "1944-11-01", "Cha Ri-seok (차리석)", "직원 급여 증가에 관한 건"),
    (68, 0, None, 69, 200, 30, "1945-03-08", "Yi Chung-mo / Yi Chun-gang (이충모)", "이충모가 조소앙에게 보낸 편지"),
    (134, 0, None, 134, 250, 66, "1944-07", "Provisional Government (임시정부)", "임시정부 주미위원회의 조직에 대한 의견서"),
    (147, 0, None, 147, 250, 75, "1944-12-21", "Jo So-ang (조소앙)", "조소앙이 이승만에게 보낸 국내정세 보고"),
    (155, 0, None, 155, 250, 80, "1945", "Jo So-ang (조소앙)", "샌프란시스코 회의 참가와 관련한 메모"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_pdf(dest: pathlib.Path) -> None:
    if dest.exists() and sha256_file(dest) == EXPECTED_PDF_SHA256:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    ctx = ssl.create_default_context()
    req = urllib.request.Request(PDF_URL, headers={"User-Agent": USER_AGENT})
    tmp = dest.with_suffix(".part")
    with urllib.request.urlopen(req, timeout=120, context=ctx) as r, tmp.open("wb") as f:
        shutil.copyfileobj(r, f)
    got = sha256_file(tmp)
    if got != EXPECTED_PDF_SHA256:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"PDF SHA-256 mismatch: expected {EXPECTED_PDF_SHA256}, got {got}")
    tmp.replace(dest)


def extract_leaf_png(
    pdf_path: pathlib.Path,
    img_pdf_page: int,
    img_index: int,
    crop_box: tuple[int, int, int, int] | None,
    out_png: pathlib.Path,
    tmp_dir: pathlib.Path,
) -> tuple[int, int]:
    sub = tmp_dir / f"p{img_pdf_page:03d}"
    sub.mkdir(parents=True, exist_ok=True)
    src_png = sub / f"img-{img_index:03d}.png"
    if not src_png.exists():
        subprocess.run(
            [
                "pdfimages",
                "-png",
                "-f",
                str(img_pdf_page),
                "-l",
                str(img_pdf_page),
                str(pdf_path),
                str(sub / "img"),
            ],
            check=True,
        )
    if not src_png.exists():
        raise FileNotFoundError(f"Expected extracted image {src_png} not found")
    with Image.open(src_png) as im:
        rgb = im.convert("RGB")
        if crop_box is not None:
            rgb = rgb.crop(crop_box)
        rgb.save(out_png, format="PNG")
        return rgb.width, rgb.height


def extract_wonmun_text(pdf_path: pathlib.Path, txt_pdf_page: int, col_bucket_px: int) -> str:
    bbox_xml = subprocess.run(
        [
            "pdftotext",
            "-f",
            str(txt_pdf_page),
            "-l",
            str(txt_pdf_page),
            "-bbox-layout",
            str(pdf_path),
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    bbox_xml = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", bbox_xml)
    root = ET.fromstring(bbox_xml)
    ns = {"x": "http://www.w3.org/1999/xhtml"}

    lines: list[tuple[float, float, str]] = []
    for line_el in root.findall(".//x:line", ns):
        x0 = float(line_el.attrib["xMin"])
        y0 = float(line_el.attrib["yMin"])
        word_els = [w for w in line_el.findall("x:word", ns) if w.text]
        if not word_els:
            continue
        parts: list[str] = []
        for idx, w in enumerate(word_els):
            if idx > 0:
                gap = float(w.attrib["xMin"]) - float(word_els[idx - 1].attrib["xMax"])
                if gap > 0.35:
                    parts.append(" ")
            parts.append(w.text)
        text = "".join(parts).strip()
        if text:
            lines.append((x0, y0, text))

    # Group into columns from left to right using col_bucket_px, then top-to-bottom.
    # For pages where the editorial header sits above 원문 in the same column,
    # discard everything up to and including the first standalone "원문" line.
    # On p.041 / p.056 / p.037 etc., all lines after "원문" belong to the document body.
    # Only include lines in columns at or right of the "원문" header line.
    wonmun_hits = [(x0, y0) for x0, y0, t in lines if t == "원문"]
    if not wonmun_hits:
        raise ValueError(f"No standalone '원문' marker on PDF page {txt_pdf_page}")
    wx0, wy0 = wonmun_hits[0]
    w_col = round(wx0 / col_bucket_px)

    # Filter to lines in the 원문 column (below 원문) or columns strictly to its right
    body_lines: list[tuple[int, float, str]] = []
    for x0, y0, t in lines:
        if re.fullmatch(r"\d{3}", t):
            continue
        col = round(x0 / col_bucket_px)
        if col < w_col:
            continue
        if col == w_col and y0 <= wy0 + 1.0:
            continue
        if t in ("원문", "번역"):
            continue
        body_lines.append((col, y0, t))

    body_lines.sort(key=lambda r: (r[0], r[1]))

    out_lines: list[str] = []
    for _, _, raw_line in body_lines:
        # Stop if a 번역 section ever starts
        if raw_line.startswith("번역"):
            break
        cleaned = unicodedata.normalize("NFC", raw_line)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if cleaned:
            out_lines.append(cleaned)

    txt = "\n".join(out_lines)
    for bad in ("□", "{", "}", "<", ">", "[", "]"):
        if bad in txt:
            raise ValueError(f"Disallowed marker {bad!r} in extracted text on PDF page {txt_pdf_page}")
    if re.search(r"[A-Za-z]", txt):
        raise ValueError(f"Leftover ASCII Latin character in Korean text on PDF page {txt_pdf_page}")
    if not txt:
        raise ValueError(f"Empty extracted text on PDF page {txt_pdf_page}")
    return txt


def stage(work_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    src_dir = work_dir / "source"
    tmp_dir = src_dir / "raw_imgs"
    pdf_path = src_dir / "nmkpg-2-1.pdf"
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    alt_pdf = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-nmkpg_NoBackup/nmkpg-2-1.pdf"
    if not pdf_path.exists() and alt_pdf.exists() and sha256_file(alt_pdf) == EXPECTED_PDF_SHA256:
        pdf_path = alt_pdf
    else:
        fetch_pdf(pdf_path)

    pdf_sha = sha256_file(pdf_path)
    assert pdf_sha == EXPECTED_PDF_SHA256

    collection = (
        "National Memorial of the Korean Provisional Government (NMKPG), "
        "Daehanminguk Imsijeongbu Jaryo Chongseo Vol. 2, Book 1: Jo So-ang Sojang "
        "Daehanminguk Imsijeongbu Jaryo I (Seoul: NMKPG, 2023; idnbr=2026000770; KOGL Type 4)"
    )
    convention = (
        "Scholarly diplomatic 원문 transcriptions from NMKPG 2023 Vol. 2 Book 1, "
        "extracted mechanically via pdftotext -bbox-layout sorted by column bucket and y0. "
        "Standalone 3-digit book folio lines dropped; NFC-normalized. Kept conservatively at "
        "Tier 2 (external-human-unreviewed). Note: on p.040 the printed 원문 omits the "
        "handwritten signature line '財務部長 趙琬九' and contains minor slips ('作來送處' vs "
        "image '作表送交', '總務課辦理' vs image '總務科辦理'); preserved verbatim from the "
        "published edition. Native embedded facsimile PNGs extracted via pdfimages -png; "
        "p.041 cropped at x=[700, 1722] to remove the blank facing stationery page."
    )
    licence = (
        "KOGL Type 4 (공공누리 제4유형: attribution, non-commercial, no derivatives). "
        "Keep images private/local (publish_image=false, licence_permits_images=false)."
    )
    contamination = (
        "2023 NMKPG archival sourcebook (idnbr=2026000770, KOGL Type 4) paired with "
        "in-volume scholarly transcriptions. See N304-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for (
        img_pdf_page,
        img_index,
        crop_box,
        txt_pdf_page,
        col_bucket_px,
        doc_no,
        date,
        author,
        title_ko,
    ) in PAGES:
        page_id = f"p{img_pdf_page:03d}"
        png_path = pages_dir / f"{page_id}.png"
        txt_path = pages_dir / f"{page_id}.txt"

        w, h = extract_leaf_png(pdf_path, img_pdf_page, img_index, crop_box, png_path, tmp_dir)
        txt = extract_wonmun_text(pdf_path, txt_pdf_page, col_bucket_px)
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rec = {
            "author": author,
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "doc_number": doc_no,
            "edition_url": EDITION_URL,
            "era": date,
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{PDF_URL}#page={img_pdf_page}",
            "item_url": f"{EDITION_URL}#doc={doc_no:03d}",
            "kind": "20th-century handwritten Korean mixed Hangul-Hanja correspondence/document",
            "language": "Korean",
            "licence": licence,
            "licence_permits_images": False,
            "page_id": page_id,
            "publish_image": False,
            "reference_title": title_ko,
            "reference_url": f"{PDF_URL}#page={txt_pdf_page}",
            "script": "Hang",
            "source": SOURCE,
            "source_page": img_pdf_page,
            "source_text_page": txt_pdf_page,
            "source_pdf_sha256": pdf_sha,
            "stratum": STRATUM,
            "truth_chars": len(txt),
            "truth_lines": len(txt.splitlines()),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
        }
        records.append(rec)

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode(
            "utf-8"
        )
    )
    return {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(records),
        "total_chars": sum(r["truth_chars"] for r in records),
        "total_lines": sum(r["truth_lines"] for r in records),
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest": draw_digest,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--work-dir",
        type=pathlib.Path,
        default=pathlib.Path.home()
        / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-n304",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
