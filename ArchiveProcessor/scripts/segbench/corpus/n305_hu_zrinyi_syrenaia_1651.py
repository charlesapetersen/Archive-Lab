#!/usr/bin/env python3
"""Stage N305: 1651 Early Modern Hungarian printed book (Zrínyi Miklós, Adriai tengernek Syrenaia, Idilium I).

Source:
  Gróf Zrínyi Miklós, *Adriai tengernek Syrenaia* (Bécs [Vienna]: Kosmerovi Máte
  [Matthäus Cosmerovius], 1651; RMK I. 842, RMNy 2360).
  Full-color 200 DPI scan from the National Széchényi Library (OSZK) / Magyar
  Elektronikus Könyvtár (MEK-27673, explicitly marked "Nem jogvédett" / public domain):
    https://mek.oszk.hu/27600/27673/27673.pdf
  Selection: Complete *Idilium I* ("Az hól égy vadász violának kegyetlenségéröl panaszolkodik"),
  12 consecutive pages (PDF pp. 13-24, printed signatures [A1r]-[B2v], stanzas 1-71).
  Chosen over the canonical *Szigeti veszedelem* epic (*Obsidio Szigetiana*) to minimize
  memorization/exposure risk while capturing authentic 17th-century Hungarian antiqua
  typography with decorative borders, long-s (ſ), woodcut initial, and archaic orthography.

Language:
  Early Modern Hungarian in Latin script (ISO 639-3 `hun`, BCP-47 `hu-Latn`, coverage slot
  `hu-type-16c-18c-print`).

Truth:
  Orlovszky Géza (ed.), *Adriai tengernek syrénája, gróf Zrínyi Miklós* (párhuzamos
  forráskiadás, ELTE BTK Régi Magyar Irodalomtörténeti Tanszék / Gépeskönyv, Budapest, 1998):
    https://magyar-irodalom.elte.hu/gepesk/zrinyi/1651/tidil1.htm
  Kept conservatively at Tier 2 (`external-human-unreviewed`).

Mechanical transforms:
  - Mixed Windows-1250 / Windows-1252 decode of the 1998 HTML source:
    `0xe0` -> `à`, `0xe6` -> `æ`, `0x9c` -> `œ` (visually verified against scan [A1r]),
    all remaining bytes decoded via `windows-1250`.
  - Strip `<HEAD>...</HEAD>` (avoids duplicated `[A1r]` title marker).
  - Convert `<BR>` and `</P>` to newlines, strip remaining HTML tags, unescape entities.
  - Split strictly on `[A1r]`..`[B2v]` folio markers (12 sections).
  - Collapse horizontal whitespace per line, strip blank lines, NFC-normalize.
  - Fix single 1998 HTML OCR/typo `7l.` -> `71.` on folio `[B2v]` (verified visually on PDF p. 24).
  - Assert zero leftover `<`, `>`, `[`, `]`, or raw HTML tags.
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
import urllib.request
from typing import Any

from PIL import Image

STRATUM = "N305"
SOURCE = "oszk-mek-27673-zrinyi-syrenaia-1651"
MEK_CATALOG_URL = "https://mek.oszk.hu/27600/27673/"
PDF_URL = "https://mek.oszk.hu/27600/27673/27673.pdf"
EXPECTED_PDF_SHA256 = "963a75fbf717dfce6769eb20f1d8773b626c4ed9527ed600ed5bf78856206b24"
HTML_URL = "https://magyar-irodalom.elte.hu/gepesk/zrinyi/1651/tidil1.htm"
EXPECTED_HTML_SHA256 = "6ba554ef0c8216d5c5f6d4747e9b2bd8c919c09b7de7640b724e2ca08e93c4b9"
EDITION_URL = "https://magyar-irodalom.elte.hu/gepesk/zrinyi/"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"
RENDER_DPI = 200

# (pdf_page, folio)
PAGES: list[tuple[int, str]] = [
    (13, "A1r"),
    (14, "A1v"),
    (15, "A2r"),
    (16, "A2v"),
    (17, "A3r"),
    (18, "A3v"),
    (19, "A4r"),
    (20, "A4v"),
    (21, "B1r"),
    (22, "B1v"),
    (23, "B2r"),
    (24, "B2v"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_file(path: pathlib.Path, url: str, expected_sha256: str) -> str:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        tmp = path.with_suffix(path.suffix + ".part")
        with urllib.request.urlopen(req, timeout=120) as r, tmp.open("wb") as f:
            for chunk in iter(lambda: r.read(1024 * 1024), b""):
                f.write(chunk)
        tmp.replace(path)
    digest = sha256_file(path)
    if digest != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {path}: got {digest}, expected {expected_sha256}")
    return digest


def decode_mixed_cp1250(raw: bytes) -> str:
    out: list[str] = []
    for byte in raw:
        if byte == 0xE0:
            out.append("à")
        elif byte == 0xE6:
            out.append("æ")
        elif byte == 0x9C:
            out.append("œ")
        else:
            out.append(bytes([byte]).decode("windows-1250"))
    return "".join(out)


def parse_folio_texts(raw_html: bytes) -> dict[str, str]:
    text = decode_mixed_cp1250(raw_html)
    text = re.sub(r"<HEAD>.*?</HEAD>", "", text, flags=re.S | re.I)
    text = re.sub(r"<BR\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</P>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = htmllib.unescape(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    parts = re.split(r"\[([A-Za-z]+[0-9]+[rv])\]", text)
    folios: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        folio = parts[i]
        body = parts[i + 1]
        lines = [re.sub(r"[\t ]+", " ", ln).strip() for ln in body.split("\n")]
        lines = [ln for ln in lines if ln]
        if folio == "B2v":
            # Verified against PDF page 24 ([B2v]): stanza number is printed "71.",
            # typed as "7l." in the 1998 HTML.
            lines = ["71." if ln == "7l." else ln for ln in lines]
        clean = unicodedata.normalize("NFC", "\n".join(lines))
        for bad in ("<", ">", "[", "]"):
            if bad in clean:
                raise ValueError(f"Unexpected markup char {bad!r} in folio {folio}")
        if folio in folios:
            raise ValueError(f"Duplicate folio marker {folio}")
        folios[folio] = clean
    return folios


def render_page(pdf_path: pathlib.Path, page_no: int, out_png: pathlib.Path) -> tuple[int, int]:
    tmp_prefix = out_png.with_suffix("")
    # pdftoppm writes <prefix>-<page>.png when using -singlefile? Use -singlefile -> <prefix>.png
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-r",
            str(RENDER_DPI),
            "-f",
            str(page_no),
            "-l",
            str(page_no),
            "-singlefile",
            str(pdf_path),
            str(tmp_prefix),
        ],
        check=True,
    )
    with Image.open(out_png) as im:
        return im.size


def stage(work_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    pdf_path = work_dir / "27673.pdf"
    html_path = work_dir / "tidil1.htm"
    pdf_sha = ensure_file(pdf_path, PDF_URL, EXPECTED_PDF_SHA256)
    html_sha = ensure_file(html_path, HTML_URL, EXPECTED_HTML_SHA256)

    folios = parse_folio_texts(html_path.read_bytes())
    expected_folios = [f for _, f in PAGES]
    if list(folios.keys()) != expected_folios:
        raise ValueError(f"Unexpected folio list: {list(folios.keys())} vs {expected_folios}")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    collection = "OSZK MEK-27673 (RMK I. 842 / RMNy 2360); ELTE BTK Gépeskönyv (Orlovszky 1998)"
    licence = (
        "Public domain (1651 Vienna printed book; OSZK MEK-27673 explicitly notes "
        "'Nem jogvédett'); scholarly web transcription by Orlovszky Géza (ELTE BTK, 1998)."
    )
    convention = (
        "Diplomatic edition of the 1651 Vienna print (Orlovszky Géza, ELTE BTK, 1998): "
        "long-s (ſ) normalized to s; 17c ring-accented ů/ő transcribed as ü/ö; printed "
        "catchwords (e.g. '6. Az', '30. Tud-', 'IDI-') and gathering signatures ('A', 'B') "
        "omitted; minor print-vs-transcription accent variances (e.g. 'mindenhato' vs "
        "'mindenható', 'Solymotis' vs 'Sólymotis') retained as published. Single HTML typo "
        "'7l.' fixed to '71.' on [B2v] (verified on PDF p. 24). Conservatively Tier 2."
    )
    contamination = (
        "Non-canonical baroque pastoral poem (Idilium I, 71 stanzas) selected instead of "
        "the widely mirrored Szigeti veszedelem epic (Obsidio Szigetiana); verified via "
        "pinned CHURRO-DS streaming overlap audit."
    )

    records: list[dict[str, Any]] = []
    for pdf_page, folio in PAGES:
        page_id = f"zrinyi_1651_{folio}"
        png_path = pages_dir / f"{SOURCE}__{page_id}.png"
        txt_path = pages_dir / f"{SOURCE}__{page_id}.txt"

        w, h = render_page(pdf_path, pdf_page, png_path)
        txt = folios[folio]
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rec = {
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": EDITION_URL,
            "era": "1651",
            "folio": folio,
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{PDF_URL}#page={pdf_page}",
            "item_url": f"{MEK_CATALOG_URL}#page={pdf_page}",
            "kind": "17th-century printed Hungarian book (baroque antiqua poetry with borders)",
            "language": "Hungarian",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": pdf_page - 12,
            "publish_image": False,
            "reference_html_sha256": html_sha,
            "reference_title": f"Zrínyi Miklós, Adriai tengernek Syrenaia (1651), Idilium I, [{folio}]",
            "reference_url": f"{HTML_URL}#{folio}",
            "script": "Latn",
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
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/hu-zrinyi-1651",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
