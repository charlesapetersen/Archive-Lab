#!/usr/bin/env python3
"""Build L196: Wiradyuri, Burreba-burreba, and Ngunawal (NSW, Australia), Mathews (1904).

Source:
  R. H. Mathews, L.S.,
  "The Wiradyuri and Other Languages of New South Wales,"
  *The Journal of the Anthropological Institute of Great Britain and Ireland*,
  Vol. 34 (1904), pp. 284-305.
  - Public-domain scan PDF (Internet Archive, non-Google):
      https://archive.org/download/sim_royal-anthropological-institute-of-great-britain-ireland_1904_34/sim_royal-anthropological-institute-of-great-britain-ireland_1904_34.pdf
      SHA-256: 8cde2795e2046ef0a956694b347815be85dde0bf2c362b6d9bddef04b44b872b
  - Human-proofread transcription (Tier 2 external-human-unreviewed):
      https://www.gutenberg.org/cache/epub/18978/pg18978.txt
      (Project Gutenberg eBook #18978, released 2006-08-03.)

Pages kept:
  12 consecutive crisp single-column grammar, paradigm, and ethnography pages:
  printed pp. 284-295 (PDF pp. 322-333, constant offset +38).
  Covers three Australian Aboriginal (Pama-Nyungan, NSW) languages:
    - Wiradyuri (ISO 639-3: wrh): pp. 284-291
    - Burreba-burreba / Burêba (Wemba-Wemba/Barababaraba, rbp): pp. 291-294
    - Ngunawal (ISO 639-3: xul): pp. 294-295

Diplomatic fixes applied against the visually inspected 1904 page scans:
  - Restores diacritics dropped in PG #18978 ASCII (â, ê, û, ŭ, ñ, é, á, ü, etc.)
    confirmed directly on the 1904 page images.
  - Fixes minor PG #18978 OCR/proofreading typos confirmed against the scans
    (e.g. 'Synposis' -> 'Synopsis', 'Guenther' -> 'Günther', 'gramatical' ->
    'grammatical', 'opossume' -> 'opossum', 'tneses' -> 'tenses', 'sbuject' ->
    'subject', 'MIrriwung' -> 'Mirriwung').
  - Attaches each page's printed footnotes (for pp. 284, 285, 289, 292, 294, 295)
    at the bottom of that page's text, omitting running heads/page numbers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

STRATUM = "L196"
SOURCE = "wiradyuri-mathews-1904"
PDF_NAME = "sim_royal-anthropological-institute-of-great-britain-ireland_1904_34.pdf"
PDF_SHA256 = "8cde2795e2046ef0a956694b347815be85dde0bf2c362b6d9bddef04b44b872b"
IA_URL = "https://archive.org/details/sim_royal-anthropological-institute-of-great-britain-ireland_1904_34"
PG_URL = "https://www.gutenberg.org/ebooks/18978"
REF_URL = "https://www.gutenberg.org/cache/epub/18978/pg18978.txt"

# (printed_page, pdf_page, start_anchor, footnotes_keys)
PAGES: list[tuple[int, int, str, list[int]]] = [
    (284, 322, "THE WIRADYURI AND OTHER LANGUAGES OF NEW SOUTH WALES.", [1, 2, 3, 4]),
    (285, 323, "Wiradyuri natives at", [5, 6, 7]),
    (286, 324, "_T_ is interchangeable with _d_;", []),
    (287, 325, "The accusative is the same as the simple nominative, as will be seen", []),
    (288, 326, "There are other forms of the objective case", []),
    (289, 327, "Dual     1st Person We, incl., beat", [8]),
    (290, 328, "_Reciprocal_.", []),
    (291, 329, "How, _widdyallangalu?_", []),
    (292, 330, "_Number_.--_Wuthu kurumbirt_,", [9]),
    (293, 331, "verb there are, however, no regular modifications", []),
    (294, 332, "Initiation Ceremonies and Marriage Laws.", [10, 11, 12, 13]),
    (295, 333, "The Ngunawal is one of an aggregate of tribes", [14, 15]),
]

# Visually verified diplomatic fixes (per printed page): list of (old, new).
# Each target must occur at least once on its page.
DIPLOMATIC_FIXES: dict[int, list[tuple[str, str]]] = {
    284: [
        ("Synposis.", "Synopsis."),
        ("Guenther", "Günther"),
    ],
    285: [
        ("Wellington,[1]", "Wellington, New South Wales,[1]"),
        ("Guenther", "Günther"),
        ("gramatical", "grammatical"),
        ("Spanish n is frequent.", "Spanish ñ is frequent."),
        ("w always commences", "W always commences"),
        # Footnote 2 (PG [6]) typo: "Roy Soc." -> "Roy. Soc."
        ("Journ. Roy Soc. N.S. Wales", "Journ. Roy. Soc. N.S. Wales"),
    ],
    286: [
        ("thus: a, e, u.", "thus: â, ê, û."),
        ("short sound of u is marked u.", "short sound of u is marked ŭ."),
        ("men or gibir", "mên or gibir"),
        ("bulladyeru", "bulládyeru"),
        ("Ngurun burramai", "Nguruñ burramai"),
        ("ngurun bidyur", "nguruñ bidyur"),
        ("bulgang or burgan", "bŭlgang or bŭrgan"),
        ("opossume ate.", "opossum ate."),
        ("dhe,", "dhé,"),
        ("Bulladyerudu", "Bulládyerudu"),
        ("bume,", "bumé,"),
        ("Mengu", "Méngu"),
        ("Bulladyerugu", "Bulládyerugu"),
    ],
    287: [
        ("mendu wagan burgandu bume,", "mêndu wagan bŭrgandu bume,"),
        ("dha-u munun.", "dhâ-u munun."),
        ("Dha-ugu munungu,", "Dhâ-ugu munungu,"),
        ("Dha-wadyi munundyi,", "Dhâ-wadyi munundyi,"),
    ],
    288: [
        ("minyanggulman?", "minyanggulmañ?"),
    ],
    289: [
        ("Bumulbendhu.", "Bumulbéndhu."),
        ("Bumedhu.", "Bumédhu."),
        ("tneses,", "tenses,"),
        ("Bumulbenli,", "Bumulbénli,"),
        ("Ngulli bumulben.", "Ngulli bumulbén."),
        ("Bumulngurrigiridu.", "Bumulngurrigiridu."),
        ("Bumungadyillindyu.", "Bumŭngadyilliñdyu."),
    ],
    290: [
        ("bumullen.", "bumullên."),
        ("banganañ", "banganañ"),
        ("banganan.", "banganañ."),
        ("Yere,", "Yêre,"),
        ("Yeregwala,", "Yêregwala,"),
        ("Ngunnungalagal,", "Ngunnungalâgal,"),
        ("Murradhulbul,", "Murradhūlbul,"),
    ],
    291: [
        ("Widdyunggawa", "Widdyunggâwa"),
        ("Ngunbai,", "Ngŭnbai,"),
        ("Bureba,", "Burêba,"),
        ("leurk,", "lêurk,"),
        ("kurregurk,", "kurregŭrk,"),
        ("gure mamuk,", "guré mamuk,"),
        ("gure babuk,", "guré babuk,"),
        ("burdumin,", "bŭrdumin,"),
        ("leuru wirringal kurgin,", "lêuru wirringal kŭrgin,"),
        ("gure bundin,", "guré bŭndin,"),
        ("leurgety larnuk,", "lêurgety lârnuk,"),
        ("gure duggin wanu,", "guré duggin wanu,"),
        ("larngak,", "lârngak,"),
    ],
    292: [
        ("Yangureuk.", "Yangurêuk."),
        ("Yandeuk.", "Yandêuk."),
        ("Ngut", "Ngût"),
        ("Ngûteuk.", "Ngûteûk."),
    ],
    293: [
        ("Ngaty tyilben.", "Ngaty tyilbên."),
        ("Ngaty tyilben mumbun.", "Ngaty tyilbên mumbŭn."),
    ],
    294: [
        ("in 1896, described the Bunan", "in 1896, I described the Bunan"),
        ('"The Burbung, etc.,', '"The Bûrbung, etc.,'),
        ("pp. 263-364.", "pp. 263-264."),
    ],
    295: [
        ("sbuject", "subject"),
        ("ngubumuin,", "ngubumuiñ,"),
        ("nguburin dyuinga,", "nguburiñ dyuiñga,"),
        ("instrument, a spear,", "instrument, spear,"),
        ("MIrriwung.", "Mirriwung."),
    ],
}

# Exact footnote number remapping from PG global [1..15] to printed page superscripts
FOOTNOTE_LOCAL_MAP: dict[int, dict[int, int]] = {
    284: {1: 1, 2: 2, 3: 3, 4: 4},
    285: {5: 1, 6: 2, 7: 3},
    289: {8: 1},
    292: {9: 1},
    294: {10: 1, 11: 2, 12: 3, 13: 4},
    295: {14: 1, 15: 2},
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


def clean_pg_block(block: str) -> str:
    """Collapse soft wraps inside prose paragraphs, preserving table-like lines and stripping _italics_."""
    lines_out: list[str] = []
    for para in re.split(r"\n\s*\n", block.strip()):
        raw_lines = para.splitlines()
        # Preserve multi-column paradigm/table blocks (leading spaces or 2+ internal spaces)
        is_table = any(
            l.startswith(" ") or re.search(r"  +\S", l.strip())
            for l in raw_lines
            if l.strip()
        )
        if is_table:
            for l in raw_lines:
                cleaned = l.replace("_", "").rstrip()
                cleaned = re.sub(r"\s+", " ", cleaned).strip()
                if cleaned:
                    lines_out.append(cleaned)
        else:
            joined = re.sub(r"\s+", " ", para).strip().replace("_", "")
            if joined:
                lines_out.append(joined)
    return "\n".join(lines_out)


def parse_footnotes(txt: str) -> dict[int, str]:
    start = txt.rfind("[1] ")
    end = txt.find("[16] ", start)
    if start < 0 or end < 0:
        raise ValueError("Could not locate footnotes [1]..[15] in pg18978.txt")
    fn_block = txt[start:end]
    notes: dict[int, str] = {}
    parts = re.split(r"(?m)^\[(\d+)\]\s+", fn_block)
    for i in range(1, len(parts), 2):
        num = int(parts[i])
        body = re.sub(r"\s+", " ", parts[i + 1]).strip().replace("_", "")
        notes[num] = body
    return notes


def extract_pages(txt_path: Path) -> dict[int, str]:
    txt = txt_path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    footnotes = parse_footnotes(txt)

    s = txt.find("THE WIRADYURI AND OTHER LANGUAGES OF NEW SOUTH WALES.")
    e = txt.find("The other cases are also declined like the nouns.", s)
    if s < 0 or e < 0:
        raise ValueError("Could not locate pp. 284-295 span in pg18978.txt")
    span = txt[s:e]

    # Locate raw anchors before cleaning so table spacing matches accurately
    cuts: list[tuple[int, int, int, list[int]]] = []
    pos = 0
    for pno, pdfp, anc, fn_keys in PAGES:
        if anc == "Dual     1st Person We, incl., beat":
            idx = span.find("Dual     1st Person", pos)
        else:
            idx = span.find(anc, pos)
        if idx < 0:
            raise ValueError(f"Anchor not found for p.{pno} (PDF {pdfp}): {anc!r}")
        cuts.append((pno, pdfp, idx, fn_keys))
        pos = idx + 10

    pages: dict[int, str] = {}
    for i, (pno, _pdfp, idx, fn_keys) in enumerate(cuts):
        nxt = cuts[i + 1][2] if i + 1 < len(cuts) else len(span)
        raw_body = span[idx:nxt].strip()
        body = clean_pg_block(raw_body)
        if fn_keys:
            fn_lines = [f"[{FOOTNOTE_LOCAL_MAP[pno][k]}] {footnotes[k]}" for k in fn_keys]
            body = body + "\n" + "\n".join(fn_lines)
        # Re-number inline footnote refs on this page to match the printed page
        for gnum, lnum in FOOTNOTE_LOCAL_MAP.get(pno, {}).items():
            if gnum != lnum:
                body = body.replace(f"[{gnum}]", f"__FN{lnum}__")
        for gnum, lnum in FOOTNOTE_LOCAL_MAP.get(pno, {}).items():
            if gnum != lnum:
                body = body.replace(f"__FN{lnum}__", f"[{lnum}]")

        for old, new in DIPLOMATIC_FIXES.get(pno, []):
            if old == new:
                continue
            if old not in body:
                raise ValueError(f"Expected diplomatic fix target missing on p.{pno}: {old!r}")
            body = body.replace(old, new)

        # Normalize ASCII double-hyphens to em-dashes matching 1904 print
        body = body.replace("--", "—")
        pages[pno] = body.strip() + "\n"
    return pages


def build(src_dir: Path, out_dir: Path, dpi: int = 200) -> dict[str, Any]:
    pdf_path = src_dir / PDF_NAME
    txt_path = src_dir / "pg18978.txt"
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
        "R. H. Mathews, 'The Wiradyuri and Other Languages of New South Wales', "
        "Journal of the Anthropological Institute of Great Britain and Ireland, "
        "vol. 34 (1904), pp. 284-305 (Internet Archive "
        "sim_royal-anthropological-institute-of-great-britain-ireland_1904_34)"
    )
    convention = (
        "Project Gutenberg eBook #18978 transcription split across 12 visually verified "
        "consecutive grammar, paradigm, and ethnography pages (printed pp. 284-295 / "
        "PDF pp. 322-333); PG underscore italic markup stripped; ASCII '--' normalized "
        "to em-dash '—'; printed footnotes attached at bottom of pages carrying them "
        "(pp. 284, 285, 289, 292, 294, 295) and running heads/page numbers omitted; "
        "dropped diacritics (â, ê, û, ŭ, ñ, é, á, ü, ū) and minor PG typos restored "
        "against the 1904 page scans."
    )
    licence = (
        "1904 Journal of the Anthropological Institute of Great Britain and Ireland "
        "(public domain; Internet Archive) and Project Gutenberg eBook #18978 "
        "(public domain in the USA)"
    )
    contamination = (
        "Public Internet Archive 1904 scan and Project Gutenberg eBook #18978 "
        "transcription. See L196-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for printed_page, pdf_page, _anc, _fns in PAGES:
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
            "era": "1904",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": (
                "Early 20th-century printed grammar, paradigms, and ethnography "
                "(Wiradyuri, Burreba-burreba, and Ngunawal; New South Wales, Australia)"
            ),
            "language": "Wiradyuri / Burreba-burreba / Ngunawal / English",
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
