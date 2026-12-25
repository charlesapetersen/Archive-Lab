#!/usr/bin/env python3
"""Stage N346: 18c–19c Ottoman Cairo Sephardic / Oriental cursive Geniza documents.

Source:
  Princeton Geniza Project (PGP) `pgp-text` human scholarly transcriptions
  (pinned commit `8c965d6badf473f1d6c113dbb63bda23875ef784`) and `pgp-metadata`
  (pinned commit `be8510973a69f87fd98f00f3ae74ff01ca0e61a0`), paired with
  IIIF page photographs from Cambridge University Digital Library (CUDL),
  Princeton Figgy / JTS Library, and the National Library of Israel (NLI).

Covers 12 distinct single-leaf manuscripts (1766–1828 CE) written in Ottoman
Cairo / Alexandria Sephardic Solitreo and Oriental cursive hands across Hebrew,
Judaeo-Arabic, Aramaic, and Ladino (distinct from Ashkenazi N55 and medieval
Geniza strata N51/N64/N115/N257).

Editorial cleanup applied verbatim (no modernizing, no expanding abbreviations):
  - Strip PGP structural headers (`Recto`, `Recto, right margin`, `:Signatures`,
    `Verso (final section of letter)`).
  - Strip inline editorial sic marker `(!)`.
  - For multi-folio / two-sided files:
    - PGPID 16165 (`T-S 6J2.34`): keep `1r` lines only (exclude folio 2r receipt
      after the blank lines).
    - PGPID 31284 (`CUL Or.1081 2.49`): keep `Recto` + `Recto, right margin` only
      (exclude `Verso, address`).
  - PGPID 19853 (`CUL Or.1081 2.32`): `[א]` -> `א` (single restored letter).
  - PGPID 12887 (`ENA NS 31.7`): `(הת)` stripped so year reads inked `קס׳׳ט`.
  - Collapse multiple horizontal spaces / NBSPs to single ASCII space; NFC normalize.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image

STRATUM = "N346"
SOURCE = "pgp-he-ottoman-cursive"
PGP_TEXT_REV = "8c965d6badf473f1d6c113dbb63bda23875ef784"
PGP_META_REV = "be8510973a69f87fd98f00f3ae74ff01ca0e61a0"
PGP_RAW_BASE = f"https://raw.githubusercontent.com/princetongenizalab/pgp-text/{PGP_TEXT_REV}"
PGP_DOC_URL = "https://geniza.princeton.edu/documents/{pgpid}/"

DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-he-solitreo-pgp"
DEFAULT_STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-he-solitreo-stage"

# (pgpid, txt_relpath, img_name, shelfmark, date, languages, lib, side_label, doc_type, mode)
PAGES: list[tuple[int, str, str, str, str, str, str, str, str, str]] = [
    (
        11266,
        "11000/11266/PGPID11266_s1155_dudley_transcription.txt",
        "PGPID11266_c0.jpg",
        "JTS MS 9160.6",
        "1828-02-20",
        "Judaeo-Arabic",
        "JTS",
        "recto",
        "Legal document (debt acknowledgment, Karaite)",
        "full",
    ),
    (
        11428,
        "11000/11428/PGPID11428_s1154_dudley_transcription.txt",
        "PGPID11428_c0.jpg",
        "ENA NS 56.6",
        "1802-07",
        "Aramaic, Hebrew",
        "JTS",
        "recto",
        "Legal deed (shop lease)",
        "full",
    ),
    (
        11429,
        "11000/11429/PGPID11429_s1154_dudley_transcription.txt",
        "PGPID11429_c0.jpg",
        "ENA NS 51.28",
        "1818-01-08",
        "Hebrew",
        "JTS",
        "recto",
        "Legal deed (moredet declaration)",
        "full",
    ),
    (
        11485,
        "11000/11485/PGPID11485_s1154_dudley_transcription.txt",
        "PGPID11485_c0.jpg",
        "ENA NS 45.14",
        "1818-03-23",
        "Hebrew, Judaeo-Arabic",
        "JTS",
        "recto",
        "Legal document (partnership)",
        "full",
    ),
    (
        11994,
        "11000/11994/PGPID11994_s1221_dudley_transcription.txt",
        "PGPID11994_c1.jpg",
        "ENA 4045.16",
        "1820–1825",
        "Judaeo-Arabic, Ladino",
        "JTS",
        "verso",
        "Letter (final section)",
        "full",
    ),
    (
        12887,
        "12000/12887/PGPID12887_s1154_dudley_transcription.txt",
        "PGPID12887_c0.jpg",
        "ENA NS 31.7",
        "1809-06-15",
        "Arabic, Hebrew",
        "JTS",
        "recto",
        "Engagement (shiddukhin) contract",
        "strip_prefix_ht",
    ),
    (
        16132,
        "16000/16132/PGPID16132_s1154_dudley_transcription.txt",
        "PGPID16132_c0.jpg",
        "T-S 13J4.23",
        "1801-06",
        "Hebrew",
        "CUL",
        "1r",
        "Investment partnership deed",
        "full",
    ),
    (
        16165,
        "16000/16165/PGPID16165_s1154_dudley_transcription.txt",
        "PGPID16165_c0.jpg",
        "T-S 6J2.34",
        "1766-11",
        "Hebrew",
        "CUL",
        "1r",
        "Debt acknowledgment deed",
        "stop_before_blank_block",
    ),
    (
        19244,
        "19000/19244/PGPID19244_s1154_dudley_transcription.txt",
        "PGPID19244_c0.jpg",
        "BL OR 5561B.25",
        "1815-08-07",
        "Aramaic, Hebrew",
        "BL/NLI",
        "Frag. 001r",
        "Investment partnership agreement",
        "full",
    ),
    (
        19853,
        "19000/19853/PGPID19853_s1154_dudley_transcription.txt",
        "PGPID19853_c0.jpg",
        "CUL Or.1081 2.32",
        "1798-03-20",
        "Hebrew",
        "CUL",
        "1r",
        "Legal deed",
        "strip_single_bracket",
    ),
    (
        27505,
        "27000/27505/PGPID27505_s1154_dudley_transcription.txt",
        "PGPID27505_c0.jpg",
        "Yevr. II A 1292 + AIU VII.D.99 + BL OR 12369.11",
        "1822-05",
        "Hebrew",
        "NLR/AIU/BL/NLI",
        "Frag. 001r",
        "Partnership dissolution deed",
        "full",
    ),
    (
        31284,
        "31000/31284/PGPID31284_s1154_dudley_transcription.txt",
        "PGPID31284_c0.jpg",
        "CUL Or.1081 2.49",
        "1802-04",
        "Judaeo-Arabic",
        "CUL",
        "1r",
        "Personal/commercial letter (with right margin)",
        "stop_at_verso",
    ),
]

HEADER_LINES = {
    "Recto",
    "Recto, right margin",
    ":Signatures",
    "Signatures:",
    "Verso (final section of letter)",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_transcription(raw: str, mode: str, pid: int) -> str:
    lines_in = raw.splitlines()
    out: list[str] = []
    seen_content = False
    blank_run = 0
    for ln in lines_in:
        s = ln.replace("\xa0", " ").strip()
        if mode == "stop_at_verso" and s.startswith("Verso"):
            break
        if mode == "stop_before_blank_block":
            if not s:
                if seen_content:
                    blank_run += 1
                    if blank_run >= 2:
                        break
                continue
            blank_run = 0
        if not s:
            continue
        if s in HEADER_LINES:
            continue
        s = s.replace("(!)", "")
        if mode == "strip_prefix_ht":
            s = s.replace("(הת)", "")
        if mode == "strip_single_bracket":
            s = s.replace("[א]", "א")
        s = re.sub(r"[ \t]+", " ", s).strip()
        if s:
            out.append(unicodedata.normalize("NFC", s))
            seen_content = True
    if not out:
        raise ValueError(f"PGPID {pid}: empty transcription after cleanup")
    return "\n".join(out) + "\n"


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []

    for pid, relpath, img_name, shelfmark, date_str, langs, lib, side_lbl, doc_type, mode in PAGES:
        txt_name = Path(relpath).name
        raw_txt = (raw_dir / txt_name).read_text(encoding="utf-8")
        cleaned = clean_transcription(raw_txt, mode, pid)

        src_img = raw_dir / "imgs" / img_name
        if not src_img.exists():
            raise FileNotFoundError(f"Missing image: {src_img}")
        img_bytes = src_img.read_bytes()
        with Image.open(src_img) as im:
            w, h = im.size

        page_id = f"pgpid{pid}_{side_lbl.lower().replace(' ', '_').replace('.', '')}"
        stem = f"{SOURCE}__{page_id}"
        dest_img = pages_dir / f"{stem}.jpg"
        dest_txt = pages_dir / f"{stem}.txt"
        dest_img.write_bytes(img_bytes)
        txt_bytes = cleaned.encode("utf-8")
        dest_txt.write_bytes(txt_bytes)

        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "image": str(dest_img),
                "image_sha256": sha256_bytes(img_bytes),
                "truth": str(dest_txt),
                "truth_sha256": sha256_bytes(txt_bytes),
                "truth_chars": len(cleaned.replace("\n", "")),
                "truth_lines": len(cleaned.splitlines()),
                "width": w,
                "height": h,
                "pgpid": pid,
                "shelfmark": shelfmark,
                "library": lib,
                "side": side_lbl,
                "document_date": date_str,
                "language": "he",
                "languages": langs,
                "document_type": doc_type,
                "era": f"{date_str} Ottoman Egypt (Cairo/Alexandria Geniza)",
                "era_bucket": "1800_1899" if date_str.startswith("18") else "1700_1799",
                "publication_city": "Cairo",
                "publication_country": "Egypt",
                "script": "Hebr",
                "modality": "handwriting",
                "item_url": PGP_DOC_URL.format(pgpid=pid),
                "reference_url": f"{PGP_RAW_BASE}/{relpath}",
                "collection": f"Princeton Geniza Project / {lib} ({shelfmark})",
                "licence": (
                    "Manuscript images (1766–1828) via CUDL/JTS Figgy/NLI IIIF; "
                    "PGP text transcriptions from princetongenizalab/pgp-text "
                    f"(rev {PGP_TEXT_REV[:12]}). Private evaluation only."
                ),
                "licence_permits_images": False,
                "publish_image": False,
                "contamination": "Pending CHURRO-DS audit (updated on freeze).",
                "convention": (
                    "Full manuscript side from CUDL/Figgy/NLI IIIF JPEG (1800 px wide). "
                    "Human scholarly transcription from Princeton Geniza Project `pgp-text` "
                    f"(rev {PGP_TEXT_REV[:12]}), diplomatic Hebrew/Judaeo-Arabic/Aramaic/Ladino "
                    "orthography preserved without modernizing or expanding abbreviations; "
                    "PGP structural headers and inline `(!)` markers stripped; NFC normalized."
                ),
                "data_source": (
                    "Princeton Geniza Project (princetongenizalab/pgp-text & pgp-metadata) "
                    "paired with CUDL/JTS Figgy/NLI IIIF scans"
                ),
                "kind": "18c–19c Ottoman Cairo Sephardic/Oriental cursive Geniza documents (1766–1828)",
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
