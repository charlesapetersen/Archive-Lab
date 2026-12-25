#!/usr/bin/env python3
"""Build L189: Brahui (Brahoe, ISO 639-3: brh) Synoptical Grammar, Bellew (1874).

Source:
  Henry Walter Bellew, C.S.I.,
  *From the Indus to the Tigris: A Narrative of a Journey Through the Countries
  of Balochistan, Afghanistan, Khorassan and Iran, in 1872, Together with a
  Synoptical Grammar and Vocabulary of the Brahoe Language*,
  London: Trübner & Co., 1874 (Appendix A, pp. 473–482).
  - Public-domain scan PDF (Google Books / Internet Archive):
      https://archive.org/download/fromindustotigr00bellgoog/fromindustotigr00bellgoog.pdf
      SHA-256: 5f8b76b20f90020e547d8bcf6ba57e1a1fc46bdf0a7cbbb49529fbafaba00439
  - Human-proofread transcription (Tier 2 external-human-unreviewed):
      https://www.gutenberg.org/ebooks/74127.txt.utf-8
      (Project Gutenberg #74127, released July 25, 2024.)

Pages kept:
  10 consecutive crisp, footnote-free grammar and paradigm pages:
  printed pp. 473–482 (PDF pp. 484–493, constant offset +11).

Diplomatic fixes applied against the visually inspected 1874 page scans:
  - p. 473: restores acute accents lost/garbled in PG #74127 italic declension
    tables (kasarúk -> kasarák, kasaryún -> kasaryán, urátyún -> urátyán,
    húli -> húlí, húlik -> húlík, húlityún -> húlityán, húlíkyún -> húlíkyán).
  - p. 474: removes stray acute accent ('kóchak' -> 'kochak').
  - p. 478: fixes 'num morore' -> 'num marore' and 'ní bank-bar' -> 'ní barak-bar'.
  - p. 480: fixes 'wilt have gone.' -> 'will have gone.' on 'o koe'.
  - Preserves genuine 1874 printer's typos confirmed on zoomed crops:
    p. 479 'num barure' and 'o hinásas ... had gone.'; p. 481 'num halkere';
    p. 482 'o kaloe' and 'num khalk mabo be thou beaten.'.
  - Excludes running headers ('APPENDIX.' / page numbers) and printer signatures
    ('2 H' on p. 473, '2 I' on p. 481).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

STRATUM = "L189"
SOURCE = "brahui-bellew-1874"
PDF_SHA256 = "5f8b76b20f90020e547d8bcf6ba57e1a1fc46bdf0a7cbbb49529fbafaba00439"
IA_URL = "https://archive.org/details/fromindustotigr00bellgoog"
PG_URL = "https://www.gutenberg.org/ebooks/74127"
REF_URL = "https://www.gutenberg.org/ebooks/74127.txt.utf-8"

# (printed_page, pdf_page, start_line_0based_prefix, end_before_prefix_or_None)
# Line boundaries are matched by exact substring search in the cleaned Appendix A block.
PAGE_CUTS: list[tuple[int, int, str]] = [
    (473, 484, "APPENDIX."),
    (474, 485, "simple affix e means at, to,"),
    (475, 486, "Nom. & Acc. ní thou, thee."),
    (476, 487, "Nom. & Acc. der who? whom?"),
    (477, 488, "Some verbs form the past tenses on a different root"),
    (478, 489, "í masunut I had been."),
    (479, 490, "í barew I will come."),
    (480, 491, "í kot I will have gone."),
    (481, 492, "í karot I will have done."),
    (482, 493, "í khalot I will have beaten."),
]
END_MARKER = "he did not do it—"

# Visually verified diplomatic fixes per printed page: list of (old, new)
DIPLOMATIC_FIXES: dict[int, list[tuple[str, str]]] = {
    473: [
        ("kasarúk", "kasarák"),
        ("kasaryún", "kasaryán"),
        ("urátyún", "urátyán"),
        ("húlityún", "húlityán"),
        ("húlikyún", "húlíkyán"),
        ("húlik", "húlík"),
        ("Nom. húli a horse.", "Nom. húlí a horse."),
        ("Voc. ore húli O horse!", "Voc. ore húlí O horse!"),
    ],
    474: [
        ("kóchak", "kochak"),
    ],
    478: [
        ("num morore", "num marore"),
        ("ní bank-bar", "ní barak-bar"),
    ],
    480: [
        ("o koe he, etc. wilt have ofk kor they will have", "o koe he, etc. will have ofk kor they will have"),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def png_dimensions(path: Path) -> tuple[int, int]:
    from PIL import Image

    with Image.open(path) as im:
        return im.size


def normalize_appendix_lines(raw_block: str) -> str:
    """Strip PG underscore italics and normalize internal line/table spacing."""
    out: list[str] = []
    # Rejoin split table cells that PG wrapped across two lines with leading spaces
    raw_lines = raw_block.replace("\r\n", "\n").splitlines()
    merged: list[str] = []
    for raw in raw_lines:
        stripped = raw.replace("_", "").strip()
        if not stripped:
            merged.append("")
            continue
        # Join wrapped continuation fragments inside paradigm tables:
        # e.g. "Nom. &                                _Nom. &"
        #      " Acc._   í      _I, me_.                Acc._   nan     _we, us_."
        if merged and re.match(r"^(Acc\.|being\.|been\.|come\.|gone\.|done\.|beaten\.)", stripped):
            prev = merged[-1]
            merged[-1] = prev + " " + stripped
        else:
            merged.append(stripped)

    for line in merged:
        if not line:
            out.append("")
            continue
        clean = re.sub(r"\s+", " ", line).strip()
        # Normalize split "Nom. & Acc." rows that merged from two-column header
        clean = clean.replace("Nom. & Nom. & Acc.", "Nom. & Acc.")
        out.append(clean)

    # Collapse multiple blank lines to single blank line
    final: list[str] = []
    prev_blank = True
    for line in out:
        if not line:
            if not prev_blank:
                final.append("")
            prev_blank = True
        else:
            final.append(line)
            prev_blank = False
    return "\n".join(final).strip() + "\n"


def extract_pages(txt_path: Path) -> dict[int, str]:
    raw = txt_path.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
    s = raw.find("APPENDIX.\n\nA.\n\nSYNOPTICAL GRAMMAR")
    if s < 0:
        raise ValueError("Could not find Appendix A start in pg74127.txt")
    e = raw.find("BRAHOE VOCABULARY.", s)
    if e < 0:
        raise ValueError("Could not find BRAHOE VOCABULARY end marker in pg74127.txt")
    block = normalize_appendix_lines(raw[s:e])

    end_idx = block.find(END_MARKER)
    if end_idx < 0:
        raise ValueError(f"Could not find end marker {END_MARKER!r}")
    block = block[:end_idx].rstrip() + "\n"

    cuts: list[tuple[int, int, int]] = []
    pos = 0
    for pno, pdfp, anc in PAGE_CUTS:
        idx = block.find(anc, pos)
        if idx < 0:
            raise ValueError(f"Anchor not found for p.{pno} (PDF {pdfp}): {anc!r}")
        # For p.474..p.482, back up to keep any immediately preceding heading like "Past." / "Future Past."
        cuts.append((pno, pdfp, idx))
        pos = idx + len(anc)

    # Adjust page cuts so section headers ("Past.", "Future Past.", "Singular. Plural.")
    # belong to the printed page where they appear in the 1874 book.
    def back_to_heading(text: str, idx: int, token: str) -> int:
        sub = text.rfind(token, max(0, idx - 120), idx)
        if sub < 0:
            raise ValueError(f"Heading {token!r} not found before offset {idx}")
        return sub

    # p.475 starts with SINGULAR. / PLURAL. before Nom. & Acc. ní
    # p.476 starts with SINGULAR AND PLURAL. before Nom. & Acc. der
    # p.478 starts with Past. before í masunut
    # p.479 starts with Future Present. before í barew
    # p.480 starts with Future Past. before í kot
    # p.481 starts with Future Past. before í karot
    # p.482 starts with Future Past. before í khalot
    adjust: dict[int, str] = {
        475: "SINGULAR. PLURAL.",
        476: "SINGULAR AND PLURAL.",
        478: "Past.",
        479: "Future Present.",
        480: "Future Past.",
        481: "Future Past.",
        482: "Future Past.",
    }
    fixed_cuts: list[tuple[int, int, int]] = []
    for pno, pdfp, idx in cuts:
        if pno in adjust:
            idx = back_to_heading(block, idx, adjust[pno])
        fixed_cuts.append((pno, pdfp, idx))

    pages: dict[int, str] = {}
    for i, (pno, _pdfp, idx) in enumerate(fixed_cuts):
        nxt = fixed_cuts[i + 1][2] if i + 1 < len(fixed_cuts) else len(block)
        body = block[idx:nxt].strip() + "\n"
        # p.473 ends mid-sentence before "simple affix e means..."
        # Ensure we don't duplicate or drop anything
        for old, new in DIPLOMATIC_FIXES.get(pno, []):
            if old not in body:
                raise ValueError(f"Diplomatic fix target missing on p.{pno}: {old!r}")
            body = body.replace(old, new)
        pages[pno] = body
    return pages


def build(src_dir: Path, out_dir: Path, dpi: int = 200) -> dict[str, Any]:
    pdf_path = src_dir / "fromindustotigr00bellgoog.pdf"
    txt_path = src_dir / "pg74127.txt"
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)
    if not txt_path.is_file():
        raise FileNotFoundError(txt_path)

    pdf_sha = sha256_file(pdf_path)
    if pdf_sha != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: {pdf_sha} != {PDF_SHA256}")

    pages = extract_pages(txt_path)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    collection = (
        "Henry Walter Bellew, From the Indus to the Tigris (London: Trübner & Co., 1874; "
        "Appendix A: Synoptical Grammar and Vocabulary of the Brahoe Language; "
        "Internet Archive fromindustotigr00bellgoog)"
    )
    convention = (
        "Project Gutenberg eBook #74127 transcription split across 10 visually verified "
        "consecutive grammar and paradigm pages (printed pp. 473-482 / PDF pp. 484-493); "
        "PG underscore italic markup stripped; running headers, page numbers, and printer "
        "signatures ('2 H', '2 I') excluded; horizontal table spaces collapsed to single "
        "spaces in row-by-row reading order. Diplomatic fixes applied against the 1874 scans: "
        "p. 473 declension acute accents (kasarák, kasaryán, urátyán, húlí, húlík, húlityán, "
        "húlíkyán); p. 474 'kóchak' -> 'kochak'; p. 478 'num morore' -> 'num marore' and "
        "'ní bank-bar' -> 'ní barak-bar'; p. 480 'wilt have gone.' -> 'will have gone.'. "
        "Preserves genuine 1874 printer's typos verified on zoomed crops (p. 479 'num barure', "
        "'o hinásas ... had gone.'; p. 481 'num halkere'; p. 482 'o kaloe', "
        "'num khalk mabo be thou beaten.')."
    )
    licence = (
        "1874 Trübner & Co. publication (public domain; Google Books / Internet Archive) "
        "and Project Gutenberg eBook #74127 (public domain in the USA)"
    )
    contamination = (
        "Public Internet Archive 1874 scan and Project Gutenberg eBook #74127 "
        "transcription. See L189-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for printed_page, pdf_page, _anc in PAGE_CUTS:
        page_id = f"p{pdf_page:03d}"
        png_path = pages_dir / f"{SOURCE}__{page_id}.png"
        txt_out = pages_dir / f"{SOURCE}__{page_id}.txt"

        subprocess.run(
            [
                "pdftoppm", "-png", "-r", str(dpi), "-gray", "-singlefile",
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
            "era": "1874",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": "19th-century printed synoptical grammar with morphological paradigms (Brahui / Brahoe in Latin transcription with English glosses)",
            "language": "Brahui",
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
