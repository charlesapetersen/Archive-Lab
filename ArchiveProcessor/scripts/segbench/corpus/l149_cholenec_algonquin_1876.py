#!/usr/bin/env python3
"""Deterministic extractor and stager for L149 (Algonquin, Cholenec 1876).

Source:
  Pierre Cholenec, *Catherine Tekakouita* (traduction algonquine, trans.
  Jean-André Cuoq), Tiohtià:ke / Montreal: J. Chapleau et Fils, 1876.
  BAnQ digitization on Wikimedia Commons:
    File:Cholenec - Catherine Tekakouita, trad algonquine,1876.djvu
  Two-contributor Validated (q=4) ProofreadPage transcriptions on
  multilingual Wikisource (wikisource.org).

Draw:
  40 consecutive Validated (q=4) body pages: DjVu pages 5–44 (printed pp. 3–42).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
from PIL import Image

STRATUM = "L149"
SOURCE = "wikisource-cholenec-algonquin-1876"
EXPECTED_DJVU_SHA256 = "0d83e8aaf05468daf0cd62cef451ffcd9d04b0077bb3864730b15b023b280fb1"
COMMONS_DJVU_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/d/d5/"
    "Cholenec_-_Catherine_Tekakouita%2C_trad_algonquine%2C1876.djvu"
)
COMMONS_ITEM_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:Cholenec_-_Catherine_Tekakouita,_trad_algonquine,1876.djvu"
)
PAGE_RANGE = list(range(5, 45))  # DjVu pages 5..44 (printed pp. 3..42), 40 pages


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def extract_wikitext_page(wikitext: str) -> str:
    """Deterministically extract plain NFC page text from ProofreadPage wikitext."""
    # Remove header/footer <noinclude> blocks and <nowiki/> markers.
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<nowiki\s*/>", "", text)

    # Remove decorative horizontal rule template.
    text = re.sub(r"\{\{---\}\}", "", text)

    # Expand page-break hyphenation and errata templates to printed form (arg 1).
    text = re.sub(r"\{\{Hyphenate\|([^|}]*)(?:\|[^}]*)?\}\}", r"\1", text)
    text = re.sub(r"\{\{Errata\|([^|}]*)(?:\|[^}]*)?\}\}", r"\1", text)

    # Iteratively unwrap simple formatting templates (innermost first).
    for _ in range(6):
        prev = text
        text = re.sub(r"\{\{(?:center|c|sc|right)\|([^{}]*)\}\}", r"\1", text)
        text = re.sub(r"\{\{size\|[^|{}]*\|([^{}]*)\}\}", r"\1", text)
        if text == prev:
            break

    # Strip bold/italic wikitext quotes.
    text = re.sub(r"'''(.*?)'''", r"\1", text, flags=re.S)
    text = re.sub(r"''(.*?)''", r"\1", text, flags=re.S)

    # Verify zero residual template or tag markup.
    if "{{" in text or "}}" in text or "<" in text or ">" in text:
        raise ValueError(f"Residual markup found in extracted text: {text[:200]!r}")

    # Normalize whitespace and Unicode NFC.
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.replace("\r\n", "\n").split("\n")]
    out_lines: list[str] = []
    blank_run = 0
    for ln in lines:
        if not ln:
            blank_run += 1
            if blank_run == 1 and out_lines:
                out_lines.append("")
        else:
            blank_run = 0
            out_lines.append(ln)
    while out_lines and not out_lines[-1]:
        out_lines.pop()

    result = unicodedata.normalize("NFC", "\n".join(out_lines) + "\n")
    return result


def render_djvu_page_png(djvu_path: Path, page_num: int, out_png: Path) -> tuple[int, int]:
    """Render a single DjVu page deterministically to PNG via ddjvu + Pillow."""
    with tempfile.NamedTemporaryFile(suffix=".ppm", delete=False) as tf:
        ppm_path = Path(tf.name)
    try:
        subprocess.run(
            ["ddjvu", "-format=ppm", f"-page={page_num}", str(djvu_path), str(ppm_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        with Image.open(ppm_path) as im:
            im.load()
            width, height = im.size
            im.save(out_png, format="PNG", compress_level=6)
        return width, height
    finally:
        if ppm_path.exists():
            ppm_path.unlink()


def load_api_pages(meta_dir: Path) -> dict[int, dict]:
    pages: dict[int, dict] = {}
    for fn in ("pages_1_27.json", "pages_28_54.json"):
        data = json.loads((meta_dir / fn).read_text(encoding="utf-8"))
        for p in data["query"]["pages"].values():
            num = int(p["title"].rsplit("/", 1)[-1])
            pages[num] = p
    return pages


def stage(djvu_path: Path, meta_dir: Path, stage_dir: Path) -> None:
    actual_djvu_sha = sha256_file(djvu_path)
    if actual_djvu_sha != EXPECTED_DJVU_SHA256:
        raise ValueError(f"DjVu SHA-256 mismatch: {actual_djvu_sha} != {EXPECTED_DJVU_SHA256}")

    api_pages = load_api_pages(meta_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for num in PAGE_RANGE:
        p = api_pages[num]
        quality = p.get("proofread", {}).get("quality")
        if quality != 4:
            raise ValueError(f"Page {num} is not Validated (quality={quality})")
        rev = p["revisions"][0]
        revid = int(rev["revid"])
        wikitext = rev["slots"]["main"]["*"]
        truth = extract_wikitext_page(wikitext)

        page_id = f"p{num:03d}"
        png_path = pages_dir / f"{SOURCE}__{page_id}.png"
        txt_path = pages_dir / f"{SOURCE}__{page_id}.txt"

        width, height = render_djvu_page_png(djvu_path, num, png_path)
        txt_path.write_text(truth, encoding="utf-8")

        printed_page = num - 2
        row = {
            "collection": (
                "Catherine Tekakouita (traduction algonquine), Pierre Cholenec, "
                "trans. Jean-André Cuoq, J. Chapleau et Fils, Tiohtià:ke / Montreal, 1876 "
                "(BAnQ / Multilingual Wikisource)"
            ),
            "contamination": (
                "Public historical 1876 Algonquin biography (multilingual Wikisource, "
                "q4 validated). See the L149 pinned CHURRO-DS audit."
            ),
            "convention": (
                "Printed late-19th-century Algonquin (Anicinâbemowin) prose in historical "
                "Sulpician/Cuoq orthography (preserving the printed '8' glyph for /w/, "
                "diacritics, and original punctuation). Omit running page-number headers "
                "and decorative rules. Retain page-end hyphen fragments as printed on each "
                "page via deterministic extraction of pinned q4 Validated ProofreadPage "
                "revisions. NFC-normalized."
            ),
            "document_date": "1876",
            "document_type": "printed biography",
            "era": "Late 19th-century North America (1876)",
            "height": height,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{COMMONS_DJVU_URL}#page={num}",
            "item_url": f"{COMMONS_ITEM_URL}?page={num}",
            "kind": "Printed Algonquin historical biography",
            "language": "Algonquin",
            "licence": (
                "Public Domain (1876 J. Chapleau et Fils Montreal imprint via BAnQ / "
                "Wikimedia Commons). Wikisource contributors, pinned q4 Validated "
                "revisions under CC BY-SA 4.0."
            ),
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": printed_page,
            "publication_city": "Montreal",
            "publication_country": "Canada",
            "publish_image": False,
            "reference_quality": 4,
            "reference_revision": revid,
            "reference_url": f"https://wikisource.org/wiki/Special:PermanentLink/{revid}",
            "script": "Latn",
            "source": SOURCE,
            "source_djvu_page": num,
            "source_djvu_sha256": EXPECTED_DJVU_SHA256,
            "stratum": STRATUM,
            "truth_chars": len(truth.strip()),
            "truth_lines": len([ln for ln in truth.splitlines() if ln.strip()]),
            "truth_sha256": sha256_file(txt_path),
            "width": width,
        }
        rows.append(row)

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {len(rows)} pages ({total_chars:,} chars) -> {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--djvu",
        type=Path,
        default=Path.home()
        / "Library/Caches/ArchiveSuiteRehearsal/fetched/alq-cholenec-djvu"
        / "Cholenec_-_Catherine_Tekakouita__trad_algonquine_1876.djvu",
    )
    ap.add_argument(
        "--meta-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/alq-cholenec-meta",
    )
    ap.add_argument(
        "--stage-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/stage-l149-algonquin",
    )
    args = ap.parse_args()
    stage(args.djvu, args.meta_dir, args.stage_dir)


if __name__ == "__main__":
    main()
