#!/usr/bin/env python3
"""Stage N404: 20c Latin American printed books (Spanish, 1922, 12 pages).

Closes Tier 1.a Spanish slot ``es-type-20c-book-periodical`` (20c Spanish &
Latin American printed books and literary/political periodicals, 1910-1975)
with 12 double-human-proofread (``es.wikisource.org`` ProofreadPage quality 4,
``Validado``) pages drawn evenly from two distinct unwatermarked HathiTrust
1922 first-edition books (6 prose + 6 poetry/prose):

- 6 pages from Segundo Huarpe (pseud. Narciso S. Mallea), *Cuentos cortos*
  (Buenos Aires: Sucesión de Augusto Galli, 1922; HathiTrust
  ``inu.39000002606965``, Public Domain, Wikimedia Commons PDF, rendered at
  300 DPI via ``pdftoppm``): pp. 15, 28, 40, 52, 66, 74.
- 6 pages from Gabriela Mistral, *Desolación* (New York: Instituto de las
  España en los Estados Unidos, 1922; HathiTrust ``uc1.$b761380``, Public
  Domain, Wikimedia Commons DjVu, rendered via ``ddjvu``): pp. 28, 60, 160,
  195, 200, 220 (3 poetry + 3 prose).

GT policy (Tier 2 reference, external-human-unreviewed):
- Body text only (strips ``<noinclude>...</noinclude>`` running headers and
  page numbers, consistent across all 12 pages).
- Preserves original 1922 Spanish orthography, punctuation, and accents
  verbatim (NFC-normalized).
- Deterministically unwraps Wikisource layout templates (``{{c}}``, ``{{d}}``,
  ``{{t3}}``, ``{{sc}}``, ``{{poema}}``) and small-caps ``{{versalita|...}}``
  (uppercased to match printed small-caps); drops spacing markers
  (``{{altura}}``, ``{{bloque centro/c}}``, ``{{np}}``), italic markers
  (``''...''``), leading verse colons (``:``), and Wikisource ``<>`` markers.
- Source pages are double-human-proofread (``quality=4``, ``Validado``) on
  ``es.wikisource.org``.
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

STRATUM = "N404"
SOURCE = "es-1922-latin-american-books-wikisource"
DEFAULT_BOOKS_DIR = pathlib.Path.home() / "Library" / "Caches" / "ArchiveSuiteRehearsal" / "w52-acq5-es-20c" / "books"
DEFAULT_RAW_JSON = pathlib.Path.home() / "Library" / "Caches" / "ArchiveSuiteRehearsal" / "w52-acq5-es-20c" / "wikisource_raw.json"

HUARPE_PDF = "Cuentos_cortos_por_Segundo_Huarpe__1922_.pdf"
DESOL_DJVU = "Desolaci_n__colecci_n_de_Mistral__1922_.djvu"

HUARPE_FILE_TITLE = "Cuentos cortos por Segundo Huarpe (1922).pdf"
DESOL_FILE_TITLE = "Desolación (colección de Mistral, 1922).djvu"

PAGES: list[dict] = [
    *[
        {
            "book": "huarpe",
            "file_title": HUARPE_FILE_TITLE,
            "local_file": HUARPE_PDF,
            "pdf_page": n,
            "kind": f"20c Latin American printed book prose — Segundo Huarpe, Cuentos cortos (1922), PDF p.{n}",
            "source_work": "Segundo Huarpe (Narciso S. Mallea), Cuentos cortos (Buenos Aires: Sucesión de Augusto Galli, 1922)",
            "publication_country": "Argentina",
            "edition_url": "https://commons.wikimedia.org/wiki/File:Cuentos_cortos_por_Segundo_Huarpe_(1922).pdf",
            "image_url": "https://upload.wikimedia.org/wikipedia/commons/3/31/Cuentos_cortos_por_Segundo_Huarpe_%281922%29.pdf",
            "reference_url": f"https://es.wikisource.org/wiki/P%C3%A1gina:Cuentos_cortos_por_Segundo_Huarpe_(1922).pdf/{n}",
            "collection": "Spanish Wikisource (Validado, quality=4) + HathiTrust inu.39000002606965 via Wikimedia Commons (Public Domain, unwatermarked).",
            "licence": "Public Domain (1922 print, HathiTrust inu.39000002606965 / Wikimedia Commons); Wikisource proofread text CC-BY-SA-4.0 / PD.",
        }
        for n in (15, 28, 40, 52, 66, 74)
    ],
    *[
        {
            "book": "desolacion",
            "file_title": DESOL_FILE_TITLE,
            "local_file": DESOL_DJVU,
            "pdf_page": n,
            "kind": f"20c Latin American printed book {'poetry' if n in (28, 60, 160) else 'prose'} — Gabriela Mistral, Desolación (1922), DjVu p.{n}",
            "source_work": "Gabriela Mistral, Desolación (New York: Instituto de las Españas en los Estados Unidos, 1922)",
            "publication_country": "United States (Chilean author)",
            "edition_url": "https://commons.wikimedia.org/wiki/File:Desolaci%C3%B3n_(colecci%C3%B3n_de_Mistral,_1922).djvu",
            "image_url": "https://upload.wikimedia.org/wikipedia/commons/3/39/Desolaci%C3%B3n_%28colecci%C3%B3n_de_Mistral%2C_1922%29.djvu",
            "reference_url": f"https://es.wikisource.org/wiki/P%C3%A1gina:Desolaci%C3%B3n_(colecci%C3%B3n_de_Mistral,_1922).djvu/{n}",
            "collection": "Spanish Wikisource (Validado, quality=4) + HathiTrust uc1.$b761380 via Wikimedia Commons (Public Domain, unwatermarked).",
            "licence": "Public Domain (1922 print, HathiTrust uc1.$b761380 / Wikimedia Commons); Wikisource proofread text CC-BY-SA-4.0 / PD.",
        }
        for n in (28, 60, 160, 195, 200, 220)
    ],
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _unwrap_templates(text: str) -> str:
    """Iteratively unwrap innermost Wikisource {{...}} templates."""
    pattern = re.compile(r"\{\{([^{}]*)\}\}")
    for _ in range(12):
        def repl(m: re.Match[str]) -> str:
            inner = m.group(1)
            parts = inner.split("|")
            name = parts[0].strip().lower()
            args = parts[1:]
            if name in ("altura", "bloque centro/c", "np", "cp", "pie"):
                return ""
            if name in ("c", "d", "t3", "sc"):
                return args[0] if args else ""
            if name == "versalita":
                return args[0].upper() if args else ""
            if name == "poema":
                # Drop named parameters like comienzo=estrofa, fin=estrofa
                body_parts = [a for a in args if not re.match(r"^[a-zA-Z_]+=", a.strip())]
                return "|".join(body_parts)
            raise ValueError(f"Unhandled Wikisource template: {{{{{inner[:60]}}}}}")

        new_text, count = pattern.subn(repl, text)
        text = new_text
        if count == 0:
            break
    if "{{" in text or "}}" in text:
        raise ValueError(f"Unresolved template braces remaining in text: {text[:120]!r}")
    return text


def clean_wikisource(raw: str) -> str:
    # Strip <noinclude>...</noinclude> running headers/footers/pagequality tags.
    s = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    if "<" in s.replace("<>", "") or ">" in s.replace("<>", ""):
        leftover = re.findall(r"<[^>]+>", s)
        if leftover:
            raise ValueError(f"Unexpected HTML/XML tags in body: {leftover}")
    s = s.replace("<>", "")
    s = _unwrap_templates(s)
    # Strip MediaWiki italic markup ''...''
    s = s.replace("''", "")
    lines = []
    for line in s.splitlines():
        # Strip leading ':' indentation used inside {{poema|...}}
        line = re.sub(r"^:+", "", line)
        line = re.sub(r"[ \t]+$", "", line)
        line = line.strip() if line.strip() == "" else line.rstrip()
        lines.append(line)
    out = "\n".join(lines)
    # Collapse 3+ newlines to a single blank line
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    return unicodedata.normalize("NFC", out)


def render_page(spec: dict, books_dir: pathlib.Path, out_png: pathlib.Path) -> None:
    src = books_dir / spec["local_file"]
    if not src.exists():
        raise FileNotFoundError(f"Missing source book: {src}")
    n = spec["pdf_page"]
    tmp_prefix = out_png.with_suffix("")
    if spec["book"] == "huarpe":
        subprocess.run(
            ["pdftoppm", "-png", "-r", "300", "-f", str(n), "-l", str(n), "-singlefile", str(src), str(tmp_prefix)],
            check=True,
        )
    else:
        tmp_tif = out_png.with_suffix(".tif")
        subprocess.run(["ddjvu", "-format=tiff", f"-page={n}", str(src), str(tmp_tif)], check=True)
        with Image.open(tmp_tif) as im:
            im.convert("RGB").save(out_png, format="PNG")
        tmp_tif.unlink()


def stage(books_dir: pathlib.Path, raw_json: pathlib.Path, out_dir: pathlib.Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pairs_path = out_dir / "source-pairs.jsonl"
    raw_map = json.loads(raw_json.read_text(encoding="utf-8"))
    script_sha = sha256_file(pathlib.Path(__file__))

    total_lines = 0
    total_chars = 0
    pairs: list[dict] = []

    for idx, spec in enumerate(PAGES, start=1):
        key = f"Página:{spec['file_title']}/{spec['pdf_page']}"
        rec = raw_map[key]
        if rec["quality"] != 4:
            raise ValueError(f"{key}: expected quality=4 (Validado), got {rec['quality']}")

        text = clean_wikisource(rec["wikitext"])
        gt_text = text + "\n"

        page_id = f"{STRATUM}-{idx:02d}"
        img_name = f"{SOURCE}__{page_id}.png"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_dst = pages_dir / img_name
        txt_dst = pages_dir / txt_name

        render_page(spec, books_dir, img_dst)
        txt_dst.write_text(gt_text, encoding="utf-8")

        with Image.open(img_dst) as im:
            w, h = im.size

        img_sha = sha256_file(img_dst)
        txt_sha = sha256_file(txt_dst)
        n_lines = len([ln for ln in text.splitlines() if ln.strip()])
        total_lines += n_lines
        total_chars += len(gt_text)

        pairs.append({
            "collection": spec["collection"],
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit "
                "(metadata, passage, exact image SHA-256, held-out perceptual)."
            ),
            "convention": (
                "Body text only from es.wikisource.org ProofreadPage quality=4 (Validado); "
                "excludes <noinclude> running headers and page numbers. Preserves original 1922 "
                "Spanish orthography, punctuation, and accents verbatim (NFC-normalized). "
                "Deterministically unwraps layout templates ({{c}}, {{d}}, {{t3}}, {{sc}}, {{poema}}) "
                "and uppercases printed small-caps ({{versalita}})."
            ),
            "doc_type": "print",
            "document_date": "1922",
            "edition_url": spec["edition_url"],
            "era": "20c Latin American printed books (1922; Buenos Aires & New York)",
            "extraction_script_sha256": script_sha,
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image": f"pages/{img_name}",
            "image_sha256": img_sha,
            "image_url": spec["image_url"],
            "item_url": spec["edition_url"],
            "kind": spec["kind"],
            "language": "Spanish",
            "licence": spec["licence"],
            "licence_permits_images": True,
            "page_id": page_id,
            "publication_country": spec["publication_country"],
            "publish_image": False,
            "reference_url": spec["reference_url"],
            "script": "Latn",
            "source": SOURCE,
            "source_filename": img_name,
            "source_page": f"{spec['file_title']} p.{spec['pdf_page']} (revid {rec['revid']}, {rec['timestamp']}, user={rec['user']})",
            "source_work": spec["source_work"],
            "stratum": STRATUM,
            "truth": f"pages/{txt_name}",
            "truth_chars": len(gt_text),
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "width": w,
            "wikisource_pageid": rec["pageid"],
            "wikisource_quality": rec["quality"],
            "wikisource_revid": rec["revid"],
            "wikisource_timestamp": rec["timestamp"],
        })
        print(f"  {page_id} {spec['book']:10s} p.{spec['pdf_page']:3d} {w}x{h} lines={n_lines:2d} chars={len(gt_text):4d}")

    with pairs_path.open("w", encoding="utf-8") as f:
        for row in pairs:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Staged {len(pairs)} pages to {out_dir} (lines={total_lines}, chars={total_chars})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--books-dir", type=pathlib.Path, default=DEFAULT_BOOKS_DIR)
    ap.add_argument("--raw-json", type=pathlib.Path, default=DEFAULT_RAW_JSON)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    args = ap.parse_args()
    stage(args.books_dir, args.raw_json, args.out)


if __name__ == "__main__":
    main()
