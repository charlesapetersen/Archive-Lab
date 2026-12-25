#!/usr/bin/env python3
"""Build L197: Gombo Zhèbes — Little Dictionary of Creole Proverbs (Hearn 1885).

Source:
  Lafcadio Hearn,
  "Gombo Zhèbes." Little Dictionary of Creole Proverbs, Selected from Six Creole
  Dialects. Translated into French and into English, with Notes, Complete Index
  to Subjects and Some Brief Remarks upon the Creole Idioms of Louisiana.
  New York: Will H. Coleman, 1885.
  - Public-domain scan PDF (Internet Archive, University of Toronto, non-Google):
      https://archive.org/download/gombozhbeslitt00hearuoft/gombozhbeslitt00hearuoft.pdf
  - Human-proofread transcription (Tier 2 external-human-unreviewed, PGDP):
      https://www.gutenberg.org/cache/epub/44866/pg44866.txt
      (Project Gutenberg eBook #44866.)

Pages kept:
  12 consecutive crisp single-column dictionary pages:
  printed pp. 27-38 (PDF pp. 35-46, constant offset +8), proverbs 219-341.
  Six French-lexifier Creole dialects, predominantly Caribbean/Latin America:
    Martinique (42), Trinidad (18), Hayti (7), Guyane/Guyana (5),
    plus Louisiana (20) and Mauritius (30).

Page-local alignment:
  - Running heads ("LITTLE DICTIONARY OF CREOLE PROVERBS.") and page numbers
    are omitted from truth text.
  - PG sequential footnote numbers [91]..[143] are mapped to their exact
    page-local printed numbers (1, 2, ...), with each page's footnotes placed
    at the bottom of that page's truth text.
  - PG italic markers (_text_) are stripped, '--' is normalized to '—', and
    '* ' after proverb numbers is tightened to '*' to match the 1885 print.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

STRATUM = "L197"
SOURCE = "creole-gombo-hearn-1885"
PDF_NAME = "gombozhbeslitt00hearuoft.pdf"
PG_NAME = "pg44866.txt"
PDF_URL = "https://archive.org/download/gombozhbeslitt00hearuoft/gombozhbeslitt00hearuoft.pdf"
PG_URL = "https://www.gutenberg.org/cache/epub/44866/pg44866.txt"
EDITION_URL = "https://www.gutenberg.org/ebooks/44866"
COLLECTION = (
    "Lafcadio Hearn, 'Gombo Zhèbes.' Little Dictionary of Creole Proverbs, "
    "Selected from Six Creole Dialects (New York: Will H. Coleman, 1885; "
    "Internet Archive gombozhbeslitt00hearuoft, University of Toronto)"
)
CONVENTION = (
    "Project Gutenberg eBook #44866 (PGDP) transcription split across 12 visually "
    "verified consecutive dictionary pages (printed pp. 27-38 / PDF pp. 35-46, "
    "proverbs 219-341); PG underscore italic markup stripped; ASCII '--' normalized "
    "to em-dash '—'; '* ' after proverb numbers tightened to '*'; PG sequential "
    "footnote numbers [91]-[143] mapped to page-local printed numbers (1, 2, ...) "
    "and attached at bottom of each page; running heads and page numbers omitted."
)
CONTAMINATION = (
    "Public Internet Archive 1885 scan (University of Toronto, non-Google) and "
    "Project Gutenberg eBook #44866 transcription. See L197-churro-audit.json."
)
LICENCE = (
    "1885 Will H. Coleman edition (public domain; Internet Archive / University of "
    "Toronto) and Project Gutenberg eBook #44866 (public domain in the USA)"
)


def png_dimensions(path: Path) -> tuple[int, int]:
    with path.open("rb") as f:
        header = f.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {path}")
    width, height = struct.unpack(">II", header[16:24])
    return width, height

# (printed_page, pdf_page, start_proverb, end_proverb_exclusive)
PAGE_SPECS: list[tuple[int, int, int, int]] = [
    (27, 35, 219, 230),
    (28, 36, 230, 242),
    (29, 37, 242, 253),
    (30, 38, 253, 262),
    (31, 39, 262, 273),
    (32, 40, 273, 284),
    (33, 41, 284, 295),
    (34, 42, 295, 305),
    (35, 43, 305, 316),
    (36, 44, 316, 325),
    (37, 45, 325, 337),
    (38, 46, 337, 342),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_pg_markup(text: str) -> str:
    # Strip PG italic underscores without disturbing embedded apostrophes
    text = text.replace("_", "")
    # Normalize ASCII double-dash to em-dash
    text = text.replace("--", "—")
    # Tighten proverb asterisk spacing: "284. * Ravette" -> "284. *Ravette"
    text = re.sub(r"(?m)^(\d+\.\s+)\*\s+", r"\1*", text)
    return text


def split_body_and_footnotes(chunk: str) -> tuple[str, list[str]]:
    """Split a page's PG chunk into proverb body text and page-local footnote blocks.

    In PG #44866, footnotes appear inline right after the proverb that cites them,
    as indented blocks starting with `  [NN] ...`.
    We extract those blocks, renumber `[NN]` to page-local `1`, `2`, ..., and
    return `(body, footnotes)`.
    """
    lines = chunk.splitlines()
    body_lines: list[str] = []
    footnotes: list[tuple[str, list[str]]] = []
    in_fn = False
    cur_id = ""
    cur_lines: list[str] = []

    fn_start_re = re.compile(r"^  \[(\d+)\]\s+(.*)$")
    next_prov_re = re.compile(r"^\d+\.\s")

    for line in lines:
        m = fn_start_re.match(line)
        if m:
            if in_fn and cur_lines:
                footnotes.append((cur_id, cur_lines))
            in_fn = True
            cur_id = m.group(1)
            cur_lines = [m.group(2).rstrip()]
            continue
        if in_fn:
            if next_prov_re.match(line):
                footnotes.append((cur_id, cur_lines))
                in_fn = False
                cur_id = ""
                cur_lines = []
                body_lines.append(line.rstrip())
            else:
                cur_lines.append(line.rstrip())
        else:
            body_lines.append(line.rstrip())

    if in_fn and cur_lines:
        footnotes.append((cur_id, cur_lines))

    body_text = "\n".join(body_lines).strip()
    id_to_local = {orig_id: str(idx + 1) for idx, (orig_id, _) in enumerate(footnotes)}

    # Replace inline `[NN]` citations in body text with page-local superscript/number
    def repl_cite(match: re.Match[str]) -> str:
        orig_id = match.group(1)
        return id_to_local.get(orig_id, match.group(0))

    body_text = re.sub(r"\[(\d+)\]", repl_cite, body_text)
    body_text = clean_pg_markup(body_text)
    # Collapse excess blank lines and join wrapped paragraphs cleanly per line group
    body_text = re.sub(r"\n{3,}", "\n\n", body_text)

    fn_texts: list[str] = []
    for idx, (_orig_id, flines) in enumerate(footnotes, start=1):
        # Strip common 2-space indent
        stripped = [ln[2:] if ln.startswith("  ") else ln for ln in flines]
        joined = "\n".join(stripped).strip()
        joined = re.sub(r"\n{3,}", "\n\n", joined)
        joined = clean_pg_markup(joined)
        fn_texts.append(f"{idx} {joined}")

    return body_text, fn_texts


def extract_page_text(pg_text: str, start_prov: int, end_prov: int) -> tuple[str, int]:
    m0 = re.search(rf"(?m)^{start_prov}\.\s", pg_text)
    m1 = re.search(rf"(?m)^{end_prov}\.\s", pg_text)
    if not m0 or not m1 or m1.start() <= m0.start():
        raise ValueError(f"Could not locate proverb boundary {start_prov}..{end_prov}")
    chunk = pg_text[m0.start():m1.start()]
    body, footnotes = split_body_and_footnotes(chunk)
    parts = [body]
    if footnotes:
        parts.append("\n".join(footnotes))
    full = "\n\n".join(parts).strip() + "\n"
    return full, len(footnotes)


def render_page(pdf_path: Path, pdf_page: int, out_png_stem: Path, dpi: int) -> Path:
    cmd = [
        "pdftoppm",
        "-png",
        "-r",
        str(dpi),
        "-singlefile",
        "-f",
        str(pdf_page),
        "-l",
        str(pdf_page),
        str(pdf_path),
        str(out_png_stem),
    ]
    subprocess.run(cmd, check=True)
    return out_png_stem.with_suffix(".png")


def build(src_dir: Path, out_dir: Path, dpi: int = 200) -> dict:
    pdf_path = src_dir / PDF_NAME
    pg_path = src_dir / PG_NAME
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)
    if not pg_path.is_file():
        raise FileNotFoundError(pg_path)

    pg_text = pg_path.read_text(encoding="utf-8")
    pdf_sha = sha256_file(pdf_path)
    pg_sha = sha256_file(pg_path)

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict] = []
    for printed_page, pdf_page, start_prov, end_prov in PAGE_SPECS:
        page_id = f"p{pdf_page:03d}"
        stem = f"{SOURCE}__{page_id}"
        truth_text, fn_count = extract_page_text(pg_text, start_prov, end_prov)
        truth_path = pages_dir / f"{stem}.txt"
        truth_path.write_text(truth_text, encoding="utf-8")

        img_path = render_page(pdf_path, pdf_page, pages_dir / stem, dpi=dpi)
        width, height = png_dimensions(img_path)
        img_sha = sha256_file(img_path)
        truth_sha = sha256_file(truth_path)
        truth_lines = len([ln for ln in truth_text.splitlines() if ln.strip()])
        ia_leaf = f"https://archive.org/details/gombozhbeslitt00hearuoft/page/n{pdf_page - 1}/mode/1up"

        records.append(
            {
                "collection": COLLECTION,
                "contamination": CONTAMINATION,
                "convention": CONVENTION,
                "edition_url": EDITION_URL,
                "era": "1885",
                "footnote_count": fn_count,
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image_sha256": img_sha,
                "image_url": ia_leaf,
                "item_url": ia_leaf,
                "kind": "19th-century printed multilingual Creole proverb dictionary (Martinique, Trinidad, Hayti, French Guiana, Louisiana, Mauritius)",
                "language": "French-lexifier Creole (Martinican / Trinidadian / Haitian / French Guianese / Louisiana / Mauritian) / French / English",
                "licence": LICENCE,
                "licence_permits_images": True,
                "page_id": page_id,
                "printed_page": printed_page,
                "proverb_range": f"{start_prov}-{end_prov - 1}",
                "publish_image": False,
                "reference_url": PG_URL,
                "script": "Latn",
                "source": SOURCE,
                "source_page": pdf_page,
                "source_pdf_sha256": pdf_sha,
                "source_text_sha256": pg_sha,
                "stratum": STRATUM,
                "truth_chars": len(truth_text),
                "truth_lines": truth_lines,
                "truth_sha256": truth_sha,
                "width": width,
            }
        )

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
        "total_footnotes": sum(r["footnote_count"] for r in records),
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest_local": draw_digest,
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
