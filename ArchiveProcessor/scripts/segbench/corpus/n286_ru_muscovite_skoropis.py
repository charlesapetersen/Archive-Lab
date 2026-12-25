#!/usr/bin/env python3
"""Deterministic pack builder for N286 — Muscovite Chancery Skoropis (1656–1695).

Scarce-material fallback specimen stratum (3 complete diplomatic letters) for
Tier 1.a slot `ru-hw-muscovite-skoropis` (exhausted 3/3 tries before fallback):

Source manuscript:
  Archivio di Stato di Venezia, Fondo Collegio, serie Lettere Principi
  (1426–1797), filza 13 ("Czar di Moscovia (libro)"):
    - Letter II (7 July 1656, Tsar Aleksei Mikhailovich) — PDF p. 181 photo, p. 45 text
    - Letter VII (5 November 1686, co-Tsars Ivan V & Peter I) — PDF p. 183 photo, pp. 73–76 text
    - Letter XIII (18 March 1695, co-Tsars Ivan V & Peter I) — PDF p. 185 photo, pp. 106–107 text

Ground truth (human philological transcription, open-access PhD dissertation):
  Santa Rosa (2012/2013), "Lettere diplomatiche inedite della Russia alla
  Serenissima (1655–1695)", Università degli Studi di Padova, XXIV ciclo,
  Padua Research Archive handle 11577/3423622 (accesso aperto / Accesso gratuito).
  PDF: https://www.research.unipd.it/bitstream/11577/3423622/1/rosa_santa_tesi.pdf

Image processing:
  Renders appendix plates (PDF pages 181, 183, 185) at 250 DPI via pdftoppm,
  crops outer white PDF margin and caption line (preserving all manuscript pixels
  and illumination), and saves RGB JPEGs q=92.

Text processing:
  Deterministically extracts PDF content streams via `mutool show -b` and maps
  the two legacy custom fonts (`EDWLKR+KirillicaWincyr` 0x01–0x1a and
  `CXOYBI+BlackadderITC` thousands sign 0x01 -> U+0482) to standard Unicode
  diplomatic Cyrillic using visually verified glyph tables. Strips editorial
  headers, page numbers, footnote bodies/markers, and line-break bars `|N`,
  normalizes accidental Latin homoglyphs inside Cyrillic words to Cyrillic
  equivalents, collapses stray whitespace after `҂`, NFC-normalizes, and adds
  a trailing newline. Zero LLM edits.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import tempfile
import unicodedata
from typing import Dict, List, Tuple

from PIL import Image

STRATUM_ID = "N286"
SOURCE_SLUG = "asv-venice-muscovite-skoropis"
PDF_NAME = "rosa_santa_tesi.pdf"
PDF_SHA256 = "ba5ce852b0dc4c7f6f08cc3681890c2427c77d79e611f55752e612309e7c5a73"
HANDLE_URL = "https://www.research.unipd.it/handle/11577/3423622"
PDF_URL = "https://www.research.unipd.it/bitstream/11577/3423622/1/rosa_santa_tesi.pdf"
RENDER_DPI = 250

# Visually verified glyph map for EDWLKR+KirillicaWincyr (PDF font object 83)
R83_MAP: Dict[int, str] = {
    0x01: "\u0461",  # ѡ omega
    0x02: "\u0467",  # ѧ little yus
    0x03: "\u046f",  # ѯ ksi
    0x04: "\u0463",  # ѣ yat
    0x05: "\ua657",  # ꙗ iotified a
    0x06: "\u0445",  # х ha
    0x07: "\ua64b",  # ꙋ monograph uk
    0x0c: "\u0473",  # ѳ fita
    0x0d: "\u0455",  # ѕ dze
    0x0e: "\u0406",  # І dotted I
    0x10: "\u0454",  # є Ukrainian ie
    0x14: "\ua657",  # ꙗ iotified a
    0x17: "\u0467",  # ѧ little yus
    0x1a: "\u0445",  # х ha
}

# Visually verified glyph map for CXOYBI+BlackadderITC (PDF font object 94)
R94_MAP: Dict[int, str] = {
    0x01: "\u0482",  # ҂ Cyrillic thousands sign
    0x02: " ",
}

# Accidental Latin homoglyphs in Word source inside Cyrillic words
LATIN_TO_CYR = str.maketrans({
    "A": "\u0410", "B": "\u0412", "C": "\u0421", "E": "\u0415", "H": "\u041d",
    "I": "\u0406", "K": "\u041a", "M": "\u041c", "O": "\u041e", "P": "\u0420",
    "T": "\u0422", "X": "\u0425",
    "a": "\u0430", "c": "\u0441", "e": "\u0435", "i": "\u0456", "o": "\u043e",
    "p": "\u0440", "x": "\u0445", "y": "\u0443",
})

# (page_id, pdf_image_page, tx_stream_oids, header_re, era, letter_label)
LETTERS: List[Tuple[str, int, List[int], str, str, str]] = [
    (
        "asv-1656-07-07-ii",
        181,
        [202],
        r"^.*?II\s+a\.\s*TRASCRIZIONE\s*",
        "1656",
        "Letter II (7 July 1656, Tsar Aleksei Mikhailovich)",
    ),
    (
        "asv-1686-11-05-vii",
        183,
        [314, 318, 322, 326],
        r"^.*?VII\s+a\.\s*TRASCRIZIONE\s*",
        "1686",
        "Letter VII (5 November 1686, co-Tsars Ivan V & Peter I)",
    ),
    (
        "asv-1695-03-18-xiii",
        185,
        [446, 450],
        r"^.*?XIII\s+a\.\s*TRASCRIZIONE\s*",
        "1695",
        "Letter XIII (18 March 1695, co-Tsars Ivan V & Peter I)",
    ),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def get_raw_stream(pdf_path: pathlib.Path, oid: int) -> bytes:
    return subprocess.check_output(["mutool", "show", "-b", str(pdf_path), str(oid)])


def parse_tounicode(pdf_path: pathlib.Path, font_oid: int) -> Dict[int, str]:
    fobj = subprocess.check_output(
        ["mutool", "show", str(pdf_path), str(font_oid)],
        text=True,
        errors="replace",
    )
    m = re.search(r"/ToUnicode\s+(\d+)\s+0\s+R", fobj)
    if not m:
        return {}
    cm = get_raw_stream(pdf_path, int(m.group(1))).decode("latin1")
    mp: Dict[int, str] = {}
    for blk in re.findall(r"beginbfchar(.*?)endbfchar", cm, re.S):
        for k, v in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
            mp[int(k, 16)] = "".join(
                chr(int(v[i : i + 4], 16)) for i in range(0, len(v), 4)
            )
    for blk in re.findall(r"beginbfrange(.*?)endbfrange", cm, re.S):
        for a, b, c in re.findall(
            r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk
        ):
            ia, ib, ic = int(a, 16), int(b, 16), int(c, 16)
            for off in range(ib - ia + 1):
                mp[ia + off] = chr(ic + off)
    return mp


def unescape_pdf_str(b: bytes) -> bytes:
    out = bytearray()
    i = 1
    end = len(b) - 1
    while i < end:
        c = b[i]
        if c == 92:  # backslash
            i += 1
            nc = b[i]
            if nc == ord("n"):
                out.append(10)
            elif nc == ord("r"):
                out.append(13)
            elif nc == ord("t"):
                out.append(9)
            elif nc == ord("b"):
                out.append(8)
            elif nc == ord("f"):
                out.append(12)
            elif 48 <= nc <= 55:
                octs = bytes([nc])
                for _ in range(2):
                    if i + 1 < end and 48 <= b[i + 1] <= 55:
                        i += 1
                        octs += bytes([b[i]])
                    else:
                        break
                out.append(int(octs, 8))
            else:
                out.append(nc)
        else:
            out.append(c)
        i += 1
    return bytes(out)


def extract_stream_text(
    pdf_path: pathlib.Path, oid: int, maps: Dict[str, Dict[int, str]]
) -> str:
    raw = get_raw_stream(pdf_path, oid)
    cur = None
    tokens = re.findall(rb"/R\d+|\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f]+>|Tf|Tj|TJ", raw)
    parts: List[str] = []
    for t in tokens:
        if t.startswith(b"/R"):
            cur = t.decode()
        elif t.startswith(b"(") and cur:
            bs = unescape_pdf_str(t)
            if cur == "/R83":
                for x in bs:
                    if x not in R83_MAP:
                        raise ValueError(f"Unmapped R83 byte 0x{x:02x} in stream {oid}")
                    parts.append(R83_MAP[x])
            elif cur == "/R94":
                for x in bs:
                    if x not in R94_MAP:
                        raise ValueError(f"Unmapped R94 byte 0x{x:02x} in stream {oid}")
                    parts.append(R94_MAP[x])
            elif cur in maps and maps[cur]:
                parts.append("".join(maps[cur].get(x, chr(x)) for x in bs))
            else:
                parts.append(bs.decode("cp1252", "replace"))
    return "".join(parts)


def clean_letter(raw_pages: List[str], header_re: str) -> str:
    stripped = [re.sub(r"^\s*\d+\s*|\s*\d+\s*$", "", p) for p in raw_pages]
    t = " ".join(stripped)
    t = re.sub(header_re, "", t, count=1)
    # Remove Italian footnote bodies at bottom of pages
    t = re.sub(r"\b\d+\s*Così nel manoscritto\.[^.]*\.\s*(?:Sta per:[^.]*\.)?", "", t)
    # Remove mid-word line-break bars like "псков|скаго" and "на|лежат"
    t = re.sub(r"(\S)\|(\d*)(\S)", r"\1\3", t)
    # Remove remaining editorial line-break bars and line numbers
    t = re.sub(r"\|\d*", " ", t)
    # Remove inline footnote markers attached to Cyrillic words (1, 2)
    t = re.sub(r"([\u0400-\u052F\uA640-\uA69F])[12]\b", r"\1", t)
    # Normalize accidental Latin homoglyphs to Cyrillic
    t = t.translate(LATIN_TO_CYR)
    # Remove stray whitespace after Cyrillic thousands sign ҂
    t = re.sub(r"\u0482\s+", "\u0482", t)
    t = re.sub(r"\s+", " ", t).strip()
    return unicodedata.normalize("NFC", t) + "\n"


def crop_photo_box(im: Image.Image) -> Image.Image:
    w, h = im.size
    px = im.load()
    rows: List[int] = []
    for y in range(h):
        nonwhite = sum(
            1 for x in range(w // 8, 7 * w // 8, max(1, w // 32)) if min(px[x, y]) < 245
        )
        if nonwhite > 10:
            rows.append(y)
    if not rows:
        return im
    blocks: List[Tuple[int, int]] = []
    s = e = rows[0]
    for y in rows[1:]:
        if y - e <= 5:
            e = y
        else:
            blocks.append((s, e))
            s = e = y
    blocks.append((s, e))
    y0, y1 = max(blocks, key=lambda b: b[1] - b[0])
    cols: List[int] = []
    for x in range(w):
        nonwhite = sum(
            1
            for y in range(y0 + 50, y1 - 50, max(1, (y1 - y0) // 32))
            if min(px[x, y]) < 245
        )
        if nonwhite > 10:
            cols.append(x)
    x0, x1 = (cols[0], cols[-1]) if cols else (0, w - 1)
    return im.crop((x0, y0, x1 + 1, y1 + 1))


def build(raw_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    pdf_path = raw_dir / PDF_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")
    actual_sha = sha256_file(pdf_path)
    if actual_sha != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: {actual_sha} != {PDF_SHA256}")

    img_dir = out_dir / "images"
    txt_dir = out_dir / "truth"
    img_dir.mkdir(parents=True, exist_ok=True)
    txt_dir.mkdir(parents=True, exist_ok=True)

    maps = {f"/R{oid}": parse_tounicode(pdf_path, oid) for oid in [57, 42, 85, 87, 94]}

    manifest_rows: List[dict] = []
    pair_hashes: List[str] = []
    meta_pages: List[dict] = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        for page_id, pdf_img_page, tx_oids, header_re, era, label in LETTERS:
            # Render appendix plate deterministically
            prefix = tmp_path / f"plate-{pdf_img_page}"
            subprocess.check_call(
                [
                    "pdftoppm",
                    "-png",
                    "-r",
                    str(RENDER_DPI),
                    "-f",
                    str(pdf_img_page),
                    "-l",
                    str(pdf_img_page),
                    str(pdf_path),
                    str(prefix),
                ]
            )
            rendered = next(tmp_path.glob(f"plate-{pdf_img_page}-*.png"))
            im = Image.open(rendered).convert("RGB")
            cropped = crop_photo_box(im)
            img_out = img_dir / f"{page_id}.jpg"
            cropped.save(img_out, format="JPEG", quality=92, optimize=True)
            img_sha = sha256_file(img_out)

            # Extract diplomatic transcription
            raw_pages = [extract_stream_text(pdf_path, oid, maps) for oid in tx_oids]
            text = clean_letter(raw_pages, header_re)
            bad = [
                c
                for c in text
                if ord(c) > 127
                and not (0x0400 <= ord(c) <= 0x052F or 0xA640 <= ord(c) <= 0xA69F)
            ]
            if bad:
                raise ValueError(
                    f"Unexpected non-Cyrillic chars in {page_id}: {[(c, hex(ord(c))) for c in set(bad)]}"
                )
            txt_out = txt_dir / f"{page_id}.txt"
            txt_out.write_text(text, encoding="utf-8")
            txt_bytes = text.encode("utf-8")
            txt_sha = sha256_bytes(txt_bytes)

            pair_hashes.append(f"{page_id}:{img_sha}:{txt_sha}")
            row = {
                "collection": (
                    "Archivio di Stato di Venezia, Collegio, Lettere Principi (1426–1797), "
                    "filza 13 ('Czar di Moscovia'); published with philological transcription "
                    "by Santa Rosa (2012/2013), Università degli Studi di Padova PhD thesis "
                    "(Padua Research Archive 11577/3423622, accesso aperto)"
                ),
                "contamination": (
                    "Open-access Italian university thesis PDF (2013); general web training "
                    "exposure is unknown; appendix manuscript photographs have no embedded "
                    "text layer and are not duplicated in CHURRO-DS"
                ),
                "convention": (
                    "human philological transcription by Santa Rosa (2012/2013) extracted "
                    "deterministically from PDF content streams with visually verified "
                    "KirillicaWincyr/BlackadderITC -> Unicode mapping (ѡ, ѧ, ѯ, ѣ, ꙗ, ꙋ, ѳ, ѕ, І, є, ҂); "
                    "editorial line-break bars, page numbers, and Italian footnote bodies stripped; "
                    "accidental Latin homoglyphs normalized to Cyrillic; NFC-normalized single paragraph; "
                    "superscript vynosnye brought down inline by editor; abbreviations not expanded; "
                    "no titlos/breathing marks; zero LLM edits"
                ),
                "era": era,
                "height": cropped.height,
                "image_sha256": img_sha,
                "image_url": PDF_URL,
                "item_url": HANDLE_URL,
                "kind": f"17th-century Muscovite chancery diplomatic letter (skoropis with gold illumination), {label}",
                "language": "Russian",
                "licence": (
                    "Open-access institutional repository deposit (Padua Research Archive, "
                    "accesso aperto / Accesso gratuito); original 1656–1695 archival manuscripts "
                    "in public domain (ASV Venezia)"
                ),
                "licence_permits_images": False,
                "page_id": page_id,
                "publish_image": False,
                "reference_url": HANDLE_URL,
                "script": "Cyrs",
                "source": SOURCE_SLUG,
                "source_metadata_sha256": PDF_SHA256,
                "source_page": pdf_img_page,
                "stratum": STRATUM_ID,
                "truth_chars": len(text.rstrip("\n")),
                "truth_lines": 1,
                "truth_sha256": txt_sha,
                "width": cropped.width,
            }
            manifest_rows.append(row)
            meta_pages.append(
                {
                    "page_id": page_id,
                    "label": label,
                    "pdf_image_page": pdf_img_page,
                    "tx_stream_oids": tx_oids,
                    "width": cropped.width,
                    "height": cropped.height,
                    "image_sha256": img_sha,
                    "truth_chars": row["truth_chars"],
                    "truth_sha256": txt_sha,
                }
            )

    source_pairs_sha = sha256_bytes("\n".join(pair_hashes).encode("utf-8"))
    manifest_out = out_dir / "manifest-ext-v1.jsonl"
    manifest_out.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in manifest_rows)
        + "\n",
        encoding="utf-8",
    )
    meta = {
        "stratum": STRATUM_ID,
        "source": SOURCE_SLUG,
        "slot_id": "ru-hw-muscovite-skoropis",
        "scarce_fallback": True,
        "pdf_sha256": PDF_SHA256,
        "source_pairs_sha256": source_pairs_sha,
        "page_count": len(manifest_rows),
        "total_truth_chars": sum(r["truth_chars"] for r in manifest_rows),
        "pages": meta_pages,
    }
    (out_dir / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Built {STRATUM_ID} ({len(manifest_rows)} pages, "
        f"{meta['total_truth_chars']} chars) -> {out_dir}\n"
        f"source_pairs_sha256: {source_pairs_sha}"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw-dir", type=pathlib.Path, required=True)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    build(args.raw_dir, args.out_dir)


if __name__ == "__main__":
    main()
