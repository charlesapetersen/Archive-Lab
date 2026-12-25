#!/usr/bin/env python3
"""Stage L173: Vocabulario breve en lengua Allentiac (Valdivia, Lima, 1607).

Source:
  Luis de Valdivia, S.J. (1561–1642), *Vocabulario breve en lengua Allentiac,
  de los vocablos mas comunes y necessarios para cathequizar y confessar en
  esta lengua*, printed in Lima by Francisco del Canto, 1607 (appendix to
  *Doctrina christiana y cathecismo en la lengua allentiac*, Internet Archive
  `doctrinachristia00vald`, Wikimedia Commons
  `File:Doctrina christiana y cathecismo en la lengua allentiac (IA doctrinachristia00vald).pdf`).

Language:
  Allentiac (Huarpean family; extinct indigenous language of Cuyo — San Juan /
  Mendoza, Argentina; Glottolog `alle1238`, no ISO 639-3 code assigned), with
  early-modern Spanish headwords. Preserves Valdivia's 1607 orthography
  including `ǵ` (U+01F5, palatal/velar nasal marker), `ù`, `ú`, `ñ`, and `ç`.

Truth:
  Spanish Wikisource ProofreadPage (`Página:Doctrina christiana y cathecismo en
  la lengua allentiac (IA doctrinachristia00vald).pdf/<N>`), all 13 selected
  pages at quality 3 (`Proofread`), zero footnotes, zero `{{ilegible}}`
  templates, zero Cyrillic homoglyphs.

Selection (13 clean two-column printed vocabulary pages; excludes p. 77 title
page with Jesuit emblem, p. 78 Spanish decree, p. 89 Cyrillic homoglyph,
p. 92 `{{ilegible}}`, pp. 93–94 Cyrillic homoglyphs):
  PDF pp. 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 90, 91, 95.

Mechanical transforms:
  - Strip `<noinclude>...</noinclude>`, `<includeonly>...</includeonly>` tags,
    `{{div col}}` / `{{div col end}}` column wrappers.
  - Unwrap `{{c|...}}`, `{{gota|...}}` formatting templates.
  - Expand `{{calderón}}` → `¶` and inline editorial abbreviation templates
    `{{de}}`, `{{en}}`, `{{an}}`, `{{om}}`, `{{on}}` to their bare letters.
  - Convert MediaWiki definition-list syntax `;Headword.: Gloss` to plain text
    `Headword. Gloss` and `|` separator to `l.` (matching printed Latin *vel*
    abbreviation) where bare `|` separates variants? No — keep `|` only? Better:
    convert `;headword.: gloss` → `headword. gloss` and leave `|` as `l.` only
    NO, preserve Wikisource's `|` character literally so we perform zero
    unnecessary lexical edits — just strip the leading `;` and `:` delimiter.
  - NFC-normalize and assert no leftover `{{`, `}}`, `<`, `>`, or Cyrillic chars.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import struct
import subprocess
import unicodedata
import urllib.parse
import urllib.request
from typing import Any

STRATUM = "L173"
SOURCE = "es-wikisource-allentiac-valdivia-1607"
COMMONS_FILE = "File:Doctrina christiana y cathecismo en la lengua allentiac (IA doctrinachristia00vald).pdf"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:Doctrina_christiana_y_cathecismo_en_la_lengua_allentiac_(IA_doctrinachristia00vald).pdf"
WIKISOURCE_PREFIX = "Página:Doctrina christiana y cathecismo en la lengua allentiac (IA doctrinachristia00vald).pdf/"
WIKISOURCE_INDEX = "https://es.wikisource.org/wiki/Índice:Doctrina_christiana_y_cathecismo_en_la_lengua_allentiac_(IA_doctrinachristia00vald).pdf"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

# 13 clean secular dictionary pages (all quality 3, zero illegible/Cyrillic).
# Excluded: p. 77 (title w/ emblem), p. 78 (Spanish decree), p. 89 (Cyrillic
# homoglyphs Х/а/р), p. 92 ({{ilegible}}), p. 93 (Cyrillic х/а/р), p. 94
# (Cyrillic Х/е/г/а).
PAGES = [
    (79, 79),
    (80, 80),
    (81, 81),
    (82, 82),
    (83, 83),
    (84, 84),
    (85, 85),
    (86, 86),
    (87, 87),
    (88, 88),
    (90, 90),
    (91, 91),
    (95, 95),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _clean_line(s: str) -> str:
    # Unwrap simple formatting templates
    for _ in range(3):
        s = re.sub(
            r"\{\{\s*(?:c|gota|grande|x-grande|xx-grande|may|título)\|([^|{}]*)(?:\|[^{}]*)?\}\}",
            r"\1",
            s,
        )
    s = re.sub(r"\{\{\s*calderón\s*\}\}", "¶", s, flags=re.I)
    s = re.sub(r"\{\{\s*(de|en|an|om|on|que|er|ar|or|es|in|un|um|im)\s*\}\}", r"\1", s)
    s = re.sub(r"\{\{\s*div col(?:\s+end)?\s*\}\}", "", s, flags=re.I)
    s = re.sub(r"'{2,3}", "", s)
    s = re.sub(r"<[^>]+>", " ", s)
    # Strip MediaWiki definition-list syntax: `;Headword.: Gloss` -> `Headword. Gloss`
    s = s.strip()
    if s.startswith(";"):
        s = s[1:].lstrip()
        s = re.sub(r":\s*", " ", s, count=1)
    return " ".join(s.split())


def parse_wikisource_page(raw: str) -> tuple[str, int]:
    m_q = re.search(r'<pagequality\s+level="(\d)"', raw)
    quality = int(m_q.group(1)) if m_q else 0

    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    body = re.sub(r"</?includeonly>", "", body)
    body = re.sub(r"\{\{\s*div col(?:\s+end)?\s*\}\}", "", body, flags=re.I)

    out_lines: list[str] = []
    for ln in body.splitlines():
        c = _clean_line(ln)
        if c:
            out_lines.append(c)

    final_text = unicodedata.normalize("NFC", "\n".join(out_lines)).strip()
    return final_text, quality


def fetch_assets(cache_dir: pathlib.Path) -> tuple[pathlib.Path, dict[int, dict[str, Any]]]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = cache_dir / "raw" / "doctrinachristia00vald.pdf"
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if not pdf_path.exists():
        # Reuse already-inspected download if present
        inspected = pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/allentiac-inspect/doctrinachristia00vald.pdf")
        if inspected.exists():
            pdf_path.write_bytes(inspected.read_bytes())
        else:
            params = {
                "action": "query",
                "titles": COMMONS_FILE,
                "prop": "imageinfo",
                "iiprop": "url|size",
                "format": "json",
            }
            req = urllib.request.Request(
                "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params),
                headers={"User-Agent": USER_AGENT},
            )
            data = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
            url = next(iter(data["query"]["pages"].values()))["imageinfo"][0]["url"]
            req_dl = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req_dl, timeout=180) as resp, open(pdf_path, "wb") as f:
                for chunk in iter(lambda: resp.read(1 << 20), b""):
                    f.write(chunk)

    wt_dir = cache_dir / "wikitext"
    wt_dir.mkdir(exist_ok=True)
    missing = [
        pg for pg, _ in PAGES
        if not (wt_dir / f"p{pg}.wiki").exists() or not (wt_dir / f"p{pg}.meta.json").exists()
    ]
    if missing:
        titles = "|".join(f"{WIKISOURCE_PREFIX}{pg}" for pg in missing)
        params = {
            "action": "query",
            "prop": "revisions",
            "rvprop": "content|ids|user|timestamp",
            "rvslots": "main",
            "titles": titles,
            "format": "json",
        }
        req = urllib.request.Request(
            "https://es.wikisource.org/w/api.php?" + urllib.parse.urlencode(params),
            headers={"User-Agent": USER_AGENT},
        )
        qdata = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())["query"]["pages"]
        for pinfo in qdata.values():
            pg = int(pinfo["title"].rsplit("/", 1)[1])
            rev = pinfo["revisions"][0]
            (wt_dir / f"p{pg}.wiki").write_text(rev["slots"]["main"]["*"], encoding="utf-8")
            (wt_dir / f"p{pg}.meta.json").write_text(
                json.dumps(
                    {
                        "page": pg,
                        "revid": rev["revid"],
                        "user": rev["user"],
                        "timestamp": rev["timestamp"],
                        "title": pinfo["title"],
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

    meta: dict[int, dict[str, Any]] = {}
    for pg, _ in PAGES:
        meta[pg] = json.loads((wt_dir / f"p{pg}.meta.json").read_text(encoding="utf-8"))
        meta[pg]["raw"] = (wt_dir / f"p{pg}.wiki").read_text(encoding="utf-8")
    return pdf_path, meta


def render_pdf_page(pdf_path: pathlib.Path, page: int, out_png: pathlib.Path) -> tuple[int, int]:
    if not out_png.exists() or out_png.stat().st_size < 10_000:
        prefix = out_png.with_suffix("")
        subprocess.run(
            ["pdftoppm", "-png", "-r", "200", "-f", str(page), "-l", str(page), "-singlefile", str(pdf_path), str(prefix)],
            check=True,
        )
    with open(out_png, "rb") as f:
        header = f.read(24)
    return struct.unpack(">II", header[16:24])


def stage(cache_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    pdf_path, meta = fetch_assets(cache_dir)
    pdf_sha = sha256_file(pdf_path)

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pairs_path = stage_dir / "source-pairs.jsonl"

    records: list[dict[str, Any]] = []
    for pdf_page, printed_page in PAGES:
        page_id = f"p{pdf_page:03d}"
        stem = f"{SOURCE}__{page_id}"
        png_path = pages_dir / f"{stem}.png"
        w, h = render_pdf_page(pdf_path, pdf_page, png_path)
        img_sha = sha256_file(png_path)

        m = meta[pdf_page]
        text, quality = parse_wikisource_page(m["raw"])
        assert quality in (3, 4), f"p.{pdf_page} quality={quality}"
        assert len(text) >= 400, f"p.{pdf_page} text too short: {len(text)}"
        assert "{{" not in text and "}}" not in text, f"p.{pdf_page} leftover template braces in text"
        assert "<" not in text and ">" not in text, f"p.{pdf_page} leftover angle brackets in text"
        for ch in text:
            if ord(ch) > 127:
                name = unicodedata.name(ch, "")
                assert "CYRILLIC" not in name and "GREEK" not in name, f"p.{pdf_page} non-Latin homoglyph {ch!r} ({name})"

        text_sha = sha256_bytes((text + "\n").encode("utf-8"))
        (pages_dir / f"{stem}.txt").write_text(text + "\n", encoding="utf-8")

        records.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": pdf_page,
                "printed_page": printed_page,
                "width": w,
                "height": h,
                "image_sha256": img_sha,
                "text": text,
                "truth_sha256": text_sha,
                "truth_chars": len(text),
                "truth_lines": len(text.splitlines()),
                "source_pdf_sha256": pdf_sha,
                "reference_url": f"https://es.wikisource.org/wiki/Special:PermanentLink/{m['revid']}",
                "item_url": f"{COMMONS_URL}?page={pdf_page}",
                "wikisource_quality": quality,
                "wikisource_revid": m["revid"],
            }
        )

    with open(pairs_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Staged {len(records)} pages -> {pairs_path}")
    print(f"Source PDF SHA-256: {pdf_sha}")
    print(f"Total chars: {sum(r['truth_chars'] for r in records)}")
    print(f"Total lines: {sum(r['truth_lines'] for r in records)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache-dir",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/allentiac-valdivia-1607"),
    )
    ap.add_argument(
        "--stage-dir",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/allentiac-valdivia-1607/stage"),
    )
    args = ap.parse_args()
    stage(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
