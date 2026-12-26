#!/usr/bin/env python3
"""Stage N369: USS Essex (3rd Rate, 6 Guns) Log Book #1 (1876–1877).

Closes Tier 1.a slot ``en-hw-maritime-logbooks-18c-19c`` (18c–19c British & US
ship logbooks, whaling journals & weather registers, 1750–1900) with 12 clean,
multi-officer handwritten narrative daily-event pages spanning October 1876
through March 1877 (first cruise of the Donald McKay-designed *USS Essex*,
Commander Winfield Scott Schley, U.S. Navy, from Boston Navy Yard via the
Delaware River and Hampton Roads to Vera Cruz, Mexico).

Sources:
- Images: Internet Archive ``LogBookOfTheUssEssexOctober31876-March311877``
  (600 DPI original scans, fetched at ``_w2048.jpg`` leaf resolution, resized
  to max-edge 2048 px RGB JPEG q90).
- Transcriptions: Internet Archive
  ``LogBookOfTheUssEssexOctober31876-March3118771Transcription``
  (``USSEssexLogBook1Transcription.pdf``, 2.4 MB born-digital Text PDF,
  transcribed by Ann Merriman & Christopher Olson, Maritime Heritage Minnesota,
  2011; CC BY-NC-ND 4.0 scholarly resource; ``publish_image=false``).

Alignment & GT policy (Tier 2 reference, external-human-unreviewed):
- Exact page offset verified visually on all 12 pages via header contact sheet:
  ``ia_leaf = tx_pdf_page + 2`` (12/12 dates match exactly).
- All 12 selected pages have zero editorial bracket expansions (``[``/``]``).
- Deterministic extraction via ``pdftotext -f P -l P`` with header/footer
  re-ordered strictly to visual top-to-bottom order (``under the command of ...
  , U. S. Navy.``, date line, ``RECORD OF THE MISCELLANEOUS EVENTS OF THE DAY.``,
  body watches and officer signatures verbatim, ``Examined and found to be
  correct.``, Navigator line).
- NFC normalized; original spelling, punctuation, compass bearings, and minor
  human transcriber quirks retained verbatim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import unicodedata
from PIL import Image

STRATUM = "N369"
SOURCE = "en-uss-essex-logbook-1876"
ORIG_IA_URL = "https://archive.org/details/LogBookOfTheUssEssexOctober31876-March311877"
TX_IA_URL = "https://archive.org/details/LogBookOfTheUssEssexOctober31876-March3118771Transcription"
TX_PDF_URL = "https://archive.org/download/LogBookOfTheUssEssexOctober31876-March3118771Transcription/USSEssexLogBook1Transcription.pdf"
MAX_EDGE = 2048
JPEG_QUALITY = 90

LICENCE = (
    "Images: Internet Archive LogBookOfTheUssEssexOctober31876-March311877 "
    "(CC BY-NC-ND 3.0; original U.S. Navy logbook). Transcription: Maritime "
    "Heritage Minnesota, Ann Merriman & Christopher Olson (2011), Internet "
    "Archive LogBookOfTheUssEssexOctober31876-March3118771Transcription "
    "(CC BY-NC-ND 4.0 scholarly use; private evaluation only, "
    "publish_image=false, licence_permits_images=false)."
)

CONVENTION = (
    "Verbatim line-by-line transcription extracted deterministically from "
    "USSEssexLogBook1Transcription.pdf (pdftotext) for 12 zero-bracket "
    "narrative daily-event pages (tx pp. 39–359, ia_leaf = tx_page + 2). "
    "Printed boilerplate header re-ordered to visual top-to-bottom order "
    "('under the command of Commander W. Scott Schley, U. S. Navy.', date, "
    "'RECORD OF THE MISCELLANEOUS EVENTS OF THE DAY.') and bottom lines "
    "ordered 'Examined and found to be correct.' then Navigator signature. "
    "Original spelling, punctuation, compass bearings, watch signatures, and "
    "minor human transcriber artifacts retained verbatim; Unicode NFC "
    "(Tier 2 external-human-unreviewed)."
)

# (tx_pdf_page, ia_leaf, doc_date, kind_summary)
PAGES = [
    (39, 41, "1876-10-18", "USS Essex logbook, Wed Oct 18, 1876 — Boston Harbor, draft, absent crewman (3 hands)"),
    (55, 57, "1876-10-25", "USS Essex logbook, Wed Oct 25, 1876 — Martha's Vineyard Sound, Holmes Hole anchor, crank pin"),
    (73, 75, "1876-11-03", "USS Essex logbook, Fri Nov 3, 1876 — Delaware River / League Island watches (4 hands)"),
    (98, 100, "1876-11-16", "USS Essex logbook, Thu Nov 16, 1876 — distilling, quarters & daily watches"),
    (131, 133, "1876-12-02", "USS Essex logbook, Sat Dec 2, 1876 — winter weather, tide & boiler watches"),
    (151, 153, "1876-12-12", "USS Essex logbook, Tue Dec 12, 1876 — fog, small-arms & single-sticks drill, signals"),
    (191, 193, "1877-01-01", "USS Essex logbook, Mon Jan 1, 1877 — New Year's Day watches, steam & bunker temps"),
    (221, 223, "1877-01-16", "USS Essex logbook, Tue Jan 16, 1877 — squalls, moderate sea & banked fires"),
    (259, 261, "1877-02-04", "USS Essex logbook, Sun Feb 4, 1877 — overcast gale, tide & engine watches"),
    (291, 293, "1877-02-19", "USS Essex logbook, Mon Feb 19, 1877 — great guns drill, Marine Guard, survey of beef (5 hands)"),
    (317, 319, "1877-03-04", "USS Essex logbook, Sun Mar 4, 1877 — clear weather, heavy dew & moonlit watches"),
    (359, 361, "1877-03-25", "USS Essex logbook, Sun Mar 25, 1877 — moderate NNW gale, squalls & rough sea"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_clean_page_text(pdf_path: pathlib.Path, tx_page: int) -> tuple[str, int]:
    raw = subprocess.check_output(
        ["pdftotext", "-f", str(tx_page), "-l", str(tx_page), str(pdf_path), "-"]
    ).decode("utf-8", "replace")
    if "[" in raw or "]" in raw:
        raise ValueError(f"Unexpected editorial bracket in tx page {tx_page}")

    raw_lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.replace("\x0c", "").splitlines()]
    lines = [ln for ln in raw_lines if ln]

    cmd_line = None
    usn_seen = False
    date_line = None
    record_idx = None
    for i, ln in enumerate(lines):
        if ln.startswith("under the command of"):
            cmd_line = ln
        elif ln in (", U. S. Navy.", ", U. S. Navy,", ", U.S. Navy."):
            usn_seen = True
        elif ln == "RECORD OF THE MISCELLANEOUS EVENTS OF THE DAY.":
            record_idx = i
            break
        elif date_line is None and re.search(r"187[67]", ln):
            date_line = re.sub(r"\s+,", ",", ln)

    if not cmd_line or not date_line or record_idx is None:
        raise ValueError(
            f"Header parse failed on tx p.{tx_page}: cmd={cmd_line!r}, date={date_line!r}, record_idx={record_idx}"
        )

    header = [
        f"{cmd_line}, U. S. Navy." if usn_seen and not cmd_line.endswith("Navy.") else cmd_line,
        date_line,
        "RECORD OF THE MISCELLANEOUS EVENTS OF THE DAY.",
    ]

    # Collect body + footer
    tail = lines[record_idx + 1 :]
    examined_line = None
    nav_parts = []
    body = []
    for ln in tail:
        if ln.startswith("Examined and found to be correct"):
            examined_line = ln
        elif ln == "Navigator." or re.match(r"^(Asa Walker|John Schouler|Asa\s+Walker)", ln):
            nav_parts.append(ln)
        elif ln.startswith(", U. S. Navy"):
            continue
        else:
            body.append(ln)

    out_lines = header + body
    if examined_line:
        out_lines.append(examined_line)
    if nav_parts:
        out_lines.append(" ".join(nav_parts))

    # Normalize NFC
    out_lines = [unicodedata.normalize("NFC", ln.strip()) for ln in out_lines if ln.strip()]
    text = "\n".join(out_lines) + "\n"
    return text, len(out_lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache-dir",
        type=pathlib.Path,
        default=pathlib.Path.home()
        / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1-uss-essex-1876",
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path.home()
        / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1-uss-essex-1876/stage",
    )
    args = ap.parse_args()

    pdf_path = args.cache_dir / "USSEssexLogBook1Transcription.pdf"
    raw_dir = args.cache_dir / "raw_leaves"
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)

    tx_pdf_sha = sha256_file(pdf_path)
    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    pairs = []
    manifest_rows = []
    total_chars = 0
    total_lines = 0
    digest_h = hashlib.sha256()

    for tx_page, ia_leaf, doc_date, kind_summary in PAGES:
        src_img = raw_dir / f"leaf_{ia_leaf:03d}_{doc_date}.jpg"
        if not src_img.is_file():
            raise FileNotFoundError(src_img)

        text, n_lines = extract_clean_page_text(pdf_path, tx_page)
        text_bytes = text.encode("utf-8")

        page_id = f"essex_b1_p{tx_page:03d}_n{ia_leaf:03d}"
        out_base = f"{SOURCE}__{page_id}"
        out_img = pages_dir / f"{out_base}.jpg"
        out_txt = pages_dir / f"{out_base}.txt"

        with Image.open(src_img) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            scale = min(1.0, MAX_EDGE / max(w, h))
            if scale < 1.0:
                rgb = rgb.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
            rw, rh = rgb.size
            rgb.save(out_img, format="JPEG", quality=JPEG_QUALITY, optimize=True)

        out_txt.write_bytes(text_bytes)
        img_sha = sha256_file(out_img)
        src_img_sha = sha256_file(src_img)
        txt_sha = sha256_bytes(text_bytes)
        n_chars = len(text.rstrip("\n"))

        digest_h.update(f"{out_base}:{img_sha}:{txt_sha}\n".encode("utf-8"))
        total_chars += n_chars
        total_lines += n_lines

        pairs.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "language": "English",
            "script": "Latn",
            "image": f"pages/{out_base}.jpg",
            "truth": f"pages/{out_base}.txt",
            "text": text.rstrip("\n"),
            "image_sha256": img_sha,
            "source_image_sha256": src_img_sha,
            "truth_sha256": txt_sha,
            "reference_pdf_sha256": tx_pdf_sha,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "width": rw,
            "height": rh,
        })

        manifest_rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "language": "English",
            "script": "Latn",
            "doc_type": "handwriting",
            "document_date": doc_date,
            "era": "19c U.S. Navy ship logbook (1876–1877)",
            "kind": kind_summary,
            "collection": (
                "Log Book of the USS Essex, October 3, 1876 – March 31, 1877 (#1), "
                "Maritime Heritage Minnesota (Ann Merriman & Christopher Olson, 2011), "
                "Internet Archive."
            ),
            "source_work": (
                f"USS Essex Log Book #1 — {doc_date} "
                f"(tx p.{tx_page}, IA leaf n{ia_leaf})"
            ),
            "source_page": f"tx p.{tx_page} / IA leaf n{ia_leaf}",
            "source_filename": f"{out_base}.jpg",
            "image": f"pages/{out_base}.jpg",
            "truth": f"pages/{out_base}.txt",
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "reference_pdf_sha256": tx_pdf_sha,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "width": rw,
            "height": rh,
            "edition_url": ORIG_IA_URL,
            "item_url": f"{ORIG_IA_URL}/page/n{ia_leaf}",
            "image_url": (
                f"https://archive.org/download/LogBookOfTheUssEssexOctober31876-March311877"
                f"/page/n{ia_leaf}_w2048.jpg"
            ),
            "reference_url": TX_IA_URL,
            "reference_pdf_url": TX_PDF_URL,
            "publication_city": "Atlantic Ocean / North Atlantic Station (Boston to Vera Cruz)",
            "publication_country": "US",
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "gt_origin": "external-human-unreviewed",
            "convention": CONVENTION,
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit "
                "(metadata, passage, exact image SHA-256, held-out perceptual)."
            ),
        })

    draw_sha256 = digest_h.hexdigest()
    pairs_path = args.out / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in pairs) + "\n",
        encoding="utf-8",
    )
    manifest_path = args.out / "manifest-rows.jsonl"
    manifest_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )

    summary = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(PAGES),
        "total_lines": total_lines,
        "total_chars": total_chars,
        "draw_sha256": draw_sha256,
        "source_pairs_sha256": sha256_file(pairs_path),
        "tx_pdf_sha256": tx_pdf_sha,
    }
    (args.out / "stage-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
