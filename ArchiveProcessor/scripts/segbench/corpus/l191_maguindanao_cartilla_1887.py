#!/usr/bin/env python3
"""Stage L191: Cartilla moro-castellana para los maguindanaos (Juanmartí, 1887).

Source:
  Jacinto Juanmartí (attributed), *Cartilla moro-castellana para los
  maguindanaos* (Manila: Imprenta y Litografía de M. Perez, hijo, San Jacinto
  30.—Binondo, 1887; Biblioteca Nacional de España scan via Wikimedia Commons
  `File:Cartilla_moro-castellana_para_los_maguindanaos.pdf`, public domain),
  12 consecutive Latin-script secular vocabulary/phrase pages (Lessons 4–8,
  PDF pp. 20, 22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 42 = printed pp. 15, 17,
  19, 21, 23, 25, 27, 29, 31, 33, 35, 37).

  The interleaved odd pages contain the parallel lithographed vocalized Jawi /
  Arabic-script lessons; they are excluded here because their Wikisource level-3
  transcriptions omit parts of the dense lithographed harakat system. Lesson 9
  (starting on PDF p. 44 with Bismillah) and the remaining moral/prayer pages
  are also excluded.

Language:
  Maguindanao (ISO 639-3 `mdh`, Glottolog `magu1243`, Austronesian / Danao,
  Mindanao, Philippines) with parallel Spanish glosses. First Maguindanao
  stratum in ArchiveOCRBench. Preserves authentic 1887 Spanish-Philippine
  orthography, including combining tilde `g̃` (U+0067 U+0303) for the velar
  nasal, `ñ`, historical accentuation (`Dia`, `Miercoles`, `Sabado`,
  `corazon`), and the original 1887 misprint `nang̃a` for `mang̃a` on p. 33.

Truth:
  Wikisource (`wikisource.org`) ProofreadPage level-3 human-proofread
  transcriptions at pinned revision IDs, visually verified 12/12 pages against
  the 1887 BNE scans. Kept conservatively at Tier 2
  (`external-human-unreviewed`).

Mechanical transforms & visually verified adjustments:
  - Strip `<noinclude>...</noinclude>` headers (ProofreadPage tag and running
    printed page number), `<section .../>`, `<div>`/`</div>`, `{{rule|...}}`,
    and `{{nop}}`.
  - Render `{{c|LECCIÓN N.{{sup|a}}}}` as `LECCIÓN N.ª`.
  - Join each definition-list pair (`;X` / `:Y`) as `X—Y` (U+2014 em-dash),
    matching the 1887 printed punctuation.
  - Apply two visually verified Check 1 typo fixes against the 1887 BNE scans:
      * PDF p. 26 (printed p. 21): `Enum.—Seis.` -> `Enum—Seis.` (no period
        after `Enum` in the 1887 print).
      * PDF p. 38 (printed p. 33): `Su uaga.—El hombro.` -> `Su uaga,—El
        hombro.` (comma after `uaga` in the 1887 print).
  - Crop the bottom 4% (`height * 0.96`) of each rendered page PNG to remove
    the modern grey `© Biblioteca Nacional de España` digital scan watermark
    while keeping wide white margin below the 1887 printed text.
  - NFC-normalize, collapse horizontal whitespace, and assert zero leftover
    `<`, `>`, `{`, or `}` tokens.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import unicodedata
import urllib.parse
import urllib.request
from typing import Any

from PIL import Image

STRATUM = "L191"
SOURCE = "wikisource-mdh-cartilla-1887"
COMMONS_FILE = "Cartilla_moro-castellana_para_los_maguindanaos.pdf"
PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/b/be/"
    "Cartilla_moro-castellana_para_los_maguindanaos.pdf"
)
PDF_SHA256 = "2db8cbbccc9ed73469256b33e24fccdc9988e70b442a1f30eacef26e1cce1880"
WS_INDEX_URL = (
    "https://wikisource.org/wiki/"
    "Index:Cartilla_moro-castellana_para_los_maguindanaos.pdf"
)
COMMONS_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:Cartilla_moro-castellana_para_los_maguindanaos.pdf"
)
UA = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"
CROP_BOTTOM_FRACTION = 0.96

# (pdf_page, printed_page, pinned_wikisource_revid)
PAGES: list[tuple[int, int, int]] = [
    (20, 15, 1112454),
    (22, 17, 1112413),
    (24, 19, 1112501),
    (26, 21, 1112415),
    (28, 23, 1112416),
    (30, 25, 1112461),
    (32, 27, 1112419),
    (34, 29, 1112465),
    (36, 31, 1112467),
    (38, 33, 1112423),
    (40, 35, 1112470),
    (42, 37, 1112472),
]

TYPO_FIXES: dict[int, list[tuple[str, str]]] = {
    26: [("Enum.—Seis.", "Enum—Seis.")],
    38: [("Su uaga.—El hombro.", "Su uaga,—El hombro.")],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_pdf(work_dir: pathlib.Path) -> pathlib.Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = work_dir / COMMONS_FILE
    if not pdf_path.exists():
        req = urllib.request.Request(PDF_URL, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            pdf_path.write_bytes(r.read())
    got = sha256_file(pdf_path)
    if got != PDF_SHA256:
        raise ValueError(f"PDF sha256 mismatch: expected {PDF_SHA256}, got {got}")
    return pdf_path


def ensure_wikitext(work_dir: pathlib.Path) -> dict[int, dict[str, Any]]:
    cache_path = work_dir / "ws_revs.json"
    if cache_path.exists():
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        out: dict[int, dict[str, Any]] = {}
        ok = True
        for pdf_page, _, revid in PAGES:
            entry = raw.get(str(pdf_page))
            if not entry or int(entry.get("revid", 0)) != revid:
                ok = False
                break
            out[pdf_page] = entry
        if ok:
            return out

    titles = "|".join(
        f"Page:Cartilla moro-castellana para los maguindanaos.pdf/{pdf_page}"
        for pdf_page, _, _ in PAGES
    )
    url = "https://wikisource.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "titles": titles,
            "prop": "revisions",
            "rvprop": "content|ids|timestamp",
            "rvslots": "main",
            "format": "json",
        }
    )
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    data = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
    by_page: dict[int, dict[str, Any]] = {}
    rev_map = {pdf_page: revid for pdf_page, _, revid in PAGES}
    for p in data["query"]["pages"].values():
        pdf_page = int(p["title"].rsplit("/", 1)[1])
        rev = p["revisions"][0]
        got_rev = int(rev["revid"])
        if got_rev != rev_map[pdf_page]:
            # Fallback to fetching exact pinned revid
            u2 = "https://wikisource.org/w/api.php?" + urllib.parse.urlencode(
                {
                    "action": "query",
                    "revids": str(rev_map[pdf_page]),
                    "prop": "revisions",
                    "rvprop": "content|ids|timestamp",
                    "rvslots": "main",
                    "format": "json",
                }
            )
            r2 = urllib.request.Request(u2, headers={"User-Agent": UA})
            d2 = json.loads(urllib.request.urlopen(r2, timeout=30).read().decode("utf-8"))
            rev = next(iter(d2["query"]["pages"].values()))["revisions"][0]
        wt = rev["slots"]["main"]["*"]
        by_page[pdf_page] = {
            "revid": int(rev["revid"]),
            "timestamp": rev["timestamp"],
            "wikitext": wt,
            "sha256": sha256_bytes(wt.encode("utf-8")),
        }
    cache_path.write_text(
        json.dumps({str(k): v for k, v in sorted(by_page.items())}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return by_page


def clean_wikitext(pdf_page: int, wt: str) -> str:
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    body = re.sub(r"<section\b[^>]*/>", "", body)
    body = re.sub(r"</?div\b[^>]*>", "", body)
    body = re.sub(r"\{\{rule\|[^}]+\}\}", "", body)
    body = re.sub(r"\{\{nop\}\}", "", body)
    body = re.sub(
        r"\{\{c\|LECCIÓN\s+(\d+)\.\{\{sup\|a\}\}\}\}",
        r"LECCIÓN \1.ª",
        body,
    )

    lines_out: list[str] = []
    raw_lines = [ln.strip() for ln in body.splitlines()]
    i = 0
    while i < len(raw_lines):
        ln = raw_lines[i]
        if not ln:
            i += 1
            continue
        if ln.startswith(";"):
            term = re.sub(r"\s+", " ", ln[1:].strip())
            if i + 1 < len(raw_lines) and raw_lines[i + 1].startswith(":"):
                gloss = re.sub(r"\s+", " ", raw_lines[i + 1][1:].strip())
                lines_out.append(f"{term}—{gloss}")
                i += 2
                continue
            raise ValueError(f"Unpaired ';' line on PDF p.{pdf_page}: {ln!r}")
        if ln.startswith(":"):
            raise ValueError(f"Unexpected ':' line on PDF p.{pdf_page}: {ln!r}")
        lines_out.append(re.sub(r"\s+", " ", ln))
        i += 1

    text = unicodedata.normalize("NFC", "\n".join(lines_out))
    for old, new in TYPO_FIXES.get(pdf_page, []):
        if old not in text:
            raise ValueError(f"Expected Check 1 typo fix target {old!r} not found on p.{pdf_page}")
        text = text.replace(old, new, 1)

    for forbidden in ("<", ">", "{", "}"):
        if forbidden in text:
            raise ValueError(f"Leftover markup char {forbidden!r} on PDF p.{pdf_page}: {text!r}")
    if not text.strip():
        raise ValueError(f"Empty truth on PDF p.{pdf_page}")
    return text


def render_page_png(pdf_path: pathlib.Path, pdf_page: int, out_png: pathlib.Path) -> tuple[int, int]:
    stem = out_png.with_suffix("")
    raw_png = pathlib.Path(f"{stem}-raw.png")
    if raw_png.exists():
        raw_png.unlink()
    cmd = [
        "pdftoppm",
        "-png",
        "-r",
        "150",
        "-singlefile",
        "-f",
        str(pdf_page),
        "-l",
        str(pdf_page),
        str(pdf_path),
        str(stem) + "-raw",
    ]
    subprocess.run(cmd, check=True)
    with Image.open(raw_png) as im:
        w, h = im.size
        crop_h = int(h * CROP_BOTTOM_FRACTION)
        cropped = im.crop((0, 0, w, crop_h)).convert("RGB")
        cropped.save(out_png, format="PNG", optimize=True)
    raw_png.unlink()
    return w, crop_h


def stage(work_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    pdf_path = ensure_pdf(work_dir)
    ws_data = ensure_wikitext(work_dir)

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    collection = (
        "Jacinto Juanmartí (attributed), Cartilla moro-castellana para los "
        "maguindanaos (Manila: Imprenta y Litografía de M. Perez, hijo, "
        "Binondo, 1887; Biblioteca Nacional de España scan via Wikimedia Commons)"
    )
    convention = (
        "Wikisource ProofreadPage level-3 transcriptions at pinned revision IDs "
        "for 12 Latin-script secular vocabulary/phrase pages (Lessons 4–8, "
        "PDF pp. 20–42 even = printed pp. 15–37). Definition-list pairs (;X/:Y) "
        "joined with printed em-dash (U+2014). Two visually verified Check 1 "
        "typo fixes: Enum.—Seis. -> Enum—Seis. (p. 26) and Su uaga.—El hombro. "
        "-> Su uaga,—El hombro. (p. 38). Bottom 4% cropped deterministically to "
        "remove modern BNE digital watermark. Preserves 1887 Spanish-Philippine "
        "g̃ (U+0067 U+0303), ñ, historical accents, and original misprint nang̃a "
        "(p. 38). NFC-normalized."
    )
    licence = (
        "1887 Manila imprint (public domain; Biblioteca Nacional de España / "
        "Wikimedia Commons) and Wikisource transcription (CC BY-SA 4.0)"
    )
    contamination = (
        "Public Wikimedia Commons 1887 BNE scan and Wikisource level-3 "
        "transcription. See L191-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for pdf_page, printed_page, revid in PAGES:
        page_id = f"p{pdf_page:03d}"
        png_path = pages_dir / f"{page_id}.png"
        txt_path = pages_dir / f"{page_id}.txt"

        w, h = render_page_png(pdf_path, pdf_page, png_path)
        txt = clean_wikitext(pdf_page, ws_data[pdf_page]["wikitext"])
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rec = {
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": WS_INDEX_URL,
            "era": "1887",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": COMMONS_URL,
            "item_url": (
                f"https://wikisource.org/wiki/"
                f"Page:Cartilla_moro-castellana_para_los_maguindanaos.pdf/{pdf_page}"
                f"?oldid={revid}"
            ),
            "kind": (
                "19th-century bilingual printed literacy primer and secular "
                "vocabulary (Maguindanao in Latin script with Spanish glosses)"
            ),
            "language": "Maguindanao",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": printed_page,
            "publish_image": False,
            "reference_url": WS_INDEX_URL,
            "script": "Latn",
            "source": SOURCE,
            "source_page": pdf_page,
            "source_pdf_sha256": PDF_SHA256,
            "stratum": STRATUM,
            "truth_chars": len(txt),
            "truth_lines": len(txt.splitlines()),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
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
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/mdh-cartilla-1887",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
