#!/usr/bin/env python3
"""Stage N303: 16th-century Georgian Mkhedruli charters (Corpus IV, 2016).

Source:
  *Qartuli istoriuli sabutebis korpusi*, vol. IV: XVI saukune — Qartli da
  Samtskhe-Saatabago (Tbilisi: National Centre of Manuscripts & National Archives
  of Georgia, 2016; ISBN 978-9941-9497-0-8; NPLG Iverieli handle 1234/552687).
  Full-color 200 DPI photographic facsimiles of 10 complete original 16th-century
  parchment/paper Mkhedruli charters (1512-1586) from the National Archives of
  Georgia (fond 1448) and the National Centre of Manuscripts (fonds Ad, Qd, Hd).

Language:
  Georgian in early modern handwritten Mkhedruli script (ISO 639-3 `kat`,
  BCP-47 `ka-Geor`, coverage slot `ka-hw-mkhedruli-early`). Distinct handwritten
  charter medium and script from N140 (epigraphic stone), N232 (Nuskhuri codex),
  and print Mkhedruli slots.

Truth:
  Georgian Wikisource (`ka.wikisource.org`) transcriptions from the same Corpus IV
  edition, pinned to exact MediaWiki revision IDs and wikitext SHA-256 digests.
  Kept conservatively at Tier 2 (`external-human-unreviewed`); abbreviations are
  expanded and medieval punctuation normalized to modern Georgian conventions per
  the scholarly Corpus IV edition.

Mechanical transforms:
  - Crop each 200 DPI plate horizontally at the verified white-margin gap above
    the modern printed Georgian caption (`cut_y`) so no printed caption enters
    the scored image and no manuscript ink is clipped.
  - Extract the charter body inside `<div class="text">...</div>`.
  - Strip `<ref>`, `<center>`, HTML tags, external/internal wiki link wrappers
    (keeping display labels), and `'''`/`''` formatting quotes.
  - Remove editorial labels/seal notes not written in the manuscript body:
    `მინაწერი verso-ზე:` on doc #73 (Ad-623) and the seal-description lines
    (`recto-ზე უზის...`, `ბეჭედი წარწერით:...`, `სუიმონ 993.`) on doc #164 (Qd-8624).
  - Collapse horizontal whitespace, NFC-normalize, drop empty lines.
  - Assert zero leftover `{`, `}`, `<`, `>`, `[`, `]`, ASCII Latin letters, or `...`.
"""
from __future__ import annotations

import argparse
import hashlib
import html as htmllib
import json
import pathlib
import re
import subprocess
import unicodedata
import urllib.parse
import urllib.request
from typing import Any

from PIL import Image

STRATUM = "N303"
SOURCE = "nplg-corpus-iv-16c-mkhedruli-charters-2016"
NPLG_HANDLE = "https://dspace.nplg.gov.ge/handle/1234/552687"
PDF_URL = (
    "https://dspace.nplg.gov.ge/bitstream/1234/552687/3/"
    "Qartuli_Istoriuli_Sabutebis_Korpusi_2016.pdf"
)
EXPECTED_PDF_SHA256 = "268cd9b77ef25adb563f5c108d69a06a198f39ecee95c560416e4e5af8a01b1f"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"
RENDER_DPI = 200

# (pdf_page, crop_bottom_y, doc_no, date, shelfmark, revid, expected_wt_sha256, wikisource_title)
PAGES: list[tuple[int, int, int, str, str, int, str, str]] = [
    (
        565,
        1139,
        18,
        "1512-05-07",
        "1448-61",
        70106,
        "65bbba52c118d32266825bdfc22aa03f6a9e489189915a715a0b20e3d97d3485",
        "1512 წ. 05.07. - წყალობის წიგნი დავით მეფისა ივანე სოლაღაშვილისადმი",
    ),
    (
        603,
        1074,
        73,
        "1546",
        "Ad-623",
        70185,
        "12bdbd8ca44307479a72d58b0364c7756bf95da0cc835334632ca77bf31a4429",
        "1546 წ. - ნიკოლოზ კათალიკოსის დადგენილება ახალქალაქელი მოყალნეების გამოსაღების შესახებ",
    ),
    (
        620,
        1122,
        90,
        "1553",
        "Ad-13",
        70196,
        "243a7cfdc07890a2374d6f35f3b2d0cc1dd99303715160f991f7017e5e3f6cf0",
        "1553 წ. - შეწირულების წიგნი პატრონ კოსტანტინესი სიონის ღმრთისმშობლისადმი",
    ),
    (
        625,
        1003,
        96,
        "1556",
        "Ad-720",
        70198,
        "a17edf4fe27c579c6f4023d00090a1cdfae816b59bd7c23f4182e1aa6493b154",
        "1556 წ. - ერთგულების წიგნი საბა მტბევარისა კათალიკოს დომენტისადმი",
    ),
    (
        635,
        1133,
        107,
        "1561-09-10",
        "Qd-6994",
        70214,
        "5893e5dd81b185fab7271e4b678d0e0c29ab4b1fd8da31a01969c48c6c87df96",
        "1561 წ. 09.10. - წყალობის წიგნი სვიმონ მეფისა პაპუნა მაღალაძისადმი",
    ),
    (
        660,
        1091,
        139,
        "1580-06-30",
        "1448-5569",
        70255,
        "5a7cf7bfc39859d55ecbb4645b6f204d181cfbc1f2040b772bbd91005ce8c997",
        "1580 წ. 06.30. - წყალობის წიგნი სვიმონ მეფისა ფრიდონ სააკაძის შვილებისადმი",
    ),
    (
        662,
        1129,
        143,
        "1581-03-06",
        "Qd-1674",
        70260,
        "ef33df5dc09ced574506c8ac95118ea3a9eb8fdd3f247a31341895bf5299f20e",
        "1581 წ. 03.06. - წყალობის წიგნი სვიმონ მეფისა გიორგი თულაშვილისადმი",
    ),
    (
        668,
        1145,
        152,
        "1583-05-24",
        "1448-2330",
        70271,
        "8d91412ea8801a6b50ca3043db19b52bc6d9fa1a5e354e9d939458d3f84b5733",
        "1583 წ. 05.24. - წყალობის წიგნი სვიმონ მეფისა ასლამაზ არეშიშვილისადმი",
    ),
    (
        670,
        1145,
        153,
        "1583-06-26",
        "Hd-14427a",
        70272,
        "2dc01e2755f9a19c784b73f62d8c96cac1b6732111cdd5647b79b997ccad6887",
        "1583 წ. 06.26. - წყალობის წიგნი სვიმონ მეფისა გიორგი უგანაძისადმი",
    ),
    (
        685,
        1095,
        164,
        "1586-11-30",
        "Qd-8624",
        70283,
        "8c5e2885b3eea8eb82d2f48fc37b14088b52488c33e80509e730150a2ee8af6b",
        "1586 წ. 11.30. - მამულის წყალობის წიგნი სვიმონ მეფისა ჯიმშერ ჯავახიშვილისადმი",
    ),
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
    req = urllib.request.Request(PDF_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=180) as resp, dest.open("wb") as f:
        for chunk in iter(lambda: resp.read(65536), b""):
            f.write(chunk)
    got = sha256_file(dest)
    if got != EXPECTED_PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: expected {EXPECTED_PDF_SHA256}, got {got}")


def fetch_wikitext(cache_path: pathlib.Path, revid: int, expected_sha: str) -> str:
    if cache_path.exists():
        raw = cache_path.read_text(encoding="utf-8")
        if sha256_bytes(raw.encode("utf-8")) == expected_sha:
            return raw
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "revids": revid,
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "format": "json",
        }
    )
    url = f"https://ka.wikisource.org/w/api.php?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    pages = data.get("query", {}).get("pages", {})
    raw = ""
    for p in pages.values():
        revs = p.get("revisions") or []
        if revs:
            raw = revs[0]["slots"]["main"]["*"]
            break
    got = sha256_bytes(raw.encode("utf-8"))
    if got != expected_sha:
        raise ValueError(f"revid={revid} wikitext SHA-256 mismatch: expected {expected_sha}, got {got}")
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(raw, encoding="utf-8")
    return raw


def clean_wikitext(wt: str) -> str:
    m = re.search(r'<div\s+class="text"[^>]*>(.*?)</div>\s*</div>', wt, re.S)
    if not m:
        m = re.search(r'<div\s+class="text"[^>]*>(.*?)==', wt, re.S)
    if not m:
        raise ValueError("Missing <div class='text'> block in wikitext")
    s = m.group(1)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"<ref[^/>]*/>", "", s)
    s = re.sub(r"<center>.*?</center>", "", s, flags=re.S)
    s = re.sub(r"\[https?://[^\s\]]+\s+([^\]]+)\]", r"\1", s)
    s = re.sub(r"\[https?://[^\s\]]+\]", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</?p[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("'''", "").replace("''", "")
    s = htmllib.unescape(s)
    s = unicodedata.normalize("NFC", s)

    out_lines: list[str] = []
    for ln in s.splitlines():
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if not ln:
            continue
        # Strip editorial annotations that are not part of the manuscript text
        if ln == "მინაწერი verso-ზე:":
            continue
        if "recto-ზე უზის" in ln or "ბეჭედი წარწერით:" in ln or ln == "სუიმონ 993.":
            continue
        out_lines.append(ln)

    txt = "\n".join(out_lines)
    for bad in ("{", "}", "<", ">", "[", "]", "..."):
        if bad in txt:
            raise ValueError(f"Leftover markup/ellipsis {bad!r} in cleaned text")
    if re.search(r"[A-Za-z]", txt):
        raise ValueError("Leftover ASCII Latin character in cleaned Georgian text")
    if not txt:
        raise ValueError("Empty cleaned text")
    return txt


def render_cropped_png(
    pdf_path: pathlib.Path, pdf_page: int, cut_y: int, out_png: pathlib.Path, tmp_dir: pathlib.Path
) -> tuple[int, int]:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    stem = str(tmp_dir / f"raw_{pdf_page:03d}")
    raw_png = pathlib.Path(f"{stem}.png")
    if not raw_png.exists():
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-r",
                str(RENDER_DPI),
                "-singlefile",
                "-f",
                str(pdf_page),
                "-l",
                str(pdf_page),
                str(pdf_path),
                stem,
            ],
            check=True,
        )
    with Image.open(raw_png) as im:
        rgb = im.convert("RGB")
        cropped = rgb.crop((0, 0, rgb.width, min(cut_y, rgb.height)))
        cropped.save(out_png, format="PNG")
        return cropped.width, cropped.height


def stage(work_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    src_dir = work_dir / "source"
    wt_dir = src_dir / "wikitext"
    tmp_dir = src_dir / "raw_pages"
    pdf_path = src_dir / "corpus_4_xvi_2016.pdf"
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    # Support the shared rehearsal cache filename directly if present
    alt_pdf = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/ka-hw-mkhedruli-early/corpus_4_xvi_2016.pdf"
    if not pdf_path.exists() and alt_pdf.exists() and sha256_file(alt_pdf) == EXPECTED_PDF_SHA256:
        pdf_path = alt_pdf
    else:
        fetch_pdf(pdf_path)

    pdf_sha = sha256_file(pdf_path)
    assert pdf_sha == EXPECTED_PDF_SHA256

    collection = (
        "Qartuli istoriuli sabutebis korpusi, vol. IV: XVI saukune — Qartli da "
        "Samtskhe-Saatabago (Tbilisi: National Centre of Manuscripts & National Archives "
        "of Georgia, 2016; ISBN 978-9941-9497-0-8; NPLG Iverieli 1234/552687)"
    )
    convention = (
        "Georgian Wikisource (ka.wikisource.org) transcriptions of Corpus IV charters, "
        "pinned by revision ID and wikitext SHA-256. Mechanical stripping only: <div class='text'> "
        "extracted; ref/center/HTML tags and wiki link/quote wrappers removed; editorial labels "
        "(მინაწერი verso-ზე: on Ad-623; seal-description lines on Qd-8624) removed; NFC-normalized. "
        "Abbreviations expanded and medieval punctuation modernized per Corpus IV edition. "
        "Plates cropped above the modern printed Georgian caption at 200 DPI."
    )
    licence = (
        "Printed volume (2016) marked reading-room-restricted on NPLG Iverieli metadata; "
        "keep images private/local (publish_image=false). Georgian Wikisource text under CC BY-SA 4.0."
    )
    contamination = (
        "2016 scholarly facsimile plates (NPLG Iverieli 1234/552687) paired with Georgian "
        "Wikisource human transcriptions. See N303-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for pdf_page, cut_y, doc_no, date, shelfmark, revid, expected_wt_sha, title in PAGES:
        page_id = f"p{pdf_page:03d}"
        png_path = pages_dir / f"{page_id}.png"
        txt_path = pages_dir / f"{page_id}.txt"
        wt_path = wt_dir / f"{page_id}.wiki"

        w, h = render_cropped_png(pdf_path, pdf_page, cut_y, png_path, tmp_dir)

        raw_wt = fetch_wikitext(wt_path, revid, expected_wt_sha)
        txt = clean_wikitext(raw_wt)
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rec = {
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "doc_number": doc_no,
            "edition_url": NPLG_HANDLE,
            "era": date,
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{PDF_URL}#page={pdf_page}",
            "item_url": f"{NPLG_HANDLE}#page={pdf_page}",
            "kind": "16th-century handwritten Georgian Mkhedruli charter",
            "language": "Georgian",
            "licence": licence,
            "licence_permits_images": False,
            "page_id": page_id,
            "printed_page": pdf_page - 3,
            "publish_image": False,
            "reference_revision": revid,
            "reference_title": title,
            "reference_url": f"https://ka.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "reference_wikitext_sha256": expected_wt_sha,
            "script": "Geor",
            "shelfmark": shelfmark,
            "source": SOURCE,
            "source_page": pdf_page,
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
        / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-n303",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
