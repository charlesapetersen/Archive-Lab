#!/usr/bin/env python3
"""Stage L139: colonial Western Nahuatl manuscripts (Jalostotitlán 1611, Huentitán 1611, Magdalena 1622).

Truth: Rosa H. Yáñez Rosales (coord.), Escribiendo desde el Occidente colonial: paleografía,
traducción y vocabulario de 20 documentos en náhuatl, 1557-1737 (Universidad de Guadalajara, 2022),
born-digital PDF via `pdftohtml -xml` (poppler).
Scans:
  - Ch. 5 Jalostotitlán 1611 (6 sides, f1r-f3v): Oregon ENL BC27a000-BC27f000.png (414-429 x 600 px).
  - Ch. 4 Huentitán 1611 (3 sides, 1r, 4v, 5v): 1611-Huentitan.pdf (page 1 whole JPEG; left halves of spreads 5 & 6 as lossless PNG).
  - Ch. 6 La Magdalena 1622 (1 side, 1r): 13.-1622-Magdalena.pdf (page 1 whole JPEG).
"""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import html
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

STRATUM = "L139"
SOURCE = "yanez-rosales-2022-western-nahuatl"
EDITION_SHA = "3e2bcb306099190032215a7b334976463b2f6ea8d128df8a77afeb92fad7ea65"
HUENTITAN_SHA = "d5d09b7eb3ca9aa361a76608e5312fd0749223ad84b74e78c68ef5c3e2878620"
MAGDALENA_SHA = "62a2c25bf1d66171a29177b8320e502a767213cf4fc4c02758e5ae21286f4553"
BC27_SHAS = {
    "BC27a000.png": "8144f76d2f3e290e8594f12b7f6b63f66dc1b0ba11e62d8f17bf920077195b20",
    "BC27b000.png": "3a00d2834981dc834a994ed5a8951b3a56a3dfcb57e4d6f63cc946fd194c8d70",
    "BC27c000.png": "d3612622eb6c912a7d070b996f46091f34cd72b13567db2f359a107f8be73c15",
    "BC27d000.png": "dddf18d487bb100dff11a1629d1e216e19516241c9b26d2a3ea2065d34a2b688",
    "BC27e000.png": "d6fa07c0f4f358a0993298896feb6f15904efc9c9c56d597f1e3bc9390adce47",
    "BC27f000.png": "ea3b1aa03f6cd3d8c2e5b9d58b0fd41578cf20b47730e563040801be43b6044c",
}
EDITION_URL = "https://www.researchgate.net/publication/370899732_Escribiendo_desde_el_occidente_colonial"
TOTLAJTOL_HUENTITAN_URL = "https://totlajtol.mx/2024/08/27/huentitan-1611/"
TOTLAJTOL_MAGDALENA_URL = "https://totlajtol.mx/2024/08/14/magdalena-1622/"
OREGON_BC27_URL = "https://enl.wired-humanities.org/bc27"

CONVENTION = (
    "One manuscript side per image: Oregon ENL BC27a000-BC27f000.png copied verbatim (414-429x600 px); "
    "Huentitán 1r and Magdalena 1r extracted losslessly via pdfimages -j; Huentitán 4v and 5v are the "
    "left halves of spreads 5 and 6 cropped at width//2 and saved as lossless PNG. Reference: diplomatic "
    "(first) row of each numbered triplet from Yáñez Rosales (coord.) 2022 born-digital PDF between "
    "folio-side markers, with line numbers stripped, running heads/footers and superscript footnote "
    "numbers dropped by font size (<=10 pt digits only), superscript letter abbreviations kept inline, "
    "and bracketed editor notes dropped. Header lines written on the page in a different hand and "
    "transcribed by the edition are kept (Jalostotitlán 1r: 'Año de 1612 / Criminal contra / El Presvitero "
    "Juan / Muñoz cura de Xalostotitlan'; Magdalena 1r: 'En 20 de março 622'). TimesNewRomanPS U+1FD9 "
    "(barred-l glyph in Jalostotitlán 1r 'aῙῙde'/'aῙῙende') is normalized to 'l'. NFC."
)
CONTAMINATION = (
    "Yáñez Rosales (2022) is open-access; Ch. 5 Jalostotitlán (1611) is paleography of the facsimile "
    "in Anderson, Berdan & Lockhart, Beyond the Codices (1976, pp. 166-173, cited p. 127), and Oregon "
    "ENL publishes Lockhart's separate transcription alongside the BC27 images. Totlajtol PDFs are "
    "publicly posted (2024). No known OCR/HTR training release contains this compilation; proprietary "
    "model exposure to Beyond the Codices or ENL is possible and unverified."
)
LICENCE = (
    "Edition © 2022 Universidad de Guadalajara (research/open access); scans from AHAG (Huentitán, "
    "Magdalena) via Totlajtol and Oregon ENL (Jalostotitlán BC27). Private evaluation only "
    "(publish_image=false)."
)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load_xml_lines(pdf: Path, first_page: int, last_page: int, work: Path, tag: str):
    xml_path = work / f"{tag}.xml"
    subprocess.run(
        ["pdftohtml", "-xml", "-i", "-q", "-f", str(first_page), "-l", str(last_page),
         str(pdf), str(xml_path)],
        check=True,
    )
    root = ET.parse(xml_path).getroot()
    fontspecs = {}
    raw = []
    for page in root.findall("page"):
        pnum = int(page.attrib["number"])
        for fs in page.findall("fontspec"):
            fontspecs[fs.attrib["id"]] = (
                fs.attrib.get("family", ""),
                int(fs.attrib.get("size", "0")),
            )
        for t in page.findall("text"):
            top = int(t.attrib["top"])
            left = int(t.attrib["left"])
            if top >= 865:
                continue
            fam, sz = fontspecs.get(t.attrib["font"], ("", 0))
            txt = html.unescape("".join(t.itertext()))
            raw.append((pnum, top, left, fam, sz, txt))
    raw.sort(key=lambda r: (r[0], r[1], r[2]))
    lines = []
    for r in raw:
        pnum, top = r[0], r[1]
        if lines and lines[-1][0] == pnum and abs(lines[-1][1] - top) <= 5:
            lines[-1][2].append(r)
        else:
            lines.append([pnum, top, [r]])
    return lines


def render_spans(spans):
    spans = sorted(spans, key=lambda r: r[2])
    parts = []
    has_bold = False
    for _pnum, _top, _left, fam, sz, txt in spans:
        if sz <= 10 and txt.strip().isdigit():
            continue
        if "Semibold" in fam and sz >= 16:
            has_bold = True
        parts.append(txt)
    s = "".join(parts)
    # Fix TimesNewRomanPS U+1FD9 used for barred-l in Jalostotitlán 1r (allde / allende)
    s = s.replace("\u1fd9", "l")
    s = re.sub(r"\s+", " ", s).strip()
    return has_bold, s


def extract_side_truth(lines, start_marker: str, end_marker: str,
                       header_lines: list[str] | None = None,
                       expected_count: int | None = None) -> str:
    active = False
    numbered: list[tuple[int, str]] = []
    for _pnum, _top, spans in lines:
        has_bold, s = render_spans(spans)
        if start_marker in s:
            active = True
            continue
        if active and end_marker in s:
            break
        if not active or not s:
            continue
        if s.startswith("Resumen.") or s.startswith("["):
            continue
        m = re.match(r"^(\d+)\.\s*(.+)$", s)
        if m and (has_bold or (numbered and int(m.group(1)) == numbered[-1][0] + 1)):
            ln = int(m.group(1))
            body = m.group(2).strip()
            # Guard against matching normalized/Spanish lines that don't have numbers;
            # only accept strictly increasing line numbers.
            if not numbered or ln > numbered[-1][0]:
                numbered.append((ln, body))
    if not numbered:
        raise ValueError(f"No lines extracted for {start_marker}..{end_marker}")
    nums = [n for n, _ in numbered]
    if nums != list(range(1, len(nums) + 1)):
        raise ValueError(f"Non-contiguous line numbers for {start_marker}: {nums}")
    if expected_count is not None and len(nums) != expected_count:
        raise ValueError(f"Expected {expected_count} lines for {start_marker}, got {len(nums)}")
    out_lines = list(header_lines or []) + [body for _, body in numbered]
    # Check no stray illegible/omission markers crept in
    joined = "\n".join(out_lines)
    if re.search(r"\[ilegible\]|\[\.\.\.\]|\[\u2026\]", joined, re.I):
        raise ValueError(f"Illegibility marker found in {start_marker}")
    # Drop bracketed editor expansions inline (e.g. 'proui[sor]' -> 'proui')
    joined = re.sub(r"\[[^\]]*\]", "", joined)
    return unicodedata.normalize("NFC", joined) + "\n"


def stage(edition_pdf: Path, huentitan_pdf: Path, magdalena_pdf: Path,
          bc27_dir: Path, out_dir: Path) -> None:
    if digest(edition_pdf) != EDITION_SHA:
        raise ValueError("Edition PDF SHA-256 mismatch")
    if digest(huentitan_pdf) != HUENTITAN_SHA:
        raise ValueError("Huentitán PDF SHA-256 mismatch")
    if digest(magdalena_pdf) != MAGDALENA_SHA:
        raise ValueError("Magdalena PDF SHA-256 mismatch")
    for fname, expected in BC27_SHAS.items():
        if digest(bc27_dir / fname) != expected:
            raise ValueError(f"{fname} SHA-256 mismatch")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []

    with tempfile.TemporaryDirectory(suffix="_NoBackup") as tmp:
        work = Path(tmp)
        l_h1r = load_xml_lines(edition_pdf, 91, 96, work, "h1r")
        l_h4v = load_xml_lines(edition_pdf, 118, 121, work, "h4v")
        l_h5v = load_xml_lines(edition_pdf, 122, 125, work, "h5v")
        l_jal = load_xml_lines(edition_pdf, 128, 148, work, "jal")
        l_m1r = load_xml_lines(edition_pdf, 149, 155, work, "m1r")

        # Extract Huentitán page 1 (whole), 5 (left half), 6 (left half)
        subprocess.run(
            ["pdfimages", "-j", "-f", "1", "-l", "1", str(huentitan_pdf), str(work / "h1r")],
            check=True,
        )
        subprocess.run(
            ["pdfimages", "-j", "-f", "5", "-l", "6", str(huentitan_pdf), str(work / "hspread")],
            check=True,
        )
        # Extract Magdalena page 1 (whole)
        subprocess.run(
            ["pdfimages", "-j", "-f", "1", "-l", "1", str(magdalena_pdf), str(work / "m1r")],
            check=True,
        )

        h1r_jpg = next(work.glob("h1r-*.jpg"))
        h4v_spread = sorted(work.glob("hspread-*.jpg"))[0]
        h5v_spread = sorted(work.glob("hspread-*.jpg"))[1]
        m1r_jpg = next(work.glob("m1r-*.jpg"))

        h4v_png = work / "h4v_left.png"
        with Image.open(h4v_spread) as im:
            im.crop((0, 0, im.width // 2, im.height)).save(h4v_png)
        h5v_png = work / "h5v_left.png"
        with Image.open(h5v_spread) as im:
            im.crop((0, 0, im.width // 2, im.height)).save(h5v_png)

        jal_header = [
            "Año de 1612",
            "Criminal contra",
            "El Presvitero Juan",
            "Muñoz cura de Xalostotitlan",
        ]
        m1r_header = ["En 20 de março 622"]

        specs = [
            # Jalostotitlán 1611 (6 sides)
            ("jalostotitlan_f01r", "jalostotitlan-1611", "1611", "1600-1650", "Nahuatl and Spanish",
             "Petition / complaint (manuscript)", "Oregon ENL (James Lockhart Digital Archive)",
             OREGON_BC27_URL, None, 1, bc27_dir / "BC27a000.png", ".png",
             extract_side_truth(l_jal, "[Inicio de foja 1]", "[Fin de recto foja 1]", jal_header, 27)),
            ("jalostotitlan_f01v", "jalostotitlan-1611", "1611", "1600-1650", "Nahuatl",
             "Petition / complaint (manuscript)", "Oregon ENL (James Lockhart Digital Archive)",
             OREGON_BC27_URL, None, 2, bc27_dir / "BC27b000.png", ".png",
             extract_side_truth(l_jal, "[Inicio de verso foja 1]", "[Fin de verso foja 1]", None, 31)),
            ("jalostotitlan_f02r", "jalostotitlan-1611", "1611", "1600-1650", "Nahuatl",
             "Petition / complaint (manuscript)", "Oregon ENL (James Lockhart Digital Archive)",
             OREGON_BC27_URL, None, 3, bc27_dir / "BC27c000.png", ".png",
             extract_side_truth(l_jal, "[Inicio de foja 2]", "[Fin de recto foja 2]", None, 31)),
            ("jalostotitlan_f02v", "jalostotitlan-1611", "1611", "1600-1650", "Nahuatl",
             "Petition / complaint (manuscript)", "Oregon ENL (James Lockhart Digital Archive)",
             OREGON_BC27_URL, None, 4, bc27_dir / "BC27d000.png", ".png",
             extract_side_truth(l_jal, "[Inicio de verso foja 2]", "[Fin de verso foja 2]", None, 29)),
            ("jalostotitlan_f03r", "jalostotitlan-1611", "1611", "1600-1650", "Nahuatl",
             "Petition / complaint (manuscript)", "Oregon ENL (James Lockhart Digital Archive)",
             OREGON_BC27_URL, None, 5, bc27_dir / "BC27e000.png", ".png",
             extract_side_truth(l_jal, "[Inicio de foja 3]", "[Fin de recto foja 3]", None, 26)),
            ("jalostotitlan_f03v", "jalostotitlan-1611", "1611", "1600-1650", "Nahuatl",
             "Petition / complaint (manuscript)", "Oregon ENL (James Lockhart Digital Archive)",
             OREGON_BC27_URL, None, 6, bc27_dir / "BC27f000.png", ".png",
             extract_side_truth(l_jal, "[Inicio de verso foja 3]", "[Fin de verso foja 3]", None, 16)),
            # Huentitán 1611 (3 sides)
            ("huentitan_f01r", "huentitan-1611", "1611", "1600-1650", "Nahuatl",
             "Will / testament (manuscript)", "AHAG Guadalajara via Totlajtol",
             TOTLAJTOL_HUENTITAN_URL, HUENTITAN_SHA, 1, h1r_jpg, ".jpg",
             extract_side_truth(l_h1r, "[Inicio de foja 1]", "[Fin de recto foja 1]", None, 30)),
            ("huentitan_f04v", "huentitan-1611", "1611", "1600-1650", "Nahuatl and Spanish",
             "Will / testament witness block (manuscript)", "AHAG Guadalajara via Totlajtol",
             TOTLAJTOL_HUENTITAN_URL, HUENTITAN_SHA, 5, h4v_png, ".png",
             extract_side_truth(l_h4v, "[Inicio de verso foja 4]", "[Fin de verso foja 4]", None, 23)),
            ("huentitan_f05v", "huentitan-1611", "1611", "1600-1650", "Spanish",
             "Delivery receipt on Nahuatl will (manuscript)", "AHAG Guadalajara via Totlajtol",
             TOTLAJTOL_HUENTITAN_URL, HUENTITAN_SHA, 6, h5v_png, ".png",
             extract_side_truth(l_h5v, "[Inicio de verso foja 5]", "[Fin de verso foja 5]", None, 5)),
            # La Magdalena 1622 (1 side)
            ("magdalena_f01r", "magdalena-1622", "1622", "1600-1650", "Nahuatl",
             "Petition / complaint (manuscript)", "AHAG Guadalajara via Totlajtol",
             TOTLAJTOL_MAGDALENA_URL, MAGDALENA_SHA, 1, m1r_jpg, ".jpg",
             extract_side_truth(l_m1r, "[Inicio de foja 1]", "[Fin de recto, foja 1]", m1r_header, 32)),
        ]

        for (page_id, doc_id, date, era, lang, kind, archive, item_url,
             src_pdf_sha, src_page, src_img, ext, truth) in specs:
            stem = f"{SOURCE}__{page_id}"
            dst_img = pages_dir / f"{stem}{ext}"
            dst_img.write_bytes(src_img.read_bytes())
            data = truth.encode("utf-8")
            (pages_dir / f"{stem}.txt").write_bytes(data)
            with Image.open(dst_img) as picture:
                width, height = picture.size
            row = {
                "archive": archive,
                "collection": "Escribiendo desde el Occidente colonial (Yáñez Rosales, coord., 2022)",
                "contamination": CONTAMINATION,
                "convention": CONVENTION,
                "date": date,
                "doc_id": doc_id,
                "edition_url": EDITION_URL,
                "era": era,
                "height": height,
                "image_sha256": digest(dst_img),
                "item_url": item_url,
                "kind": kind,
                "language": lang,
                "licence": LICENCE,
                "page_id": page_id,
                "publication_city": "Guadalajara",
                "publication_country": "Mexico",
                "publish_image": False,
                "reference_url": EDITION_URL,
                "script": "Latn",
                "source": SOURCE,
                "source_page": src_page,
                "source_pdf_sha256": src_pdf_sha or "",
                "stratum": STRATUM,
                "track": "breadth",
                "truth_chars": len(truth.strip()),
                "truth_sha256": sha256(data).hexdigest(),
                "width": width,
            }
            rows.append(row)

    (out_dir / "source-pairs.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"staged {len(rows)} sides, {total_chars:,} chars, min {min(r['truth_chars'] for r in rows)}")
    for r in rows:
        print(f"  {r['page_id']:20s} {r['width']}x{r['height']}  {r['truth_chars']:5d} chars  {r['language']}")


if __name__ == "__main__":
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("--edition-pdf", type=Path, required=True)
    ap.add_argument("--huentitan-pdf", type=Path, required=True)
    ap.add_argument("--magdalena-pdf", type=Path, required=True)
    ap.add_argument("--bc27-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    stage(args.edition_pdf, args.huentitan_pdf, args.magdalena_pdf, args.bc27_dir, args.out_dir)
