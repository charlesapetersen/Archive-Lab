#!/usr/bin/env python3
"""Stage L168: Vocabularios y nuevos materiales ... Licán-Antai (1907) — Kunza / Atacameño.

Source:
  Rodolfo R. Schuller, *Biblioteca de Lingüística Americana, Tomo II: Vocabularios
  y nuevos materiales para el estudio de la lengua de los indios Licán-Antai
  (Atacameños)—Calchaquí* (Santiago de Chile: F. Becerra M., Imprenta Cervantes,
  1907; verified via Wikidata Q130388614). Public-domain scan from Memoria Chilena
  (9883) / Internet Archive (`mc0038215`) via Wikimedia Commons:
  `File:Vocabularios y nuevos materiales para el estudio de la lengua de los indios Licán-Antai.djvu`.

Language:
  Kunza / Likan-Antai (Atacameño, ISO 639-3 `kuz`), extinct South American language
  isolate of the Atacama region (northern Chile / NW Argentina / SW Bolivia), with
  Spanish glosses. Preserves ejective apostrophe notation (`k'`, `ch'`, `p'`, `t'`, `h'`).

Truth:
  Spanish Wikisource ProofreadPage (`Página:Vocabularios y nuevos materiales .../<N>`),
  all 15 selected pages at quality 3 (Proofread), zero footnotes, zero `errata`/`sic`/
  `ilegible` templates.

Selection (15 clean glossary pages from section II, *El Glosario de la lengua atacameña*, 1896):
  DjVu pp. 25, 26, 28, 29, 30, 31, 32, 33, 35, 38, 39, 40, 41, 42, 43
  (printed pp. 27, 28, 30, 31, 32, 33, 34, 35, 37, 40, 41, 42, 43, 44, 45; constant offset +2).

Mechanical transforms:
  - Strip `<noinclude>` pagequality/header/footer chrome and `{{npt}}`/`{{np}}` table wrappers.
  - One line per vocabulary row (`<spanish> <kunza>`), joining table cells with a single space;
    unwrap section headings (`{{c|...}}`); expand `{{ditto|...}}` to `»` (or printed text);
    strip `rowspan=2|{{llave|...}}` / `colspan=2|` layout attributes; strip wiki italic/bold quotes;
    NFC-normalize.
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

from PIL import Image

STRATUM = "L168"
SOURCE = "es-wikisource-kunza-schuller-1907"
COMMONS_FILE = "File:Vocabularios y nuevos materiales para el estudio de la lengua de los indios Licán-Antai.djvu"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:Vocabularios_y_nuevos_materiales_para_el_estudio_de_la_lengua_de_los_indios_Lic%C3%A1n-Antai.djvu"
WIKISOURCE_PREFIX = "Página:Vocabularios y nuevos materiales para el estudio de la lengua de los indios Licán-Antai.djvu/"
WIKISOURCE_INDEX = "https://es.wikisource.org/wiki/Índice:Vocabularios_y_nuevos_materiales_para_el_estudio_de_la_lengua_de_los_indios_Licán-Antai.djvu"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

# (djvu_page, printed_page)
PAGES = [
    (25, 27),
    (26, 28),
    (28, 30),
    (29, 31),
    (30, 32),
    (31, 33),
    (32, 34),
    (33, 35),
    (35, 37),
    (38, 40),
    (39, 41),
    (40, 42),
    (41, 43),
    (42, 44),
    (43, 45),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _clean_cell(cell: str) -> str:
    # Remove table layout directives (rowspan=N| / colspan=N|) and brace template {{llave|...}}
    cell = re.sub(r"\b(?:rowspan|colspan)\s*=\s*\d+\s*\|", "", cell)
    cell = re.sub(r"\{\{\s*llave(?:\|[^{}]*)?\}\}", "", cell)
    # {{ditto|...}} -> printed ditto mark »
    cell = re.sub(r"\{\{\s*ditto(?:\|[^{}]*)?\}\}", "»", cell)
    # {{c|TEXT|optional params}} -> TEXT
    cell = re.sub(r"\{\{\s*c\|([^|{}]*)(?:\|[^{}]*)?\}\}", r"\1", cell)
    # Remove wiki italics / bold quotes
    cell = re.sub(r"'{2,3}", "", cell)
    # Remove any HTML tags (e.g. <br>)
    cell = re.sub(r"<[^>]+>", " ", cell)
    return " ".join(cell.split())


def parse_wikisource_table(raw: str) -> tuple[str, int]:
    m_q = re.search(r'<pagequality\s+level="(\d)"', raw)
    quality = int(m_q.group(1)) if m_q else 0

    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    body = re.sub(r"\{\{\s*(?:npt|np)\s*\}\}", "", body)
    body = body.replace("{|", "").replace("|}", "")

    out_lines: list[str] = []
    # Split table into rows on |-
    rows = re.split(r"(?m)^\s*\|-\s*$", body)
    for row in rows:
        row_s = row.strip()
        if not row_s:
            continue
        # Strip leading pipe
        if row_s.startswith("|"):
            row_s = row_s[1:]
        # Split on || into cells
        parts = row_s.split("||")
        cleaned_cells = [_clean_cell(p) for p in parts]
        cleaned_cells = [c for c in cleaned_cells if c]
        if cleaned_cells:
            out_lines.append(" ".join(cleaned_cells))

    final_text = unicodedata.normalize("NFC", "\n".join(out_lines)).strip()
    return final_text, quality


def fetch_assets(cache_dir: pathlib.Path) -> tuple[pathlib.Path, dict[int, dict[str, Any]]]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    djvu_path = cache_dir / "lican_antai.djvu"
    if not djvu_path.exists():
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
        with urllib.request.urlopen(req_dl, timeout=180) as resp, open(djvu_path, "wb") as f:
            for chunk in iter(lambda: resp.read(1 << 20), b""):
                f.write(chunk)

    wt_dir = cache_dir / "wikitext"
    wt_dir.mkdir(exist_ok=True)
    missing = [pg for pg, _ in PAGES if not (wt_dir / f"p{pg}.wiki").exists() or not (wt_dir / f"p{pg}.meta.json").exists()]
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
    return djvu_path, meta


def render_djvu_page(djvu_path: pathlib.Path, page: int, out_png: pathlib.Path) -> tuple[int, int]:
    if not out_png.exists() or out_png.stat().st_size < 10_000:
        tif = out_png.with_suffix(".tif")
        subprocess.run(["ddjvu", "-format=tiff", f"-page={page}", str(djvu_path), str(tif)], check=True)
        with Image.open(tif) as im:
            im.save(out_png, "PNG")
        tif.unlink()
    with open(out_png, "rb") as f:
        header = f.read(24)
    return struct.unpack(">II", header[16:24])


def stage(cache_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    djvu_path, meta = fetch_assets(cache_dir)
    djvu_sha = sha256_file(djvu_path)

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pairs_path = stage_dir / "source-pairs.jsonl"

    records: list[dict[str, Any]] = []
    for djvu_page, printed_page in PAGES:
        page_id = f"p{djvu_page:03d}"
        stem = f"{SOURCE}__{page_id}"
        png_path = pages_dir / f"{stem}.png"
        # Reuse pre-rendered PNG in cache/pages if present
        cached_png = cache_dir / "pages" / f"p{djvu_page}.png"
        if cached_png.exists() and not png_path.exists():
            png_path.write_bytes(cached_png.read_bytes())
        w, h = render_djvu_page(djvu_path, djvu_page, png_path)
        img_sha = sha256_file(png_path)

        m = meta[djvu_page]
        text, quality = parse_wikisource_table(m["raw"])
        assert quality in (3, 4), f"p.{djvu_page} quality={quality}"
        assert len(text) >= 200, f"p.{djvu_page} text too short: {len(text)}"
        text_sha = sha256_bytes((text + "\n").encode("utf-8"))
        (pages_dir / f"{stem}.txt").write_text(text + "\n", encoding="utf-8")

        records.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "djvu_page": djvu_page,
                "printed_page": printed_page,
                "width": w,
                "height": h,
                "image_sha256": img_sha,
                "text": text,
                "truth_sha256": text_sha,
                "truth_chars": len(text),
                "truth_lines": len(text.splitlines()),
                "source_djvu_sha256": djvu_sha,
                "reference_url": f"https://es.wikisource.org/wiki/Special:PermanentLink/{m['revid']}",
                "item_url": f"{COMMONS_URL}?page={djvu_page}",
                "wikisource_quality": quality,
                "wikisource_revid": m["revid"],
            }
        )

    with open(pairs_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Staged {len(records)} pages -> {pairs_path}")
    print(f"Source DjVu SHA-256: {djvu_sha}")
    print(f"Total chars: {sum(r['truth_chars'] for r in records)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=pathlib.Path, default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/l168_kunza"))
    ap.add_argument("--stage-dir", type=pathlib.Path, default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/l168_kunza/stage"))
    args = ap.parse_args()
    stage(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
