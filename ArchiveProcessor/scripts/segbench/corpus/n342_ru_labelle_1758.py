#!/usr/bin/env python3
"""Stage N342: Povest' o Labele i zvere (1758), Khionia Demidova's manuscript translation.

Source:
  Khionia Grigor'evna Demidova, *Povest' o Labele i zvere* (Saint Petersburg, 1758),
  earliest known Russian translation of Jeanne-Marie Leprince de Beaumont's
  *La Belle et la Bête*.
  Repository: Saratov State University Scientific Library, Rare Books and
  Manuscripts Department, MS no. 456 (34 leaves, former I. A. Shliapkin collection).
  Digital scholarly edition: L. A. Kurysheva & A. M. Lavrentiev (2019),
  *Siberian Journal of Philology*, hosted on the TXM-IHRIM portal:
    https://txm-ihrim.huma-num.fr/txm/?command=edition&path=/LABELLE&textid=LaBelle-ru&editions=dipl,facs&pageid=5
  Page photographs (70 JPEGs, 1350x1800 RGB, untouched):
    https://perso.ens-lyon.fr/alexei.lavrentev/img/LaBelle-ru/labelle_Page_NN.jpg

Rights:
  Manuscript is 1758 (Public Domain). No open licence is declared on the TXM
  portal (which requests scholarly citation); therefore images are kept for
  private evaluation only (`publish_image=false`, `licence_permits_images=false`).

Selection:
  12 evenly spaced, visually inspected, clean, unoccluded text-bearing pages
  spanning folios 2r to 32v (TXM pageids 5, 9, 14, 18, 23, 28, 34, 44, 49, 54,
  60, 66; zero `corr`/`milestone`/`anchor` editorial tags). Distinct from N2
  (Petrine skoropis), N286 (Muscovite skoropis), and N317 (19c cursive letters).

Diplomatic convention:
  - `<span class="editionpage">` folio markers stripped (editorial, not inked).
  - `<br/>` preserved as physical manuscript line breaks.
  - Original 1758 orthography preserved (`ѣ`, `ъ`, `ї`, line-end hyphens `-`).
  - Unicode NFC normalization.
  - Two visually verified transcription fixes recorded in `DIPLOMATIC_FIXES`:
    1. TXM pageid 9 (`labelle_Page_08.jpg`, fol. 4r): `оскуда\\xa0ли.` -> `оскудали.`
    2. TXM pageid 66 (`labelle_Page_65.jpg`, fol. 32v): `въ свѣетѣ` -> `въ свѣттѣ`
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import ssl
import unicodedata
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup
from PIL import Image

STRATUM = "N342"
SOURCE = "ru-labelle-demidova-1758"
TXM_BASE = "https://txm-ihrim.huma-num.fr/txm/txmweb/"
TXM_PERM = "02CB31406F995B68EFC1F0A3BE98C246"
EDITION_URL = (
    "https://txm-ihrim.huma-num.fr/txm/"
    "?command=edition&path=/LABELLE&textid=LaBelle-ru&editions=dipl,facs&pageid={pid}"
)
IMG_BASE = "https://perso.ens-lyon.fr/alexei.lavrentev/img/LaBelle-ru/"

# (txm_pageid, image_filename, folio_label)
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (5, "labelle_Page_04.jpg", "2r"),
    (9, "labelle_Page_08.jpg", "4r"),
    (14, "labelle_Page_13.jpg", "6v"),
    (18, "labelle_Page_17.jpg", "8v"),
    (23, "labelle_Page_22.jpg", "11r"),
    (28, "labelle_Page_27.jpg", "13v"),
    (34, "labelle_Page_33.jpg", "16v"),
    (44, "labelle_Page_43.jpg", "21v"),
    (49, "labelle_Page_48.jpg", "24r"),
    (54, "labelle_Page_53.jpg", "26v"),
    (60, "labelle_Page_59.jpg", "29v"),
    (66, "labelle_Page_65.jpg", "32v"),
]

DIPLOMATIC_FIXES: dict[int, list[tuple[str, str, str]]] = {
    9: [("оскуда\xa0ли.", "оскудали.", "Remove spurious NBSP inside inked word")],
    66: [("въ свѣетѣ", "въ свѣттѣ", "Visually verified double-t spelling on fol. 32v")],
}

DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-labelle-probe"
DEFAULT_STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-labelle-stage"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_diplomatic_text(html_text: str, pid: int) -> tuple[str, list[str]]:
    soup = BeautifulSoup(html_text, "html.parser")
    body = soup.find("div", class_="txmeditionpage") or soup
    for ep in body.find_all("span", class_="editionpage"):
        ep.decompose()
    for br in body.find_all("br"):
        br.replace_with("\n")
    raw = body.get_text()
    applied: list[str] = []
    for old, new, note in DIPLOMATIC_FIXES.get(pid, []):
        if old not in raw:
            raise ValueError(f"pid={pid}: expected fix target {old!r} not found")
        raw = raw.replace(old, new)
        applied.append(f"{old!r} -> {new!r} ({note})")
    raw = raw.replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
    lines = [unicodedata.normalize("NFC", ln) for ln in lines if ln]
    return "\n".join(lines) + "\n", applied


def ensure_image(raw_dir: Path, img_name: str) -> Path:
    dest = raw_dir / "images" / img_name
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        ctx = ssl.create_default_context()
        req = urllib.request.Request(IMG_BASE + img_name, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
            dest.write_bytes(r.read())
    return dest


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    pages_out = stage_dir / "pages"
    pages_out.mkdir(parents=True, exist_ok=True)
    pages_dir = raw_dir / "pages"
    rows: list[dict] = []

    for idx, (pid, img_name, folio) in enumerate(SELECTED_PAGES, start=1):
        html_path = pages_dir / f"pid_{pid:02d}_dipl.html"
        if not html_path.exists():
            raise FileNotFoundError(f"Missing cached diplomatic HTML: {html_path}")
        img_path = ensure_image(raw_dir, img_name)
        img_bytes = img_path.read_bytes()
        with Image.open(img_path) as im:
            width, height = im.width, im.height

        truth_text, fixes = extract_diplomatic_text(html_path.read_text(encoding="utf-8"), pid)
        txt_bytes = truth_text.encode("utf-8")

        page_id = f"{STRATUM}-p{idx:02d}"
        stem = f"{SOURCE}__{page_id}"
        out_img = f"{stem}.jpg"
        out_txt = f"{stem}.txt"
        (pages_out / out_img).write_bytes(img_bytes)
        (pages_out / out_txt).write_bytes(txt_bytes)

        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "image_file": f"pages/{out_img}",
                "truth_file": f"pages/{out_txt}",
                "image_sha256": sha256_bytes(img_bytes),
                "truth_sha256": sha256_bytes(txt_bytes),
                "width": width,
                "height": height,
                "truth_chars": len(truth_text.rstrip("\n")),
                "truth_lines": len(truth_text.splitlines()),
                "language": "Russian",
                "script": "Cyrl",
                "document_date": "1758",
                "document_type": (
                    "18th-century Russian secular literary fair-copy manuscript "
                    "(translated fairy tale in civil-era bookhand/cursive, ruled leaves)"
                ),
                "era": "1758 Saint Petersburg (Elizabethan Russian manuscript translation)",
                "era_bucket": "1700_1799",
                "publication_city": "Saint Petersburg",
                "publication_country": "Russia",
                "folio": folio,
                "txm_pageid": pid,
                "source_filename": img_name,
                "image_url": IMG_BASE + img_name,
                "item_url": EDITION_URL.format(pid=pid),
                "reference_url": EDITION_URL.format(pid=pid),
                "collection": "Saratov State University Scientific Library, Rare Books MS no. 456 / TXM-IHRIM",
                "licence": (
                    "1758 manuscript (Public Domain); TXM-IHRIM electronic edition "
                    "by Kurysheva & Lavrentiev (2019) requests citation; no open licence stated"
                ),
                "licence_permits_images": False,
                "publish_image": False,
                "contamination": "Pending CHURRO-DS audit (updated on freeze).",
                "convention": (
                    "Diplomatic 1758 orthography preserved from TXM-IHRIM `dipl` layer "
                    "(yat, hard sign, dotted i, line-end hyphens preserved; editorial "
                    "folio markers stripped; physical line breaks kept; NFC normalized)."
                ),
                "diplomatic_fixes": fixes,
                "data_source": (
                    "Kh. G. Demidova, Povest' o Labele i zvere (1758), Saratov State "
                    "University Rare Books MS no. 456. Electronic edition by L. A. Kurysheva "
                    "& A. M. Lavrentiev (2019), TXM-IHRIM portal."
                ),
                "kind": (
                    "18th-century Russian secular literary fair-copy manuscript "
                    "(translated fairy tale, 1758)"
                ),
            }
        )

    (stage_dir / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(f"Staged {len(rows)} pages -> {stage_dir} (chars={total_chars}, lines={total_lines})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
