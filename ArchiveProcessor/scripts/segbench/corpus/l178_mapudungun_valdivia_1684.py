#!/usr/bin/env python3
"""Stage L178: Arte y Gramatica General de la lengua que corre en todo el Reyno de Chile (Valdivia, 1684).

Source:
  Luis de Valdivia, S.J. (1561–1642), *Arte y Gramatica General de la lengua
  que corre en todo el Reyno de Chile, con un Vocabulario y Confessonario*
  (Sevilla: Thomás López de Haro, 1684 [1606]; Memoria Chilena 8485;
  Wikidata Q134094925; public domain via Wikimedia Commons
  `File:Valdivia, Luis. 1684. Arte y Gramatica General de la lengua que corre en todo el Reyno de Chile, con un Vocabulario y Confessonario.djvu`).

Language:
  Mapudungun (Araucanian family; indigenous language of south-central Chile
  and Argentina; ISO 639-3 `arn`, Glottolog `mapu1245`), with 17th-century
  Spanish grammatical prose and glosses. Distinct era, print tradition, and
  genre from L35 (Manquilef 1914 modern Chilean bilingual ethnography):
  1684 Seville colonial grammar treatise (230 years earlier), preserving
  early-modern orthography (`v`/`u`, `i`/`y`, `ç`, `ñ`, pilcrows `¶`, section
  marks `§`, and fleuron ornaments `❈`).

Truth:
  Spanish Wikisource ProofreadPage (`Página:Valdivia, Luis. 1684. ...djvu/<N>`),
  with 2 Validated (`quality 4`: PDF pp. 9–10) and 13 Proofread (`quality 3`:
  PDF pp. 12–16, 18–25) secular grammar pages (`DE LA PRONVNCIACION`,
  `Y ORTOGRAPHIA`, `DECLARACION`, `DECLINACION`, `CONIVGACION`). Zero `<ref>`
  tags, zero `ilegible` markers, zero Cyrillic/Greek homoglyphs. Excluded:
  front matter (pp. 1–8), table-layout pages (pp. 11, 17), later Confessonario/
  religious sections.

Mechanical transforms:
  - Strip `<noinclude>...</noinclude>`, `<includeonly>...</includeonly>`, HTML
    comments `<!--- ... --->`, and `{{np}}`/`{{npt}}`.
  - Expand `{{am}}`→`am`, `{{an}}`→`an`, `{{om}}`→`om`.
  - Keep diplomatic printed reading for `{{corr|orig|fix}}` → `orig`.
  - Unwrap `{{grandeinicial|...}}`, `{{t2|...}}`, `{{t3|...}}`, `{{c|...}}`.
  - Decode HTML numeric entities (`&#42;`→`*`).
  - Strip MediaWiki emphasis markers (`'''`, `''`) while preserving single
    apostrophes.
  - NFC-normalize and assert no leftover `{{`, `}}`, `<`, `>`, or Cyrillic/
    Greek homoglyphs.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import subprocess
import unicodedata
import urllib.parse
import urllib.request
from typing import Any

STRATUM = "L178"
SOURCE = "es-wikisource-mapudungun-valdivia-1684"
COMMONS_FILE = (
    "File:Valdivia, Luis. 1684. Arte y Gramatica General de la lengua que corre "
    "en todo el Reyno de Chile, con un Vocabulario y Confessonario.djvu"
)
COMMONS_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:Valdivia,_Luis._1684._Arte_y_Gramatica_General_de_la_lengua_que_corre_"
    "en_todo_el_Reyno_de_Chile,_con_un_Vocabulario_y_Confessonario.djvu"
)
COMMONS_DIRECT_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/2/28/"
    "Valdivia%2C_Luis._1684._Arte_y_Gramatica_General_de_la_lengua_que_corre_"
    "en_todo_el_Reyno_de_Chile%2C_con_un_Vocabulario_y_Confessonario.djvu"
)
EXPECTED_DJVU_SHA256 = "d4fbaf40d8ad02312525bc6b9a76624657fb49ed0b90cdd6b21a6156d548b320"
WIKISOURCE_PREFIX = (
    "Página:Valdivia, Luis. 1684. Arte y Gramatica General de la lengua que corre "
    "en todo el Reyno de Chile, con un Vocabulario y Confessonario.djvu/"
)
WIKISOURCE_INDEX = (
    "https://es.wikisource.org/wiki/%C3%8Dndice:"
    "Valdivia,_Luis._1684._Arte_y_Gramatica_General_de_la_lengua_que_corre_"
    "en_todo_el_Reyno_de_Chile,_con_un_Vocabulario_y_Confessonario.djvu"
)
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

# (djvu_page, printed_page)
PAGES = [
    (9, 2),
    (10, 3),
    (12, 5),
    (13, 6),
    (14, 7),
    (15, 8),
    (16, 9),
    (18, 11),
    (19, 12),
    (20, 13),
    (21, 14),
    (22, 15),
    (23, 16),
    (24, 17),
    (25, 18),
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
    text = re.sub(r"<!-{2,}.*?-{2,}>", "", text, flags=re.S)
    text = text.replace("{{npt}}", "").replace("{{np}}", "")
    text = text.replace("{{am}}", "am").replace("{{an}}", "an").replace("{{om}}", "om")
    text = re.sub(r"\{\{corr\|([^|}]*)\|[^}]*\}\}", r"\1", text)
    text = re.sub(r"\{\{grandeinicial\|([^}|]+)(?:\|[^}]*)?\}\}", r"\1", text)
    text = re.sub(r"\{\{(?:t2|t3|c)\|([^}|]+)(?:\|[^}]*)?\}\}", r"\1", text)
    text = html.unescape(text)
    text = text.replace("'''", "").replace("''", "")

    lines: list[str] = []
    for raw_line in text.splitlines():
        s = re.sub(r"[ \t]+", " ", raw_line).strip()
        if s:
            lines.append(s)

    out = unicodedata.normalize("NFC", "\n".join(lines)) + "\n"
    for bad in ("{{", "}}", "<", ">"):
        if bad in out:
            raise ValueError(f"Leftover markup {bad!r} in parsed text:\n{out[:400]}")
    for ch in out:
        cp = ord(ch)
        if (0x0370 <= cp <= 0x03FF) or (0x0400 <= cp <= 0x04FF):
            raise ValueError(f"Unexpected Greek/Cyrillic homoglyph U+{cp:04X} ({ch!r})")
    return out, quality


def fetch_djvu(djvu_path: pathlib.Path) -> None:
    if djvu_path.exists() and sha256_file(djvu_path) == EXPECTED_DJVU_SHA256:
        return
    djvu_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(COMMONS_DIRECT_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    digest = sha256_bytes(data)
    if digest != EXPECTED_DJVU_SHA256:
        raise ValueError(f"DjVu SHA-256 mismatch: {digest} != {EXPECTED_DJVU_SHA256}")
    djvu_path.write_bytes(data)


def fetch_wikisource(cache_path: pathlib.Path) -> dict[str, dict[str, Any]]:
    if cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    titles = [f"{WIKISOURCE_PREFIX}{p}" for p, _ in PAGES]
    url = "https://es.wikisource.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "titles": "|".join(titles),
            "prop": "revisions",
            "rvprop": "ids|content|timestamp|user",
            "rvslots": "main",
            "format": "json",
        }
    )
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    out: dict[str, dict[str, Any]] = {}
    for pinfo in data.get("query", {}).get("pages", {}).values():
        t = pinfo["title"]
        pn = int(t.rsplit("/", 1)[1])
        rev = pinfo["revisions"][0]
        out[str(pn)] = {
            "page": pn,
            "title": t,
            "revid": rev["revid"],
            "timestamp": rev["timestamp"],
            "user": rev.get("user", ""),
            "wikitext": rev["slots"]["main"]["*"],
        }
    cache_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def render_page_png(djvu_path: pathlib.Path, page_num: int, out_png: pathlib.Path) -> None:
    if out_png.exists():
        return
    out_png.parent.mkdir(parents=True, exist_ok=True)
    tif = out_png.with_suffix(".tmp.tif")
    subprocess.run(
        ["ddjvu", "-format=tiff", f"-page={page_num}", str(djvu_path), str(tif)],
        check=True,
    )
    subprocess.run(
        ["sips", "-s", "format", "png", str(tif), "--out", str(out_png)],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    tif.unlink(missing_ok=True)


def png_dimensions(path: pathlib.Path) -> tuple[int, int]:
    out = subprocess.check_output(
        ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], text=True
    )
    w = int(re.search(r"pixelWidth:\s*(\d+)", out).group(1))
    h = int(re.search(r"pixelHeight:\s*(\d+)", out).group(1))
    return w, h


def stage(work_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    src_dir = work_dir / "source"
    djvu_path = src_dir / "valdivia_1684.djvu"
    ws_path = src_dir / "wikisource_pages.json"
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    fetch_djvu(djvu_path)
    ws_pages = fetch_wikisource(ws_path)

    djvu_sha = sha256_file(djvu_path)
    assert djvu_sha == EXPECTED_DJVU_SHA256

    collection = (
        "Luis de Valdivia, S.J., Arte y Gramatica General de la lengua que corre "
        "en todo el Reyno de Chile, con un Vocabulario y Confessonario "
        "(Sevilla: Thomás López de Haro, 1684 [1606]; Memoria Chilena 8485; "
        "Wikidata Q134094925)"
    )
    convention = (
        "Spanish Wikisource ProofreadPage transcription (quality 4 Validated on "
        "PDF pp. 9–10, quality 3 Proofread on PDF pp. 12–16, 18–25) kept verbatim "
        "with mechanical layout stripping only (templates unwrapped, {{am}}/{{an}}/"
        "{{om}} expanded, {{corr|orig|fix}} kept diplomatic as orig, &#42; decoded "
        "to *, NFC-normalized). Preserves Valdivia's 1684 orthography including "
        "v/u, i/y, ç, ñ, pilcrows (¶), section marks (§), and fleuron ornaments (❈). "
        "Wikisource generally normalizes long-s (ſ) to round s."
    )
    licence = (
        "1684 Seville imprint (author d. 1642), public domain via Memoria Chilena "
        "and Wikimedia Commons; Spanish Wikisource transcription CC BY-SA 4.0"
    )
    contamination = (
        "Public Memoria Chilena / Wikimedia Commons 1684 imprint scan and Spanish "
        "Wikisource ProofreadPage transcription. See L178-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for djvu_page, printed_page in PAGES:
        page_id = f"p{djvu_page:03d}"
        png_path = pages_dir / f"{page_id}.png"
        txt_path = pages_dir / f"{page_id}.txt"

        render_page_png(djvu_path, djvu_page, png_path)
        w, h = png_dimensions(png_path)

        ws_rec = ws_pages[str(djvu_page)]
        txt, quality = parse_wikisource_page(ws_rec["wikitext"])
        if quality not in (3, 4):
            raise ValueError(f"{page_id} has quality {quality}, expected 3 or 4")
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        revid = int(ws_rec["revid"])
        rec = {
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": f"https://es.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "era": "1684",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{COMMONS_URL}?page={djvu_page}",
            "item_url": f"{COMMONS_URL}?page={djvu_page}",
            "kind": "late 17th-century printed colonial grammar treatise (Mapudungun and Spanish)",
            "language": "Mapudungun and Spanish",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": printed_page,
            "publish_image": False,
            "reference_url": f"https://es.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "script": "Latn",
            "source": SOURCE,
            "source_page": djvu_page,
            "source_pdf_sha256": djvu_sha,
            "stratum": STRATUM,
            "truth_chars": len(txt),
            "truth_lines": len(txt.splitlines()),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
            "wikisource_quality": quality,
            "wikisource_revid": revid,
        }
        records.append(rec)

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode(
            "utf-8"
        )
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--work-dir",
        type=pathlib.Path,
        default=pathlib.Path.home()
        / "Library/Caches/ArchiveSuiteRehearsal/mapudungun-valdivia-1684",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
