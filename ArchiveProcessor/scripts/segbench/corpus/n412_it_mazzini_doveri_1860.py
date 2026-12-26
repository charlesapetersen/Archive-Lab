#!/usr/bin/env python3
"""Stage N412: Giuseppe Mazzini, Doveri dell'uomo (London, 1860).

Closes Tier 1.a Italian slot ``it-type-19c-risorgimento-book`` (19c
Risorgimento & post-unification Italian printed book) with 12 clean, spotless,
unclipped, zero-marginalia, single-column pure-prose pages (~19,700 chars)
spanning Chapters I–XI of the iconic 1860 London edition printed for Italian
workers.

Sources:
- Images: Wikimedia Commons DjVu
  ``Doveri dell'uomo di Giuseppe Mazzini, Londra, 1860.djvu``
  (6,734,374 bytes, SHA-1 ``a683766b16de526fe0931c7d5b7f257eaa108b2e``,
  SHA-256 ``fd0516742e74e1568e5a37b62fd2579adbeba3423771e0f5fe9e1cd8036d75b6``,
  162 pages, 2450x3867 native scan, Public Domain; Google Books / UC Library
  via Internet Archive ``doveridelluomop00mazzgoog``).
- Transcriptions: Italian Wikisource
  ``Indice:Doveri dell'uomo di Giuseppe Mazzini, Londra, 1860.djvu``
  (all 12 selected pages double-proofread ``pagequality level="4"`` by human
  editors, CC BY-SA 4.0).

GT policy (Tier 2 reference, external-human-unreviewed):
- Normalized-diplomatic 19c Italian transcription per ``it.wikisource``
  ``level="4"`` conventions: original 1860 orthography, punctuation, and curly
  apostrophes preserved; ``{{Pt|visible|full}}`` cross-page hyphenation
  templates unwrapped to the exact printed visible fragment; wiki italic markup
  (``''...''``) stripped; running page numbers inside ``<noinclude>`` excluded
  consistently; Unicode NFC normalized.
- Visual pixel inspection of every selected rendered PNG (plus contact sheets)
  excluded ``p049`` (left-edge clip), ``p092`` (right-edge clip), ``p120``
  (right-edge bleed/clip), and ``p154`` (right-edge speckling), and applied
  one verified micro-fix:
    1. p018 (book p. 4, line 1): Wikisource typo ``emigrazioni dì paese`` ->
       printed ``emigrazioni di paese``.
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

STRATUM = "N412"
SOURCE = "it-mazzini-doveri-1860"
WORK_URL = "https://commons.wikimedia.org/wiki/File:Doveri_dell%27uomo_di_Giuseppe_Mazzini,_Londra,_1860.djvu"
WS_INDEX_URL = "https://it.wikisource.org/wiki/Indice:Doveri_dell%27uomo_di_Giuseppe_Mazzini,_Londra,_1860.djvu"
DJVU_NAME = "Doveri_dell_uomo_1860.djvu"
LICENCE = (
    "Images: Public domain 1860 printed book (Google Books / UC Library via Internet Archive "
    "doveridelluomop00mazzgoog and Wikimedia Commons; publish_image=false conservatively); "
    "Transcription: Italian Wikisource pagequality level=4 (CC BY-SA 4.0)."
)

# (djvu_page, book_page, chapter_topic)
PAGES = [
    (18, "b004", "Ch. I (Agli operai italiani) — emigration, poverty, and moral education"),
    (27, "b013", "Ch. I (Agli operai italiani) — material improvement and civic dignity"),
    (40, "b026", "Ch. II (Dio) — divine law, social belief, and human responsibility"),
    (53, "b039", "Ch. III (La legge) — progress, association, and collective humanity"),
    (60, "b046", "Ch. IV (Doveri verso l'umanità) — national liberty and sacrifice"),
    (72, "b058", "Ch. V (Doveri verso la patria) — emancipation, Rome, and labor"),
    (75, "b061", "Ch. V (Doveri verso la patria) — equality, law, and the nation"),
    (83, "b069", "Ch. VI (Doveri verso la famiglia) — equality of men and women"),
    (103, "b089", "Ch. VIII (Libertà) — popular sovereignty, republic, and liberties"),
    (111, "b097", "Ch. IX (Educazione) — critique of doctrinaires and progress"),
    (128, "b114", "Ch. XI (Questione economica) — labor, capital, and workers"),
    (140, "b126", "Ch. XI (Questione economica) — capital and labor united"),
]

# Visually verified micro-corrections against rendered DjVu scans.
PAGE_FIXES = {
    18: [("emigrazioni dì paese", "emigrazioni di paese")],
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_ws_text(raw_wikitext: str, page_num: int) -> str:
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw_wikitext, flags=re.S)
    body = re.sub(r"\{\{Pt\|([^|}]*)\|[^}]*\}\}", r"\1", body)
    body = body.replace("''", "")
    if re.search(r"[{}\[\]<>]", body):
        raise ValueError(f"Unexpected markup remaining on p{page_num:03d}: {body[:200]}")
    for old, new in PAGE_FIXES.get(page_num, []):
        if old not in body:
            raise ValueError(f"Expected substring {old!r} not found on p{page_num:03d}")
        body = body.replace(old, new, 1)
    body = re.sub(r"[ \t]+", " ", body)
    body = "\n".join(line.strip() for line in body.splitlines())
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return unicodedata.normalize("NFC", body)


def render_djvu_page(djvu_path: pathlib.Path, page_num: int, out_pnm: pathlib.Path) -> None:
    subprocess.run(
        ["ddjvu", "-format=pnm", f"-page={page_num}", str(djvu_path), str(out_pnm)],
        check=True,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/it-type-19c-risorgimento-book/raw"),
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/it-type-19c-risorgimento-book/stage-N412"),
    )
    ap.add_argument("--max-edge", type=int, default=2048)
    args = ap.parse_args()

    ws_path = args.cache / "ws_pages.json"
    djvu_path = args.cache / DJVU_NAME
    if not ws_path.is_file():
        raise FileNotFoundError(f"Missing {ws_path}")
    if not djvu_path.is_file():
        raise FileNotFoundError(f"Missing {djvu_path}")

    ws_data = json.loads(ws_path.read_text(encoding="utf-8"))

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = args.out / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for page_num, bpage, topic in PAGES:
        entry = ws_data[str(page_num)]
        if entry.get("quality") != 4:
            raise ValueError(f"Page {page_num} is not quality=4 (got {entry.get('quality')})")
        gt_text = extract_ws_text(entry["content"], page_num)

        page_id = f"{bpage}_p{page_num:03d}"
        img_name = f"{SOURCE}__{page_id}.jpg"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        pnm_path = tmp_dir / f"p{page_num:03d}.pnm"
        render_djvu_page(djvu_path, page_num, pnm_path)
        with Image.open(pnm_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if max(w, h) > args.max_edge:
                scale = args.max_edge / max(w, h)
                rgb = rgb.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
            rgb.save(img_out, format="JPEG", quality=90, optimize=True)
            width, height = rgb.size
        pnm_path.unlink(missing_ok=True)

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text)
        total_chars += chars
        lines = len(gt_text.splitlines())

        ws_url = (
            "https://it.wikisource.org/wiki/"
            f"Pagina:Doveri_dell%27uomo_di_Giuseppe_Mazzini,_Londra,_1860.djvu/{page_num}"
        )
        rows.append(
            {
                "collection": (
                    "Google Books / UC Library scan via Internet Archive (doveridelluomop00mazzgoog) "
                    "and Wikimedia Commons DjVu; transcription via Italian Wikisource pagequality level=4 (CC BY-SA 4.0)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Normalized-diplomatic 19c Italian transcription from it.wikisource double-proofread "
                    "level=4 edition. Original 1860 orthography and punctuation preserved; {{Pt}} cross-page "
                    "hyphenation unwrapped to visible fragment; wiki italic markup stripped; running page "
                    "numbers inside <noinclude> excluded consistently; NFC normalized. One pixel-verified "
                    "micro-fix applied (p018: 'emigrazioni dì paese' -> 'emigrazioni di paese')."
                ),
                "doc_type": "print",
                "document_date": "1860",
                "edition_url": WORK_URL,
                "era": "19c Risorgimento Italian printed book (1860, London)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": WORK_URL,
                "item_url": WORK_URL,
                "kind": f"19c Risorgimento Italian printed book — Doveri dell'uomo, p. {int(bpage[1:])} ({topic})",
                "language": "Italian",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "London",
                "publication_country": "United Kingdom",
                "publish_image": False,
                "reference_url": ws_url,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"p. {int(bpage[1:])} (IA doveridelluomop00mazzgoog / it.ws djvu/{page_num})",
                "source_work": "Doveri dell'uomo (Giuseppe Mazzini, Londra, 1860)",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": lines,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:10s} | {width}x{height} | {chars:4d} chars | {gt_text[:52]}")

    try:
        tmp_dir.rmdir()
    except OSError:
        pass

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
