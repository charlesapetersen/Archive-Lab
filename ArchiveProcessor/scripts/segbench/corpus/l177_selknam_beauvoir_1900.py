#!/usr/bin/env python3
"""Stage L177: Pequeño diccionario del idioma fueguino-ona (Beauvoir, c. 1900).

Source:
  José María Beauvoir (1850–1930), *Pequeño diccionario del idioma
  fueguino-ona con su correspondiente castellano*, 1ª y 2ª parte (Buenos Aires:
  Escuela Tipográfica Salesiana, c. 1900; Academia Argentina de Letras;
  Wikidata Q51883986; public domain via Wikimedia Commons
  `File:Pequeño diccionario del idioma fueguino-ona - José María Beauvoir.pdf`).

Language:
  Selk'nam / Ona (Chonan family; dormant/extinct indigenous language of Tierra
  del Fuego, Argentina and Chile; ISO 639-3 `ona`, Glottolog `onaa1245`), with
  Spanish headwords. Preserves Beauvoir's c. 1900 orthography including
  glottal/ejective apostrophes and diaereses (`ï`, `ü`, `ō`, `û`, `ê`, `á`, `é`,
  `í`, `ó`, `ú`, `ñ`).

Truth:
  Spanish Wikisource ProofreadPage (`Página:Pequeño diccionario del idioma
  fueguino-ona - José María Beauvoir.pdf/<N>`), all 11 selected pages at
  quality 3 (`Proofread`), zero footnotes, zero `frase ditto`, zero stray
  braces, zero Cyrillic/Greek homoglyphs.

Selection (11 clean two-column printed Spanish–Selk'nam dictionary pages):
  PDF pp. 13, 14, 15, 17, 18, 22, 23, 25, 26, 29, 31
  (printed pp. 11, 12, 13, 15, 16, 20, 21, 23, 24, 27, 29).
  Excluded: pp. 1–10 (front matter / clipped p. 10), pp. 11–12 (`<ref>`),
  p. 16 (`ọ` anomaly), p. 19 (Cyrillic homoglyphs `КНТагер`), p. 20 (single-`|`
  separator typo `Fase (de la luna)|Fleche'`), p. 21 (`<br/>` and `|G` typo),
  p. 24 (`{cururo)` typo), p. 27 (stray `{{`), p. 28 (`(hartar}` typo),
  p. 30 (typo braces `}` in `Tárro (jarro}` / `Teñir (la cara}`),
  p. 32 (short 12-row end page), p. 33 (proper names list), p. 34
  (`frase ditto`), pp. 35–36 (phrases with `<ref>` / `ã`).

Mechanical transforms:
  - Strip `<noinclude>...</noinclude>`, `<includeonly>...</includeonly>`, and
    `{{npt}}` continuation wrapper.
  - Replace `{{ditto|...}}` with `«` (matching the printed ditto glyph).
  - Unwrap `{{t2|...}}`, `{{t3|...}}`, `{{c|...}}` formatting templates.
  - Strip MediaWiki table markup (`{|`, `|}`, `|-`, `colspan=2|`), join
    cell separator `||` as a single space, and strip `''` / `'''` emphasis
    markers while preserving intra-word apostrophes (`'`).
  - NFC-normalize and assert no leftover `{{`, `}}`, `<`, `>`, `|`, or
    Cyrillic/Greek homoglyphs.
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

STRATUM = "L177"
SOURCE = "es-wikisource-selknam-beauvoir-1900"
COMMONS_FILE = "File:Pequeño diccionario del idioma fueguino-ona - José María Beauvoir.pdf"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:Peque%C3%B1o_diccionario_del_idioma_fueguino-ona_-_Jos%C3%A9_Mar%C3%ADa_Beauvoir.pdf"
COMMONS_DIRECT_URL = "https://upload.wikimedia.org/wikipedia/commons/d/df/Peque%C3%B1o_diccionario_del_idioma_fueguino-ona_-_Jos%C3%A9_Mar%C3%ADa_Beauvoir.pdf"
EXPECTED_PDF_SHA256 = "1882d8f02790015e81e62cecc74a8272639638ce9480cb4db8ec6cd9a6504709"
WIKISOURCE_PREFIX = "Página:Pequeño diccionario del idioma fueguino-ona - José María Beauvoir.pdf/"
WIKISOURCE_INDEX = "https://es.wikisource.org/wiki/%C3%8Dndice:Peque%C3%B1o_diccionario_del_idioma_fueguino-ona_-_Jos%C3%A9_Mar%C3%ADa_Beauvoir.pdf"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

PAGES = [
    (13, 11),
    (14, 12),
    (15, 13),
    (17, 15),
    (18, 16),
    (22, 20),
    (23, 21),
    (25, 23),
    (26, 24),
    (29, 27),
    (31, 29),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_wikisource_page(raw: str) -> tuple[str, int]:
    m = re.search(r'<pagequality\s+level="(\d+)"', raw)
    quality = int(m.group(1)) if m else -1

    text = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    text = re.sub(r"</?includeonly>", "", text)
    text = text.replace("{{npt}}", "")
    text = re.sub(r"\{\{[dD]itto\|[^}]*\}\}", "«", text)
    text = re.sub(r"\{\{(?:t2|t3|c)\|([^}|]+)(?:\|[^}]*)?\}\}", r"\1", text)
    text = re.sub(r"\{\|[^\n]*", "", text)
    text = text.replace("|}", "")

    lines: list[str] = []
    for raw_line in text.splitlines():
        s = raw_line.strip()
        if not s or s == "|-" or s.startswith("|-"):
            continue
        if s.startswith("!"):
            s = s[1:].replace("!!", " ")
        elif s.startswith("|"):
            s = s[1:]
        s = re.sub(r"^colspan\s*=\s*\d+\s*\|\s*", "", s, flags=re.I)
        s = s.replace("||", " ")
        s = s.replace("'''", "").replace("''", "")
        s = re.sub(r"[ \t]+", " ", s).strip()
        if s:
            lines.append(s)

    out = unicodedata.normalize("NFC", "\n".join(lines))
    return out, quality


def find_cached_pdf(cache_dir: pathlib.Path) -> pathlib.Path:
    for name in (
        "Peque_o_diccionario_del_idioma_fueguino-ona_-_Jos__Mar_a_Beauvoir.pdf",
        "Pequeño diccionario del idioma fueguino-ona - José María Beauvoir.pdf",
    ):
        cand = cache_dir / name
        if cand.exists() and cand.stat().st_size > 1_000_000:
            return cand
    matches = sorted(cache_dir.glob("*.pdf"))
    if matches:
        return matches[0]
    raise FileNotFoundError(
        f"Source PDF not found in {cache_dir}; fetch {COMMONS_DIRECT_URL} via fetch-job first."
    )


def fetch_wikitext_map(cache_dir: pathlib.Path) -> dict[int, dict[str, Any]]:
    cached_json = cache_dir / "ws_pages_1_36.json"
    if cached_json.exists():
        raw_map = json.loads(cached_json.read_text(encoding="utf-8"))
        return {int(k): v for k, v in raw_map.items()}

    wt_dir = cache_dir / "wikitext"
    wt_dir.mkdir(parents=True, exist_ok=True)
    missing = [pg for pg, _ in PAGES if not (wt_dir / f"p{pg}.wiki").exists()]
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
    result: dict[int, dict[str, Any]] = {}
    for pg, _ in PAGES:
        m = json.loads((wt_dir / f"p{pg}.meta.json").read_text(encoding="utf-8"))
        m["content"] = (wt_dir / f"p{pg}.wiki").read_text(encoding="utf-8")
        result[pg] = m
    return result


def render_pdf_page(pdf_path: pathlib.Path, page: int, out_png: pathlib.Path) -> tuple[int, int]:
    if not out_png.exists() or out_png.stat().st_size < 10_000:
        prefix = out_png.with_suffix("")
        subprocess.run(
            ["pdftoppm", "-png", "-r", "150", "-f", str(page), "-l", str(page), "-singlefile", str(pdf_path), str(prefix)],
            check=True,
        )
    with open(out_png, "rb") as f:
        header = f.read(24)
    return struct.unpack(">II", header[16:24])


def stage(cache_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    pdf_path = find_cached_pdf(cache_dir)
    pdf_sha = sha256_file(pdf_path)
    assert pdf_sha == EXPECTED_PDF_SHA256, f"PDF SHA-256 mismatch: {pdf_sha} != {EXPECTED_PDF_SHA256}"

    wt_map = fetch_wikitext_map(cache_dir)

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

        m = wt_map[pdf_page]
        text, quality = parse_wikisource_page(m["content"])
        assert quality in (3, 4), f"p.{pdf_page} quality={quality}"
        assert len(text) >= 1000, f"p.{pdf_page} text too short: {len(text)}"
        for bad in ("{{", "}}", "<", ">", "|"):
            assert bad not in text, f"p.{pdf_page} leftover markup {bad!r}"
        for ch in text:
            if ord(ch) > 127:
                name = unicodedata.name(ch, "")
                assert "CYRILLIC" not in name and "GREEK" not in name, (
                    f"p.{pdf_page} non-Latin homoglyph {ch!r} ({name})"
                )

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
    print(f"Source pairs SHA-256: {sha256_file(pairs_path)}")
    print(f"Total chars: {sum(r['truth_chars'] for r in records)}")
    print(f"Total lines: {sum(r['truth_lines'] for r in records)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache-dir",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/w52-ona-beauvoir-1901"),
    )
    ap.add_argument(
        "--stage-dir",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/w52-ona-beauvoir-1901/stage1"),
    )
    args = ap.parse_args()
    stage(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
