#!/usr/bin/env python3
"""Build L199: Bagobo (Tagabawa, ISO 639-3: bgs), Gisbert (1892), Manila.

Source:
  P. Mateo Gisbert, S.J.,
  *Diccionario Bagobo—Español* (bound with *Diccionario Español—Bagobo*),
  Manila: Estab. Tipo-Litográfico de Ramírez y Compañía, 1892.
  - Public-domain scan PDF (Internet Archive, University of Michigan, non-Google):
      https://archive.org/download/aeg8685.0001.001.umich.edu/aeg8685.0001.001.umich.edu.pdf
      MD5:    d9bfd603d4b2aeb2d9651fe35c11f11c
      SHA-256: 735088567596e8b580c13f7c28f360a2f3f102baee3e29ec3403ae5f717d67c6
  - Human-transcribed starting text (Tier 2 external-human-unreviewed):
      https://www.gutenberg.org/cache/epub/27326/pg27326-images.html
      (Project Gutenberg eBook #27326; SHA-256:
       1c2e05e5c49b65af13c9e361402178ea979276c254571f5e43bfc44e15b1e300.)

Pages kept:
  12 consecutive crisp two-column letterpress dictionary body pages from the
  *Diccionario Bagobo—Español* half: printed pp. 6–17 (PDF pp. 218–229, constant
  offset +212), spanning entries A (AD.) through C (Calog̃og).

Diplomatic reconciliation against the 1892 UMich page scans:
  - Omits running column guide headers (e.g. 'AD. — 6 — AH.') and printer's
    signature numbers (3, 4, 5).
  - Keeps section letter headings ('B' on p. 8, 'C' on p. 15).
  - Splits cross-page entries cleanly at the exact printed page breaks:
      * p. 6 begins with 'laguí, que es su equivalente.' (from 'Adí.' on p. 5)
        and ends with 'Am-mayen-non.—Tio, hermano del padre ó de la'
      * p. 7 begins with 'madre, ó primo hermano de los mismos.'
      * p. 13 ends with 'Bon-nong y macaramit. —'
      * p. 14 begins with 'Espectro aspecto horrible.'
  - Drops two entries ('Agot.' on p. 6, 'Bal-ling.' on p. 9) that PG #27326
    folded in from the printed APÉNDICE at the end of the 1892 book.
  - Restores Unicode combining tilde on velar nasal 'g̃' (g + U+0303) where
    visually printed in the 1892 scan.
  - Fixes verified PG #27326 transcription errors (e.g. 'Tagaboro' ->
    'Tagaburu', 'Esclavitude' -> 'Esclavitud', 'Particula relative' ->
    'Usase esta partícula como relativo', 'preparación' -> 'preposición',
    'segunda personal' -> 'segunda persona', 'Cabus.' -> 'abus.' as printed on
    p. 16 — noted in the book's own ERRATAS table).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import struct
import subprocess
from pathlib import Path
from typing import Any

STRATUM = "L199"
SOURCE = "bagobo-gisbert-1892"
PDF_NAME = "aeg8685.0001.001.umich.edu.pdf"
PDF_SHA256 = "735088567596e8b580c13f7c28f360a2f3f102baee3e29ec3403ae5f717d67c6"
HTML_NAME = "pg27326-images.html"
HTML_SHA256 = "1c2e05e5c49b65af13c9e361402178ea979276c254571f5e43bfc44e15b1e300"
IA_URL = "https://archive.org/details/aeg8685.0001.001.umich.edu"
PG_URL = "https://www.gutenberg.org/ebooks/27326"
REF_URL = "https://www.gutenberg.org/cache/epub/27326/pg27326-images.html"

# (printed_page, pdf_page, start_para_idx, end_para_idx_inclusive, prefix_lines, suffix_lines)
# Paragraph indices are relative to the list of <p> elements beginning at "Abagat".
PAGES: list[tuple[int, int, int, int, list[str], list[str]]] = [
    (6, 218, 18, 62, ["laguí, que es su equivalente."], ["Am-mayen-non.—Tio, hermano del padre ó de la"]),
    (7, 219, 64, 95, ["madre, ó primo hermano de los mismos."], []),
    (8, 220, 96, 154, [], []),
    (9, 221, 155, 208, [], []),
    (10, 222, 210, 265, [], []),
    (11, 223, 266, 315, [], []),
    (12, 224, 316, 381, [], []),
    (13, 225, 382, 427, [], ["Bon-nong y macaramit. —"]),
    (14, 226, 429, 490, ["Espectro aspecto horrible."], []),
    (15, 227, 491, 526, [], []),
    (16, 228, 527, 578, [], []),
    (17, 229, 579, 635, [], []),
]

# Entries folded in by PG #27326 from the 1892 APÉNDICE (not on these body pages).
SKIP_INDICES: set[int] = {
    32,   # Agot.—Limpiar abacá. (in APÉNDICE)
    209,  # Bal-ling.—Subversión. (in APÉNDICE)
}

# Section letter headings appearing mid-page on the 1892 scans: (para_idx, heading)
INSERT_BEFORE: dict[int, str] = {
    143: "B",
    498: "C",
}

# Combining tilde over g (g̃) for velar nasal /ŋ/ printed in the 1892 Manila edition.
G_TILDE = "g\u0303"

# Visually verified diplomatic fixes per printed page: list of (old, new).
DIPLOMATIC_FIXES: dict[int, list[tuple[str, str]]] = {
    7: [
        ("Anga.—Tardanza", f"An{G_TILDE}a.—Tardanza"),
        ("langit.", f"lan{G_TILDE}it."),
    ],
    9: [
        ("Baganga.—Zarza", f"Bagan{G_TILDE}a.—Zarza"),
    ],
    10: [
        ("Bangag.—Habichuelas", f"Ban{G_TILDE}ag.—Habichuelas"),
        ("Bangal.—Solera", f"Ban{G_TILDE}al.—Solera"),
        ("Bangon.—Levantarse", f"Ban{G_TILDE}on.—Levantarse"),
        ("Barange.—Embarcación", f"Baran{G_TILDE}e.—Embarcación"),
        ("Baringas.—Procaz", f"Barin{G_TILDE}as.—Procaz"),
        ("Baringor.—Tentación", f"Barin{G_TILDE}or.—Tentación"),
    ],
    12: [
        ("Bingol.", f"Bin{G_TILDE}ol."),
        ("Binongongan.", f"Binon{G_TILDE}on{G_TILDE}an."),
    ],
    13: [
        ("pangido.", f"pan{G_TILDE}ido."),
        ("Bongansiso.", f"Bon{G_TILDE}ansiso."),
        ("Bongot.", f"Bon{G_TILDE}ot."),
        ("Bongo bongo.", f"Bon{G_TILDE}o bon{G_TILDE}o."),
    ],
    14: [
        ("pangido.", f"pan{G_TILDE}ido."),
        ("Buring-on.", f"Burin{G_TILDE}-on."),
        ("Tagaboro manobo.", "Tagaburu manobo."),
    ],
    15: [
        ("Ca-baring-an.", f"Ca-barin{G_TILDE}-an."),
        ("Ca.—Particula relative. Usase esta particula como relative. V.gr.==Pappang bagobo ca iniboñagan den, yan ded casarigan ta manobo.==Todos los bagobos que se han bautizado merecen mi confianza. Usase también de ordinario como preparación en los casos que en español usamos de estas preposiciones: de, á, para, con, en, por, sin. V.gr.—Yan sacop ca España, guminaoa ca Hadi. El súbdito español profesa amor al Rey.—Con esta particula ca antepuesta a la raíz, se forman ordinariamente los abstractos. V.gr.—Datong, llegar.—Ca-datong, llegada. Por fin, el ca se usa alguna vez como pronombre personal, en lugar de cona y si cona, segunda personal del singular. V.gr.—Andá ca? Adónde vas?—Uli ca den. Vuélvete ya, etc.",
         "Ca.—Usase esta partícula como relativo. V. gr.=Pappang bagobo ca iniboñagan den, yan ded casarigan ta manobo.=Todos los bagobos que se han bautizado merecen mi confianza.—Usase tambien de ordinario como preposición en los casos que en español usamos de estas preposiciones: De, á, para, con, en, por, sin. V. gr.—El súbdito español profesa amor al Rey. Yan sacop ca España, guminaoa ca Hadi.—Con esta partícula ca antepuesta á la raíz, se forman ordinariamente los abstractos. V. gr. Datong, llegar. Ca-datong, llegada.—Por fin, el ca se usa alguna vez como pronombre personal, en lugar de cona y si cona, segunda persona del singular. V. vg.—Andá ca? Adónde vas.?—Uli ca den. Vuélvete ya etc."),
        ("Ca-al-lang.—Esclavitude.", "Ca-al-lang. Esclavitud."),
    ],
    16: [
        ("Cadongan.—Cuando", f"Cadon{G_TILDE}an.—Cuando"),
        ("Cadongan pa.—Cuando", f"Cadon{G_TILDE}an pa.—Cuando"),
        ("Cabus.—Mengua", "abus.—Mengua"),
    ],
    17: [
        ("Ca-lango.", f"Ca-lan{G_TILDE}o."),
        ("Ca-lauang-an.", f"Ca-lauan{G_TILDE}-an."),
        ("Ca-lingao.", f"Ca-lin{G_TILDE}ao."),
        ("Calogog.—Verruga.", f"Calo{G_TILDE}og.—Verruga."),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a PNG: {path}")
    w, h = struct.unpack(">II", data[16:24])
    return int(w), int(h)


def parse_pg_entries(html_path: Path) -> list[str]:
    raw = html_path.read_text(encoding="utf-8")
    start = raw.find("Abagat")
    end = raw.find("Calogog") + 100
    if start == -1 or end <= start:
        raise ValueError("Could not locate Abagat..Calogog span in PG #27326 HTML")
    chunk = raw[start:end]
    paras: list[str] = []
    for p in re.findall(r"<p[^>]*>(.*?)</p>", chunk, re.S):
        t = re.sub(r"<[^>]+>", "", p)
        t = html.unescape(t)
        t = re.sub(r"\s+", " ", t).strip()
        paras.append(t)
    if len(paras) < 636:
        raise ValueError(f"Expected >= 636 paragraphs, got {len(paras)}")
    return paras


def extract_pages(html_path: Path) -> dict[int, str]:
    paras = parse_pg_entries(html_path)
    out: dict[int, str] = {}
    for printed_page, _pdf_page, start_idx, end_idx, prefix, suffix in PAGES:
        lines: list[str] = list(prefix)
        for i in range(start_idx, end_idx + 1):
            if i in SKIP_INDICES:
                continue
            if i in INSERT_BEFORE:
                lines.append(INSERT_BEFORE[i])
            lines.append(paras[i])
        lines.extend(suffix)
        text = "\n".join(lines) + "\n"
        for old, new in DIPLOMATIC_FIXES.get(printed_page, []):
            if old not in text:
                raise ValueError(f"Diplomatic fix target not found on p. {printed_page}: {old[:80]!r}")
            text = text.replace(old, new)
        out[printed_page] = text
    return out


def build(src_dir: Path, out_dir: Path, dpi: int = 200) -> dict[str, Any]:
    pdf_path = src_dir / PDF_NAME
    html_path = src_dir / HTML_NAME
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)
    if not html_path.is_file():
        raise FileNotFoundError(html_path)

    pdf_sha = sha256_file(pdf_path)
    if pdf_sha != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: {pdf_sha} != {PDF_SHA256}")
    html_sha = sha256_file(html_path)
    if html_sha != HTML_SHA256:
        raise ValueError(f"HTML SHA-256 mismatch: {html_sha} != {HTML_SHA256}")

    pages = extract_pages(html_path)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    collection = (
        "P. Mateo Gisbert, S.J., Diccionario Bagobo—Español (Manila: Estab. "
        "Tipo-Litográfico de Ramírez y Compañía, 1892; bound with Diccionario "
        "Español—Bagobo; Internet Archive University of Michigan scan "
        "aeg8685.0001.001.umich.edu)"
    )
    convention = (
        "Project Gutenberg eBook #27326 transcription split across 12 visually "
        "verified consecutive two-column dictionary pages (printed pp. 6–17 / "
        "PDF pp. 218–229); running headers (e.g. 'AD. — 6 — AH.') and printer "
        "signature numbers (3, 4, 5) omitted; section headings 'B' (p. 8) and "
        "'C' (p. 15) kept; cross-page entries split cleanly at page breaks; "
        "two APÉNDICE entries folded in by PG dropped (Agot., Bal-ling.); "
        "velar nasal g̃ (g+U+0303) restored where visually printed; verified "
        "PG typos corrected against the 1892 UMich page scans (p. 16 'abus.' "
        "kept diplomatically as printed, corrected to 'Cabus.' in the book's "
        "own ERRATAS table)."
    )
    licence = (
        "1892 Manila printed dictionary (public domain; Internet Archive / "
        "University of Michigan) and Project Gutenberg eBook #27326 (public "
        "domain in the USA)"
    )
    contamination = (
        "Public Internet Archive 1892 scan and Project Gutenberg eBook #27326 "
        "transcription. See L199-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for printed_page, pdf_page, _s, _e, _pre, _suf in PAGES:
        page_id = f"p{pdf_page:03d}"
        png_path = pages_dir / f"{SOURCE}__{page_id}.png"
        txt_out = pages_dir / f"{SOURCE}__{page_id}.txt"

        subprocess.run(
            [
                "pdftoppm", "-png", "-r", str(dpi), "-singlefile",
                "-f", str(pdf_page), "-l", str(pdf_page),
                str(pdf_path), str(pages_dir / f"{SOURCE}__{page_id}"),
            ],
            check=True,
        )
        if not png_path.is_file():
            raise RuntimeError(f"pdftoppm did not produce {png_path}")
        w, h = png_dimensions(png_path)

        text = pages[printed_page]
        txt_bytes = text.encode("utf-8")
        txt_out.write_bytes(txt_bytes)

        records.append({
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": PG_URL,
            "era": "1892",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": (
                "Late 19th-century two-column printed bilingual dictionary "
                "(Bagobo / Tagabawa–Spanish; Manila, Philippines)"
            ),
            "language": "Bagobo (Tagabawa) / Spanish",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": printed_page,
            "publish_image": False,
            "reference_url": REF_URL,
            "script": "Latn",
            "source": SOURCE,
            "source_page": pdf_page,
            "source_pdf_sha256": pdf_sha,
            "stratum": STRATUM,
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
        })

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode("utf-8")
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dpi", type=int, default=200)
    args = ap.parse_args()
    summary = build(args.src, args.out, dpi=args.dpi)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
