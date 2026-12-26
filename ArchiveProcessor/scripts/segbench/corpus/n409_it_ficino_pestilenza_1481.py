#!/usr/bin/env python3
"""Stage N409: Marsilio Ficino, Consiglio contro la pestilenza (Florence, 1481).

Closes Tier 1.a Italian slot ``it-type-incunabula-15c`` (15c Italian vernacular
incunabula, Venetian/Florentine roman & gothic type) with 12 clean, spotless,
zero-marginalia, single-column pure-prose pages (13,206 chars) spanning
signatures ``a8v`` through ``f4v`` of the first edition printed at the convent
press of San Jacopo di Ripoli, Florence, August 1481.

Sources:
- Images: Wikimedia Commons DjVu
  ``Consiglio_contro_la_pestilenza,_1481_-_BEIC_IE4599373.djvu``
  (28,479,398 bytes, SHA-1 ``6df65f252587058558b5d5db0f93fdbfe340f26c``,
  122 pages, Public Domain; BEIC digital library IE4599373).
- Transcriptions: Italian Wikisource
  ``Indice:Consiglio contro la pestilenza, 1481 - BEIC IE4599373.djvu``
  (all 12 selected pages double-proofread ``pagequality level="4"`` by human
  editors, CC BY-SA 4.0).

GT policy (Tier 2 reference, external-human-unreviewed):
- Normalized-diplomatic 15c Florentine Italian transcription per ``it.wikisource``
  ``level="4"`` conventions: original 1481 orthography, ``u/v`` usage,
  ``&`` ampersand, Renaissance Latinisms (``decto``, ``socto``, ``facta``,
  ``maxime``, ``luogho``), and original punctuation are preserved. Long-s (``ſ``)
  is standardized to ``s``, bracketed nasal/abbreviation expansions
  (``[n]``, ``[m]``, ``[er]``, etc.) are unwrapped to full letters, template
  wrappers (``AutoreCitato``, ``wl``, ``Ct``, ``no rientro``, ``noindent``) are
  stripped to visible text, and bottom signature marks inside ``<noinclude>``
  (``c ii``, ``c iii``, ``e i``, ``e iiii``) are excluded consistently.
  Unicode NFC normalized.
- Visual pixel checks of every selected rendered PNG confirmed exact page/text
  alignment, zero handwritten marginalia, and applied one verified micro-fix:
    1. p079 (sig. e4r, line 2): Wikisource typo ``o infieme de roctori`` ->
       printed ``o insieme de roctori`` (long-s ``ſ``, not ``f``).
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

STRATUM = "N409"
SOURCE = "it-ficino-pestilenza-1481"
WORK_URL = "https://commons.wikimedia.org/wiki/File:Consiglio_contro_la_pestilenza,_1481_-_BEIC_IE4599373.djvu"
WS_INDEX_URL = "https://it.wikisource.org/wiki/Indice:Consiglio_contro_la_pestilenza,_1481_-_BEIC_IE4599373.djvu"
DJVU_NAME = "Consiglio_contro_la_pestilenza_1481.djvu"
LICENCE = (
    "Images: Public domain 1481 incunabulum digitized by BEIC (IE4599373) via Wikimedia Commons "
    "(publish_image=false conservatively); Transcription: Italian Wikisource pagequality level=4 (CC BY-SA 4.0)."
)

# (djvu_page, sig_label, topic)
PAGES = [
    (24, "a8v", "Regimen, air quality, and citations of Avicenna and Hippocrates"),
    (30, "b3v", "Pestilence pills of aloe, myrrh, and saffron (Avicenna & Averroes)"),
    (42, "c1v", "Aromatic woods, fire, and talismanic remedies (Raimondo Lullo & Averroes)"),
    (43, "c2r", "Planetary conjunctions, seasons, and pestilence (Rhazes)"),
    (45, "c3r", "Early treatment and recipe for scorpion oil"),
    (51, "c6r", "Bloodletting quantities and cordial plasters"),
    (69, "d7r", "Electuaries of Armenian bole, pearls, jacinths, and emeralds"),
    (70, "d7v", "Distinction between terra sigillata and Armenian bole (Galen)"),
    (73, "e1r", "Cooling barley water remedies and opening of Chapter 9 (surgery)"),
    (79, "e4r", "Timing of caustics and surgical precautions"),
    (83, "e6r", "Temperate poultices of marshmallow, barley flour, and camomile"),
    (96, "f4v", "Strong caustics using dried figs, cantharides, and quicklime"),
]

# Visually verified micro-corrections against rendered DjVu scans.
PAGE_FIXES = {
    79: [("o infieme de roctori", "o insieme de roctori")],
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_ws_text(raw_wikitext: str, page_num: int) -> str:
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw_wikitext, flags=re.S)
    body = re.sub(r"\{\{AutoreCitato\|[^|}]*\|([^}]+)\}\}", r"\1", body)
    body = re.sub(r"\{\{wl\|[^|}]*\|([^}]+)\}\}", r"\1", body)
    body = re.sub(r"\{\{[Cc]t\|([^}]+)\}\}", r"\1", body)
    body = re.sub(r"\{\{(?:no rientro|noindent)\}\}", "", body)
    body = re.sub(r"\[([a-zA-Z]+)\]", r"\1", body)
    if re.search(r"[{}\[\]<>]", body):
        raise ValueError(f"Unexpected markup remaining on p{page_num:03d}: {body[:200]}")
    for old, new in PAGE_FIXES.get(page_num, []):
        if old not in body:
            raise ValueError(f"Expected substring {old!r} not found on p{page_num:03d}")
        body = body.replace(old, new, 1)
    body = re.sub(r"[ \t]+", " ", body)
    body = "\n".join(line.strip() for line in body.splitlines())
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return unicodedata.normalize("NFC", body)


def render_djvu_page(djvu_path: pathlib.Path, page_num: int, out_pnm: pathlib.Path) -> None:
    subprocess.run(
        ["ddjvu", "-format=pnm", f"-page={page_num}", str(djvu_path), str(out_pnm)],
        check=True,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/it-type-incunabula-15c/raw"),
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/it-type-incunabula-15c/stage-N409"),
    )
    ap.add_argument("--max-edge", type=int, default=2048)
    args = ap.parse_args()

    ws_path = args.cache / "ws_pages.json"
    djvu_path = args.cache / DJVU_NAME
    if not ws_path.is_file():
        raise FileNotFoundError(f"Missing {ws_path}")
    if not djvu_path.is_file():
        raise FileNotFoundError(f"Missing {djvu_path}")

    ws_data = json.loads(ws_path.read_text(encoding="utf-8"))

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = args.out / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for page_num, sig, topic in PAGES:
        entry = ws_data[str(page_num)]
        if entry.get("quality") != 4:
            raise ValueError(f"Page {page_num} is not quality=4 (got {entry.get('quality')})")
        gt_text = extract_ws_text(entry["content"], page_num)

        page_id = f"{sig}_p{page_num:03d}"
        img_name = f"{SOURCE}__{page_id}.jpg"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        pnm_path = tmp_dir / f"p{page_num:03d}.pnm"
        render_djvu_page(djvu_path, page_num, pnm_path)
        with Image.open(pnm_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if max(w, h) > args.max_edge:
                scale = args.max_edge / max(w, h)
                rgb = rgb.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
            rgb.save(img_out, format="JPEG", quality=90, optimize=True)
            width, height = rgb.size
        pnm_path.unlink(missing_ok=True)

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text)
        total_chars += chars
        lines = len(gt_text.splitlines())

        ws_url = (
            "https://it.wikisource.org/wiki/"
            f"Pagina:Consiglio_contro_la_pestilenza,_1481_-_BEIC_IE4599373.djvu/{page_num}"
        )
        rows.append(
            {
                "collection": (
                    "BEIC Digital Library (IE4599373) via Wikimedia Commons DjVu; "
                    "transcription via Italian Wikisource pagequality level=4 (CC BY-SA 4.0)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Normalized-diplomatic 15c Florentine Italian transcription from it.wikisource "
                    "double-proofread level=4 edition. Original 1481 orthography, u/v usage, '&', "
                    "and punctuation preserved; long-s (ſ) standardized to s; bracketed abbreviation "
                    "expansions unwrapped; signature marks inside <noinclude> excluded consistently; "
                    "NFC normalized. One pixel-verified micro-fix applied (p079: infieme->insieme)."
                ),
                "doc_type": "print",
                "document_date": "1481",
                "edition_url": WORK_URL,
                "era": "15c Italian vernacular incunabula (1481, San Jacopo di Ripoli, Florence, roman type)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": WORK_URL,
                "item_url": WORK_URL,
                "kind": f"15c Italian vernacular incunable — Consiglio contro la pestilenza, sig. {sig} ({topic})",
                "language": "Italian",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Florence",
                "publication_country": "Italy",
                "publish_image": False,
                "reference_url": ws_url,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"sig. {sig} (BEIC IE4599373 / it.ws djvu/{page_num})",
                "source_work": "Consiglio contro la pestilenza (Marsilio Ficino, Firenze: San Jacopo di Ripoli, 1481)",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": lines,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:10s} | {width}x{height} | {chars:4d} chars | {gt_text[:52]}")

    try:
        tmp_dir.rmdir()
    except OSError:
        pass

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
