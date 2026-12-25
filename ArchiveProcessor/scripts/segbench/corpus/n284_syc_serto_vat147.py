#!/usr/bin/env python3
"""Stage N284: 13th-century West Syriac (Serto) manuscript — Vat. sir. 147.

Work: Moshe bar Kepha (d. 903), On the Soul (Book on the Soul; Syriaca work 8959).
Manuscript: Vatican Library, Vat. sir. 147 (c. 1234 CE, Serto, single-column paper codex).
Transcription: Digital Syriac Corpus (srophe/syriac-corpus), data/tei/474.xml,
  transcribed by Michael Oez, encoded by James E. Walters, CC BY 4.0.
Images: Biblioteca Apostolica Vaticana IIIF manifest MSS_Vat.sir.147.
  Exact folio-to-canvas mapping verified against pencil folio numbers on the leaves:
  canvas_idx = 2 * folio_num + (6 if recto 'a' else 7), i.e. image = img(canvas_idx + 1).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import sys
import unicodedata
import urllib.request
from pathlib import Path

TEI_URL = "https://raw.githubusercontent.com/srophe/syriac-corpus/main/data/tei/474.xml"
IIIF_BASE = "https://digi.vatlib.it/iiifimage/MSS_Vat.sir.147"
MANIFEST_URL = "https://digi.vatlib.it/iiif/MSS_Vat.sir.147/manifest.json"
ITEM_URL = "https://syriaccorpus.org/474"
SOURCE_ID = "syc-serto-vat147-1234"
STRATUM = "N284"

# 15 clean, non-scriptural West Syriac (Serto) folios spanning f.45a–f.80a.
# Every folio passed: zero <note> footnotes, zero stray Arabic codepoints,
# zero editorial parentheses/brackets/ellipses, zero Latin text, >=500 Syriac chars.
SELECTED_FOLIOS = [
    ("45a", 45, "a"),
    ("45b", 45, "b"),
    ("46a", 46, "a"),
    ("48a", 48, "a"),
    ("48b", 48, "b"),
    ("52a", 52, "a"),
    ("59a", 59, "a"),
    ("61a", 61, "a"),
    ("64a", 64, "a"),
    ("66a", 66, "a"),
    ("71a", 71, "a"),
    ("72a", 72, "a"),
    ("75a", 75, "a"),
    ("78b", 78, "b"),
    ("80a", 80, "a"),
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch(url: str, timeout: int = 45) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "ArchiveSuite/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def jpeg_size(data: bytes) -> tuple[int, int]:
    i = 2
    n = len(data)
    while i < n:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < n and data[i] == 0xFF:
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9):
            continue
        if i + 2 > n:
            break
        seg_len = struct.unpack(">H", data[i : i + 2])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 3 : i + 7])
            return w, h
        i += seg_len
    raise ValueError("Could not parse JPEG dimensions")


def extract_folio_texts(tei_xml: str) -> dict[str, str]:
    parts = re.split(r"(<pb\b[^>]*>)", tei_xml)
    out: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        m = re.search(r'n="f\.(\d+)([ab])"', parts[i])
        if not m:
            continue
        key = f"{m.group(1)}{m.group(2)}"
        body = parts[i + 1]
        # Strip footnotes if present (selected folios have none, defensive guard)
        body = re.sub(r"<note\b[^>]*>.*?</note>", "", body, flags=re.S)
        # Drop XML tags, normalize whitespace, NFC
        txt = re.sub(r"<[^>]+>", " ", body)
        txt = re.sub(r"[ \t\r\n]+", " ", txt).strip()
        txt = unicodedata.normalize("NFC", txt)
        out[key] = txt
    return out


def main() -> int:
    stage = Path(
        os.environ.get(
            "STAGE_DIR",
            os.path.expanduser(
                "~/Library/Caches/ArchiveSuiteRehearsal/stage-n284-syc-serto-vat147"
            ),
        )
    )
    pages_dir = stage / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    print(f"Fetching TEI XML from {TEI_URL} ...")
    tei_bytes = fetch(TEI_URL)
    tei_sha = sha256_bytes(tei_bytes)
    print(f"  TEI bytes={len(tei_bytes)} sha256={tei_sha}")
    texts = extract_folio_texts(tei_bytes.decode("utf-8"))

    rows = []
    for label, fnum, side in SELECTED_FOLIOS:
        if label not in texts:
            print(f"ERROR: folio f.{label} not found in TEI XML", file=sys.stderr)
            return 1
        txt = texts[label]
        if re.search(r"[\u0600-\u06ff\(\)\[\]\?…]|\.\.\.|[A-Za-z]", txt):
            print(f"ERROR: folio f.{label} failed cleanliness check", file=sys.stderr)
            return 1

        canvas_idx = 2 * fnum + (6 if side == "a" else 7)
        img_num = canvas_idx + 1  # 1-based Vatican image numbering
        img_url = f"{IIIF_BASE}/Vat.sir.147_{img_num:04d}.jp2/full/1200,/0/default.jpg"
        page_id = f"f{fnum}{'r' if side == 'a' else 'v'}"

        img_path = pages_dir / f"{SOURCE_ID}__{page_id}.jpg"
        txt_path = pages_dir / f"{SOURCE_ID}__{page_id}.txt"

        if img_path.exists() and img_path.stat().st_size > 10000:
            img_bytes = img_path.read_bytes()
        else:
            img_bytes = fetch(img_url)
            img_path.write_bytes(img_bytes)

        txt_bytes = (txt + "\n").encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        w, h = jpeg_size(img_bytes)
        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE_ID,
                "page_id": page_id,
                "source_page": img_num,
                "source_filename": f"Vat.sir.147_{img_num:04d}.jpg",
                "image_url": img_url,
                "item_url": ITEM_URL,
                "reference_url": TEI_URL,
                "image_sha256": sha256_bytes(img_bytes),
                "truth_sha256": sha256_bytes(txt_bytes),
                "truth_chars": len(txt),
                "truth_lines": 1,
                "width": w,
                "height": h,
                "language": "Classical Syriac",
                "iso_639_3": "syc",
                "script": "Syrc",
                "era": "c. 1234 CE West Syriac (Serto) manuscript",
                "era_bucket": "1000_1500",
                "document_date": "1234",
                "kind": "West Syriac (Serto) philosophical manuscript (Moshe bar Kepha, On the Soul)",
                "collection": "Vatican City, Biblioteca Apostolica Vaticana, Vat. sir. 147, fols 45r–80r",
                "publication_city": "Vatican City",
                "publication_country": "Vatican City",
                "licence": (
                    "Transcription CC BY 4.0 (Digital Syriac Corpus 474, transcribed by Michael Oez, "
                    "TEI encoded by James E. Walters). Scans copyright Biblioteca Apostolica Vaticana "
                    "(IIIF non-commercial/research view; sealed extension holdout publish_image: false)."
                ),
                "licence_permits_images": False,
                "publish_image": False,
                "convention": (
                    "Single-page folio image of a c. 1234 CE West Syriac (Serto) paper codex "
                    "(single column, black ink with rubricated headings). Unvocalized Syriac prose "
                    "transcription from Digital Syriac Corpus 474.xml (TEI <pb> folio boundaries, "
                    "status=UncorrectedTranscription). Whitespace collapsed to a single paragraph "
                    "matching the manuscript folio, NFC normalized. Editorial footnotes excluded; "
                    "selected folios have no Arabic codepoints, brackets, or editorial marks."
                ),
                "contamination": (
                    "Non-scriptural philosophical treatise (Moshe bar Kepha, On the Soul, late 9th c.). "
                    "The Digital Syriac Corpus TEI XML is public on GitHub (CC BY 4.0), so text-side "
                    "exposure cannot be excluded; the Vatican IIIF facsimile images are separate from "
                    "known Syriac HTR sets (NOMIKOS Alqosh 65, Vienna 2024 ÖNB Cod. Syr. 1, "
                    "Vienna 2025 SMMJ 36, and Göttingen Sachau 336 / N221)."
                ),
            }
        )
        print(
            f"  staged {page_id} (f.{label}, img{img_num:04d}) {w}x{h} "
            f"img={len(img_bytes)}B chars={len(txt)}"
        )

    pairs_path = stage / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    print(f"Wrote {len(rows)} rows to {pairs_path}")
    print(f"TEI XML source SHA-256: {tei_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
