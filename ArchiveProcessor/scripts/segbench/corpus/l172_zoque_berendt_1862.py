#!/usr/bin/env python3
"""Stage L172: Vocabulario de la lengua zoque de Tapijulapa (Berendt, 1862).

Source:
  Karl Hermann Berendt (C. Hermann Berendt, 1817–1878), *Vocabulario de la lengua
  zoque de Tapijulapa* (San Juan Bautista [Villahermosa, Tabasco], 1862;
  Wikidata Q124829439). Public-domain manuscript scan held by the University of
  Pennsylvania Library (Brinton collection, Call no. Br 498.35 ZB 457) via Wikimedia
  Commons: `File:Vocabulario de la lengua zoque de Tapijulapa.pdf`.

Language:
  Tapijulapa Zoque (Mixe-Zoquean; grouped under Tabasco Zoque ISO 639-3 `zoq` /
  Northeast Chiapas Zoque dialect cluster, Tacotalpa, Tabasco, Mexico), with
  Spanish glosses. Preserves Berendt's phonetic notation: superscript reduced
  vowels (`ᵘ`, `ᵒ`, `ⁱ`, `ᵃ`, `ᵉ`), dot-below nasal `ṇ`, esh `ʃ`, breves
  (`ĕ`, `ŭ`, `ŏ`, `ă`), diaeresis-j `j̈`, and macron-acute `ṓ`.

Truth:
  Spanish Wikisource ProofreadPage (`Página:Vocabulario de la lengua zoque de Tapijulapa.pdf/<N>`),
  all 11 selected pages at quality 4 (Validado / double-reviewed), zero footnotes,
  zero `errata`/`sic`/`ilegible` templates.

Selection (11 clean handwritten pages; excludes p. 1 title page with library
perforation/ex-libris stamps and p. 2 blank q=0 leaf):
  PDF pp. 3–13 (p. 3–4 Advertencia orthography notes; pp. 5–11 bilingual vocabulary;
  pp. 12–13 Numerales).

Mechanical transforms:
  - Strip `<noinclude>` pagequality/header/footer chrome and `{{nopt}}`/`{{npt}}`/`{{np}}`
    table wrappers, `{{bloque centro/c}}`, `{{bloque centro/f}}`, and `{{línea|...}}`.
  - Unwrap formatting templates (`{{c|...}}`, `{{grande|...}}`, `{{xx-grande|...}}`,
    `{{may|...}}`).
  - Strip wiki italic/bold quotes (`'''`, `''`) and HTML tags.
  - On vocabulary/numeral table pages (pp. 5–13), emit one line per row
    (`<spanish> <zoque>`), joining table cells with a single space.
  - NFC-normalize.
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

STRATUM = "L172"
SOURCE = "es-wikisource-zoque-berendt-1862"
COMMONS_FILE = "File:Vocabulario de la lengua zoque de Tapijulapa.pdf"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:Vocabulario_de_la_lengua_zoque_de_Tapijulapa.pdf"
WIKISOURCE_PREFIX = "Página:Vocabulario de la lengua zoque de Tapijulapa.pdf/"
WIKISOURCE_INDEX = "https://es.wikisource.org/wiki/Índice:Vocabulario_de_la_lengua_zoque_de_Tapijulapa.pdf"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

# (pdf_page, printed_or_label_page)
# Excludes p. 1 (title page with library stamps/perforation) and p. 2 (blank q=0 leaf).
PAGES = [
    (3, 3),
    (4, 4),
    (5, 5),
    (6, 6),
    (7, 7),
    (8, 8),
    (9, 9),
    (10, 10),
    (11, 11),
    (12, 12),
    (13, 13),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _clean_text(s: str) -> str:
    # Unwrap simple single-argument formatting templates (repeat for nested wrappers)
    for _ in range(3):
        s = re.sub(
            r"\{\{\s*(?:c|grande|x-grande|xx-grande|xxx-grande|xxxx-grande|may)\|([^|{}]*)(?:\|[^{}]*)?\}\}",
            r"\1",
            s,
        )
    s = re.sub(r"\{\{\s*línea\|[^{}]*\}\}", "", s)
    s = re.sub(r"\{\{\s*bloque centro/[cf]\s*\}\}", "", s)
    s = re.sub(r"'{2,3}", "", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return " ".join(s.split())


def parse_wikisource_page(raw: str) -> tuple[str, int]:
    m_q = re.search(r'<pagequality\s+level="(\d)"', raw)
    quality = int(m_q.group(1)) if m_q else 0

    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    body = re.sub(r"\{\{\s*(?:nopt|npt|np)\s*\}\}", "", body)
    body = re.sub(r"\{\{\s*bloque centro/[cf]\s*\}\}", "", body)
    body = re.sub(r"\{\{\s*línea\|[^{}]*\}\}", "", body)

    out_lines: list[str] = []
    if "{|" in body or "|-" in body or "||" in body:
        parts = body.split("{|", 1)
        if len(parts) == 2:
            pre, tbl = parts
            for ln in pre.splitlines():
                c = _clean_text(ln)
                if c:
                    out_lines.append(c)
            tbl = tbl.replace("|}", "")
        else:
            tbl = body.replace("|}", "")
        for row in re.split(r"(?m)^\s*\|-\s*$", tbl):
            rs = row.strip()
            if not rs:
                continue
            if rs.startswith("|"):
                rs = rs[1:]
            cells = [_clean_text(p) for p in rs.split("||")]
            cells = [c for c in cells if c]
            if cells:
                out_lines.append(" ".join(cells))
    else:
        for ln in body.splitlines():
            c = _clean_text(ln)
            if c:
                out_lines.append(c)

    final_text = unicodedata.normalize("NFC", "\n".join(out_lines)).strip()
    return final_text, quality


def fetch_assets(cache_dir: pathlib.Path) -> tuple[pathlib.Path, dict[int, dict[str, Any]]]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = cache_dir / "raw" / "zoque_tapijulapa_1862.pdf"
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if not pdf_path.exists():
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
        cached_png = cache_dir / "pages" / f"p-{pdf_page:02d}.png"
        if cached_png.exists() and not png_path.exists():
            png_path.write_bytes(cached_png.read_bytes())
        w, h = render_pdf_page(pdf_path, pdf_page, png_path)
        img_sha = sha256_file(png_path)

        m = meta[pdf_page]
        text, quality = parse_wikisource_page(m["raw"])
        assert quality in (3, 4), f"p.{pdf_page} quality={quality}"
        assert len(text) >= 200, f"p.{pdf_page} text too short: {len(text)}"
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache-dir",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/zoque-berendt-1862"),
    )
    ap.add_argument(
        "--stage-dir",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/zoque-berendt-1862/stage"),
    )
    args = ap.parse_args()
    stage(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
