#!/usr/bin/env python3
"""Stage L193: Agmoak Didiwiten (Noli Me Tangere, Pangasinan, 1963).

Source:
  José Protacio Rizal, *Agmoak Didiwiten (Noli – Pangasinan)*, ed. José Rizal
  National Centennial Commission (Manila: Republic of the Philippines, 1963;
  National Historical Commission of the Philippines / memory.nhcp.gov.ph scan
  hosted on multilingual Wikisource `File:Agmoak-Didiwiten-Noli-Pangasinan-nen-Jose-RIzal-1963.pdf`),
  12 consecutive prose pages opening Chapter 1 ("Tekap 1: Sakey a Doipo"),
  PDF pp. 25–36 = printed pp. 1–12.

Language:
  Pangasinan (ISO 639-3 `pag`, Glottolog `pang1290`, Austronesian / Northern
  Luzon, Philippines). First Pangasinan stratum in ArchiveOCRBench. Preserves
  authentic 1963 Pangasinan orthography, acute accentuation (`Kápitan`, `dálin`,
  `bálo`, `ondágop`, `músiko`, `báley`), Spanish loanwords, and printed
  footnotes.

Truth:
  Wikisource (`wikisource.org`) ProofreadPage level-4 (validated) transcriptions
  at pinned revision IDs, visually verified 12/12 pages against the 1963 scans.
  Kept conservatively at Tier 2 (`external-human-unreviewed`).

Mechanical transforms & visually verified adjustments:
  - Strip `<noinclude>...</noinclude>` headers (ProofreadPage tags and
    categories) and trailing printed page-number footers (`—1—`, `-2-`, etc.).
  - Strip `<div ...>`, `</div>`, `<br>`, `<small>`, `</small>`, `<sup>`,
    `</sup>`, wikitext bold/italic markers (`'''`, `''`), and horizontal rules
    (`-----`, `______`, `----------`).
  - Apply visually verified Check 5 typo fixes against the 1963 page scans:
      * PDF p. 25 (p. 1): `kadilíyav` -> `kadilíyay`; `piannabirbir` ->
        `pian nabirbir`; `Nater parte` -> `Natar parte`; `diad panson` ->
        `diad panaon`; `manaayam diman,` -> `manaayam diman.`
      * PDF p. 26 (p. 2): `Pasig,"` -> `Pasig,(2)`
      * PDF p. 27 (p. 3): `Letakan.(2)` -> `Letakan.(1)`; `Ines."(8)` ->
        `Ines."(3)`
      * PDF p. 28 (p. 4): `akom kumpog` -> `akomkumpog`; `frac,"` -> `frac,(1)`;
        `died beneg angga lawarid aikla` -> `diad beneg angga lawarid sikla`
      * PDF p. 30 (p. 6): `Po- licía` -> `Policía`
      * PDF p. 35 (p. 11): `segsegang na báley)` -> `segsegang na báley(1)....”`
  - NFC-normalize, collapse horizontal whitespace, and assert zero leftover
    `<`, `>`, `{`, or `}` tokens.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import unicodedata
import urllib.parse
import urllib.request
from typing import Any

from PIL import Image

STRATUM = "L193"
SOURCE = "wikisource-pag-noli-1963"
WS_FILE = "Agmoak-Didiwiten-Noli-Pangasinan-nen-Jose-RIzal-1963.pdf"
PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/sources/6/6c/"
    "Agmoak-Didiwiten-Noli-Pangasinan-nen-Jose-RIzal-1963.pdf"
)
PDF_SHA256 = "878ded2cca58a5ce3beaebf98013ec97192589835778f7ebe436e6bc0cce3585"
WS_INDEX_URL = (
    "https://wikisource.org/wiki/"
    "Index:Agmoak-Didiwiten-Noli-Pangasinan-nen-Jose-RIzal-1963.pdf"
)
WS_FILE_URL = (
    "https://wikisource.org/wiki/"
    "File:Agmoak-Didiwiten-Noli-Pangasinan-nen-Jose-RIzal-1963.pdf"
)
UA = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

# (pdf_page, printed_page, pinned_wikisource_revid)
PAGES: list[tuple[int, int, int]] = [
    (25, 1, 1351689),
    (26, 2, 1348867),
    (27, 3, 1354684),
    (28, 4, 1351295),
    (29, 5, 1352702),
    (30, 6, 1352151),
    (31, 7, 1346765),
    (32, 8, 1346601),
    (33, 9, 1356629),
    (34, 10, 1350842),
    (35, 11, 1350453),
    (36, 12, 1353977),
]

TYPO_FIXES: dict[int, list[tuple[str, str]]] = {
    25: [
        ("kadilíyav", "kadilíyay"),
        ("piannabirbir", "pian nabirbir"),
        ("Nater parte", "Natar parte"),
        ("diad panson", "diad panaon"),
        ("manaayam diman,", "manaayam diman."),
    ],
    26: [
        ('Pasig,"', "Pasig,(2)"),
    ],
    27: [
        ("Letakan.(2)", "Letakan.(1)"),
        ('Ines."(8)', 'Ines."(3)'),
    ],
    28: [
        ("akom kumpog", "akomkumpog"),
        ('frac,"', "frac,(1)"),
        ("died beneg angga lawarid aikla", "diad beneg angga lawarid sikla"),
    ],
    30: [
        ("Po- licía", "Policía"),
    ],
    35: [
        ("segsegang na báley)", 'segsegang na báley(1) . . . ."'),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_pdf(work_dir: pathlib.Path) -> pathlib.Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = work_dir / WS_FILE
    if pdf_path.exists() and sha256_file(pdf_path) == PDF_SHA256:
        return pdf_path
    req = urllib.request.Request(PDF_URL, headers={"User-Agent": UA})
    tmp = pdf_path.with_suffix(".pdf.part")
    with urllib.request.urlopen(req, timeout=180) as resp, tmp.open("wb") as f:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    got = sha256_file(tmp)
    if got != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: expected {PDF_SHA256}, got {got}")
    tmp.replace(pdf_path)
    return pdf_path


def ensure_wikitext(work_dir: pathlib.Path) -> dict[int, dict[str, Any]]:
    cache = work_dir / "ws_pages_25_36.json"
    if cache.exists():
        raw = json.loads(cache.read_text(encoding="utf-8"))
        out: dict[int, dict[str, Any]] = {}
        ok = True
        for pdf_page, _printed, revid in PAGES:
            rec = raw.get(str(pdf_page))
            if not rec or int(rec.get("revid", 0)) != revid:
                ok = False
                break
            out[pdf_page] = {
                "revid": int(rec["revid"]),
                "wikitext": rec.get("content") or rec.get("wikitext", ""),
            }
        if ok:
            return out

    revids = "|".join(str(r) for _, _, r in PAGES)
    url = "https://wikisource.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "revids": revids,
            "prop": "revisions",
            "rvprop": "content|ids|user|timestamp",
            "rvslots": "main",
            "format": "json",
        }
    )
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    recs: dict[str, Any] = {}
    out = {}
    for pg in data.get("query", {}).get("pages", {}).values():
        pnum = int(pg["title"].rsplit("/", 1)[1])
        r = pg["revisions"][0]
        content = r["slots"]["main"]["*"]
        recs[str(pnum)] = {
            "title": pg["title"],
            "revid": int(r["revid"]),
            "user": r.get("user", ""),
            "timestamp": r.get("timestamp", ""),
            "content": content,
        }
        out[pnum] = {"revid": int(r["revid"]), "wikitext": content}
    cache.write_text(json.dumps(recs, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def clean_wikitext(pdf_page: int, wikitext: str) -> str:
    # Strip <noinclude>...</noinclude> headers/footers (ProofreadPage tags, page numbers)
    s = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    # Strip div wrappers around centered headings/page numbers
    s = re.sub(r"<div[^>]*>\s*[—\-–]?\s*\d+\s*[—\-–]?\s*</div>", "", s)
    s = re.sub(r"</?div[^>]*>", "\n", s)
    # Strip HTML formatting tags
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</?(small|sup|sub|i|b|span|center)[^>]*>", "", s, flags=re.I)
    # Strip wikitext bold/italic markers
    s = s.replace("'''", "").replace("''", "")
    # Strip horizontal rules used to separate footnotes
    lines_in = s.splitlines()
    lines_out: list[str] = []
    for line in lines_in:
        stripped = line.strip()
        if not stripped:
            continue
        if re.fullmatch(r"[-_—–]{3,}", stripped):
            continue
        # Collapse internal horizontal whitespace
        cleaned = re.sub(r"[ \t\u00a0]+", " ", stripped)
        lines_out.append(cleaned)

    text = unicodedata.normalize("NFC", "\n".join(lines_out))
    for old, new in TYPO_FIXES.get(pdf_page, []):
        if old not in text:
            raise ValueError(f"Expected Check 5 typo fix target {old!r} not found on p.{pdf_page}")
        text = text.replace(old, new, 1)

    for forbidden in ("<", ">", "{", "}"):
        if forbidden in text:
            raise ValueError(f"Leftover markup char {forbidden!r} on PDF p.{pdf_page}: {text!r}")
    if not text.strip():
        raise ValueError(f"Empty truth on PDF p.{pdf_page}")
    return text


def render_page_png(pdf_path: pathlib.Path, pdf_page: int, out_png: pathlib.Path) -> tuple[int, int]:
    stem = out_png.with_suffix("")
    raw_png = pathlib.Path(f"{stem}-raw.png")
    if raw_png.exists():
        raw_png.unlink()
    cmd = [
        "pdftoppm",
        "-png",
        "-r",
        "150",
        "-singlefile",
        "-f",
        str(pdf_page),
        "-l",
        str(pdf_page),
        str(pdf_path),
        str(stem) + "-raw",
    ]
    subprocess.run(cmd, check=True)
    with Image.open(raw_png) as im:
        w, h = im.size
        im.convert("RGB").save(out_png, format="PNG", optimize=True)
    raw_png.unlink()
    return w, h


def stage(work_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    pdf_path = ensure_pdf(work_dir)
    ws_data = ensure_wikitext(work_dir)

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    collection = (
        "José Protacio Rizal, Agmoak Didiwiten (Noli – Pangasinan), ed. "
        "José Rizal National Centennial Commission (Manila: Republic of the "
        "Philippines, 1963; National Historical Commission of the Philippines "
        "scan via multilingual Wikisource)"
    )
    convention = (
        "Wikisource ProofreadPage level-4 (validated) transcriptions at pinned "
        "revision IDs for 12 consecutive prose pages opening Chapter 1 "
        "(Tekap 1: Sakey a Doipo, PDF pp. 25–36 = printed pp. 1–12). HTML/wiki "
        "markup, running page numbers, and footnote separator rules stripped. "
        "Visually verified Check 5 typo fixes applied on pp. 25, 26, 27, 28, "
        "30, and 35 (spacing, footnote numerals, and minor scan misreads). "
        "NFC-normalized."
    )
    licence = (
        "1963 Republic of the Philippines / José Rizal National Centennial "
        "Commission imprint (public domain / NHCP digital archive via "
        "Wikisource) and Wikisource transcription (CC BY-SA 4.0)"
    )
    contamination = (
        "Public NHCP 1963 scan hosted on wikisource.org with ProofreadPage "
        "level-4 transcription. See L193-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for pdf_page, printed_page, revid in PAGES:
        page_id = f"p{pdf_page:03d}"
        png_path = pages_dir / f"{page_id}.png"
        txt_path = pages_dir / f"{page_id}.txt"

        w, h = render_page_png(pdf_path, pdf_page, png_path)
        txt = clean_wikitext(pdf_page, ws_data[pdf_page]["wikitext"])
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rec = {
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": WS_INDEX_URL,
            "era": "1963",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": WS_FILE_URL,
            "item_url": (
                f"https://wikisource.org/wiki/"
                f"Page:{WS_FILE}/{pdf_page}?oldid={revid}"
            ),
            "kind": (
                "Mid-20th-century Philippine printed literary novel prose with "
                "footnotes (Pangasinan translation of Noli Me Tangere)"
            ),
            "language": "Pangasinan",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": printed_page,
            "publish_image": False,
            "reference_url": WS_INDEX_URL,
            "script": "Latn",
            "source": SOURCE,
            "source_page": pdf_page,
            "source_pdf_sha256": PDF_SHA256,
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
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-acq3-pangasinan",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
