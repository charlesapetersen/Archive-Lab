#!/usr/bin/env python3
"""Stage N314: 1651 Early Modern Hungarian printed book (Zrínyi Miklós, Adriai tengernek Syrenaia).

Replacement for withdrawn N305 (which was withdrawn because it overrode the HTML's
declared Windows-1250 encoding and applied a scan-based '7l.' -> '71.' edit on [B2v]).

Source:
  Gróf Zrínyi Miklós, *Adriai tengernek Syrenaia* (Bécs [Vienna]: Kosmerovi Máte
  [Matthäus Cosmerovius], 1651; RMK I. 842, RMNy 2360).
  Full-color 200 DPI scan from the National Széchényi Library (OSZK) / Magyar
  Elektronikus Könyvtár (MEK-27673, explicitly marked "Nem jogvédett" / public domain):
    https://mek.oszk.hu/27600/27673/27673.pdf
  Selection: 13 strictly unmodified, pure declared Windows-1250 folios drawn from
  *Idilium I* (8 folios: [A1v], [A2v], [A3r], [A4r], [A4v], [B1r], [B1v], [B2r];
  PDF pp. 14, 16, 17, 19-23) and *Idilium II* (5 folios: [B3r], [B3v], [B4r], [C1r],
  [C1v]; PDF pp. 25-27, 29-30). Excluded from staging without consulting scans for
  amendments: [A1r], [A2r], [A3v], [B4v] (contain legacy cp1250/cp1252 ambiguous bytes
  0xe0/0xe6) and [B2v] (contains published HTML typo '7l.').

Language:
  Early Modern Hungarian in Latin script (ISO 639-3 `hun`, BCP-47 `hu-Latn`, coverage slot
  `hu-type-16c-18c-print`).

Truth:
  Orlovszky Géza (ed.), *Adriai tengernek syrénája, gróf Zrínyi Miklós* (párhuzamos
  forráskiadás, ELTE BTK Régi Magyar Irodalomtörténeti Tanszék / Gépeskönyv, Budapest, 1998):
    https://magyar-irodalom.elte.hu/gepesk/zrinyi/1651/tidil1.htm
    https://magyar-irodalom.elte.hu/gepesk/zrinyi/1651/tidil2.htm
  Kept conservatively at Tier 2 (`external-human-unreviewed`) with `publish_image=false`.

Mechanical transforms (NO encoding overrides, NO scan-based edits):
  - Decode strictly as declared `windows-1250`.
  - Strip `<HEAD>...</HEAD>`.
  - Convert `<BR>` and `</P>` to newlines, strip remaining HTML tags, unescape entities.
  - Split strictly on `[A-Z][0-9]+[rv]` folio markers.
  - Collapse horizontal whitespace per line, strip blank lines, NFC-normalize.
  - Assert zero ambiguous bytes (0x9c, 0xe0, 0xe6), zero unexpected non-ASCII chars,
    zero leftover `<`, `>`, `[`, `]`, `{`, `}`, and zero `\\d+l\\.` stanza typos.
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
from typing import Any

from PIL import Image

STRATUM = "N314"
SOURCE = "oszk-mek-27673-zrinyi-syrenaia-1651"
MEK_CATALOG_URL = "https://mek.oszk.hu/27600/27673/"
PDF_URL = "https://mek.oszk.hu/27600/27673/27673.pdf"
EXPECTED_PDF_SHA256 = "963a75fbf717dfce6769eb20f1d8773b626c4ed9527ed600ed5bf78856206b24"
EDITION_URL = "https://magyar-irodalom.elte.hu/gepesk/zrinyi/"
RENDER_DPI = 200

HTML_SOURCES: dict[str, dict[str, str]] = {
    "tidil1.htm": {
        "url": "https://magyar-irodalom.elte.hu/gepesk/zrinyi/1651/tidil1.htm",
        "sha256": "6ba554ef0c8216d5c5f6d4747e9b2bd8c919c09b7de7640b724e2ca08e93c4b9",
        "section": "Idilium I",
    },
    "tidil2.htm": {
        "url": "https://magyar-irodalom.elte.hu/gepesk/zrinyi/1651/tidil2.htm",
        "sha256": "9cebbbd52ab7bb7d4c2d7fcd7b7d361a96d6b28bc87aa8c1a6217a19fa975a24",
        "section": "Idilium II",
    },
}

# (pdf_page, folio, html_key, printed_page)
PAGES: list[tuple[int, str, str, int]] = [
    (14, "A1v", "tidil1.htm", 2),
    (16, "A2v", "tidil1.htm", 4),
    (17, "A3r", "tidil1.htm", 5),
    (19, "A4r", "tidil1.htm", 7),
    (20, "A4v", "tidil1.htm", 8),
    (21, "B1r", "tidil1.htm", 9),
    (22, "B1v", "tidil1.htm", 10),
    (23, "B2r", "tidil1.htm", 11),
    (25, "B3r", "tidil2.htm", 13),
    (26, "B3v", "tidil2.htm", 14),
    (27, "B4r", "tidil2.htm", 15),
    (29, "C1r", "tidil2.htm", 17),
    (30, "C1v", "tidil2.htm", 18),
]

AMBIGUOUS_BYTES = {0x9C, 0xE0, 0xE6}
ALLOWED_NON_ASCII = set("áéíóöőúüűÁÉÍÓÖŐÚÜŰ\xa0–—‘’“”„…")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_file(path: pathlib.Path, expected_sha256: str) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Missing staged source file: {path}")
    digest = sha256_file(path)
    if digest != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {path}: got {digest}, expected {expected_sha256}")
    return digest


def parse_folio_texts_strict_cp1250(raw_html: bytes, selected_folios: set[str]) -> dict[str, str]:
    text = raw_html.decode("windows-1250")
    text = re.sub(r"<HEAD>.*?</HEAD>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</p\s*>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = htmllib.unescape(text)

    parts = re.split(r"(\[[A-Z][0-9]+[rv]\])", text)
    out: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        folio = parts[i].strip("[]")
        if folio not in selected_folios:
            continue
        body = parts[i + 1] if i + 1 < len(parts) else ""
        # Check raw cp1250 bytes of the selected folio strictly
        raw_body = body.encode("windows-1250")
        bad_bytes = sorted(set(b for b in raw_body if b in AMBIGUOUS_BYTES))
        if bad_bytes:
            raise ValueError(f"Folio [{folio}] contains ambiguous legacy bytes: {bad_bytes}")
        for ch in body:
            if ord(ch) >= 0x80 and ch not in ALLOWED_NON_ASCII:
                raise ValueError(f"Folio [{folio}] contains unexpected non-ASCII char {ch!r} (U+{ord(ch):04X})")
        if re.search(r"\b\d+l\.", body):
            raise ValueError(f"Folio [{folio}] contains published stanza typo matching \\d+l.")

        lines: list[str] = []
        for ln in body.splitlines():
            ln = re.sub(r"[ \t\xa0]+", " ", ln).strip()
            if ln:
                lines.append(unicodedata.normalize("NFC", ln))
        joined = "\n".join(lines)
        for bad_char in "<>[]{}":
            if bad_char in joined:
                raise ValueError(f"Folio [{folio}] contains leftover markup char {bad_char!r}")
        if not lines:
            raise ValueError(f"Folio [{folio}] extracted empty text")
        out[folio] = joined
    return out


def render_page(pdf_path: pathlib.Path, pdf_page: int, out_png: pathlib.Path) -> tuple[int, int]:
    tmp_prefix = out_png.with_suffix("")
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-r",
            str(RENDER_DPI),
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            "-singlefile",
            str(pdf_path),
            str(tmp_prefix),
        ],
        check=True,
    )
    with Image.open(out_png) as im:
        return im.size


def stage(pdf_path: pathlib.Path, html_dir_1: pathlib.Path, html_dir_2: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    pdf_sha = verify_file(pdf_path, EXPECTED_PDF_SHA256)
    html_paths = {
        "tidil1.htm": html_dir_1 / "tidil1.htm",
        "tidil2.htm": html_dir_2 / "tidil2.htm",
    }
    html_shas: dict[str, str] = {}
    parsed: dict[str, dict[str, str]] = {}
    for key, meta in HTML_SOURCES.items():
        html_shas[key] = verify_file(html_paths[key], meta["sha256"])
        wanted = {folio for _, folio, hkey, _ in PAGES if hkey == key}
        parsed[key] = parse_folio_texts_strict_cp1250(html_paths[key].read_bytes(), wanted)
        if set(parsed[key].keys()) != wanted:
            raise ValueError(f"Missing folios from {key}: expected {sorted(wanted)}, got {sorted(parsed[key].keys())}")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    collection = "OSZK MEK-27673 (RMK I. 842 / RMNy 2360); ELTE BTK Gépeskönyv (Orlovszky 1998)"
    licence = (
        "Public domain (1651 Vienna printed book; OSZK MEK-27673 explicitly notes "
        "'Nem jogvédett'); scholarly web transcription by Orlovszky Géza (ELTE BTK, 1998)."
    )
    convention = (
        "Strict declared Windows-1250 extraction of the unmodified published ELTE BTK "
        "Gépeskönyv edition (Orlovszky Géza, 1998), with zero encoding overrides and zero "
        "scan-based edits. Folios with ambiguous legacy bytes (A1r, A2r, A3v, B4v) or "
        "published stanza typo (B2v '7l.') were excluded rather than amended. Long-s (ſ) "
        "is normalized to s in the source edition; 17c ring-accented ů/ő transcribed as ü/ö; "
        "printed catchwords and gathering signatures omitted; source accent variances retained "
        "as published. Conservatively Tier 2."
    )
    contamination = (
        "Non-canonical baroque pastoral poems (Idilium I & II) selected instead of the "
        "widely mirrored Szigeti veszedelem epic (Obsidio Szigetiana); verified via pinned "
        "CHURRO-DS streaming overlap audit."
    )

    records: list[dict[str, Any]] = []
    for pdf_page, folio, html_key, printed_page in PAGES:
        page_id = f"zrinyi_1651_{folio}"
        png_path = pages_dir / f"{SOURCE}__{page_id}.png"
        txt_path = pages_dir / f"{SOURCE}__{page_id}.txt"

        w, h = render_page(pdf_path, pdf_page, png_path)
        txt = parsed[html_key][folio]
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        meta = HTML_SOURCES[html_key]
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
            "printed_page": printed_page,
            "publish_image": False,
            "reference_html_sha256": html_shas[html_key],
            "reference_title": f"Zrínyi Miklós, Adriai tengernek Syrenaia (1651), {meta['section']}, [{folio}]",
            "reference_url": f"{meta['url']}#{folio}",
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
        "--pdf",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/hu-zrinyi-unchanged-27be59af_NoBackup/27673.pdf",
    )
    ap.add_argument(
        "--html-dir-1",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/hu-zrinyi-unchanged-27be59af_NoBackup",
    )
    ap.add_argument(
        "--html-dir-2",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/hu-zrinyi-elte-more",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.pdf, args.html_dir_1, args.html_dir_2, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
