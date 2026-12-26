#!/usr/bin/env python3
"""Stage N371: Thomas Lirer, Schwäbische Chronik (Ulm: Konrad Dinckmut, 1486).

Closes Tier 1.a slot ``de-type-incunabula-15c`` (15c German vernacular
incunabula in Bastarda / Schwabacher type) with 12 clean, single-column,
pure-prose folio pages (19,934 chars) spanning f. 10v through f. 38r
of the illustrated Swabian chronicle printed in Ulm in 1486.

Sources:
- Images: Herzog August Bibliothek (HAB) Wolfenbüttel, shelfmark
  ``153.4 Quod. 2° (1)`` (PPN 470371943, GW M18548), via HAB Digital Library
  (https://diglib.hab.de/wdb.php?dir=inkunabeln/153-4-quod-2f-1). Public
  domain 1486 incunabulum; HAB digitization published under free non-commercial
  academic use terms (private local eval only; ``publish_image=False``).
- Transcriptions: German Wikisource ``Index:Schwäbische Chronik``
  (``Seite:Thomas Lirer Schwäbische Chronik.djvu/<N>``), all 12 pages
  double-proofread ``pagequality level="4"`` human diplomatic transcriptions
  (CC BY-SA 4.0) keyed 1:1 to HAB Wolfenbüttel ``153-4-quod-2f-1``.

GT policy (Tier 2 reference, external-human-unreviewed):
- Normalized-diplomatic Early New High German transcription per ``de.wikisource``
  ``level="4"`` conventions: original 1486 orthography, dialectal forms,
  ``v/u`` and ``y/i`` usage, Roman numerals (``xij.``, ``xlij.``, ``xxj.``),
  and period clause punctuation are preserved. Long-s (``ſ``) is standardized
  to ``s``, nasal macrons/abbreviations (``vn̄``, ``d̄``, ``irē``) are expanded
  to full letters, and superscript ``u^o`` is encoded as ``uͦ`` (``u`` + U+0366)
  and NFC normalized.
- Visual pixel checks against HAB Wolfenbüttel ``max/<NNNNN>.jpg`` scans
  confirmed exact 1:1 page/folio alignment (``folio = (hab_num - 1) // 2``,
  odd=r, even=v) and applied three verified micro-corrections:
    1. p055 (f. 27r, line 7): Wikisource typo ``bru<sup>p</sup>ders`` -> ``bruͦders``.
    2. p065 (f. 32r, line 1): Wikisource ``Graff Clemens`` -> printed
       ``Graff Cemens`` (omitted ``l`` in the 1486 setting).
    3. p065 (f. 32r, line 23): Wikisource ``bru<sup>e</sup>dern`` -> ``bruͦdern``
       (superscript ``o``, not ``e``).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata
from PIL import Image

STRATUM = "N371"
SOURCE = "de-lirer-schwaebische-chronik-1486"
WORK_URL = "https://diglib.hab.de/wdb.php?dir=inkunabeln/153-4-quod-2f-1"
WS_INDEX_URL = "https://de.wikisource.org/wiki/Index:Schw%C3%A4bische_Chronik"
LICENCE = (
    "Images: Herzog August Bibliothek Wolfenbüttel 153.4 Quod. 2° (1) "
    "(http://diglib.hab.de/?link=012, private local eval only, publish_image=false); "
    "Transcription: German Wikisource pagequality level=4 (CC BY-SA 4.0)."
)

# (hab_num, folio_label, topic)
PAGES = [
    (22, "10v", "Founding of Hego/Hohentwiel, Cleopha, and Wartaw (rubricated I initial)"),
    (37, "18r", "Dialogue of the old councillor and siege episode"),
    (45, "22r", "Lord of Heiligenberg, Wullensteten, and Dillingen (sig. d j, rubricated D)"),
    (51, "25r", "Royal assembly at Heilbronn and noble lineage"),
    (55, "27r", "Bodman, Megkingen, Bregenz, and Duke Walthaser of Swabia"),
    (65, "32r", "Count of Hochenberg, relic at Heiligenberg, and Landau (rubricated N)"),
    (66, "32v", "Laying of the foundation stone and pilgrimage across the sea"),
    (67, "33r", "Veit of Bernegk, marriages of the counts of Montfort and Bregenz"),
    (71, "35r", "Counts of Helffenstain at Westersteten and Ravensburg"),
    (73, "36r", "Roman campaign of Julius Caesar and Swabian allies (sig. f ij)"),
    (75, "37r", "Caesar's ten-year absence and return to Rome"),
    (77, "38r", "Count of Montfort at the court of the Great Khan of Cathay (rubricated I)"),
]

# Visually verified micro-corrections against HAB Wolfenbüttel max/ scans.
PAGE_FIXES = {
    55: [("bru<sup>p</sup>ders", "bru\u0366ders")],
    65: [
        ("Graff Clemens", "Graff Cemens"),
        ("bru<sup>e</sup>dern", "bru\u0366dern"),
    ],
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_ws_text(raw_wikitext: str, hab_num: int) -> str:
    m = re.search(r"<section begin=text\s*/>(.*?)<section end=text\s*/>", raw_wikitext, re.S)
    body = m.group(1) if m else raw_wikitext
    # Verify no unexpected tags remain.
    if "<ref" in body or "{{" in body or "[[" in body:
        raise ValueError(f"Unexpected markup on p{hab_num:03d}")
    for old, new in PAGE_FIXES.get(hab_num, []):
        if old not in body:
            raise ValueError(f"Expected substring {old!r} not found on p{hab_num:03d}")
        body = body.replace(old, new, 1)
    # Encode superscript o/e as combining Latin small letter above (U+0366 / U+0364).
    body = body.replace("<sup>o</sup>", "\u0366").replace("<sup>e</sup>", "\u0364")
    if "<sup>" in body or "</sup>" in body:
        raise ValueError(f"Unhandled <sup> tag remaining on p{hab_num:03d}")
    # Collapse paragraph/line whitespace cleanly.
    s = re.sub(r"\s+", " ", body).strip()
    return unicodedata.normalize("NFC", s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path("/tmp/lirer_probe"),
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/de-type-incunabula-15c/stage-N371"),
    )
    ap.add_argument("--max-edge", type=int, default=2048)
    args = ap.parse_args()

    ws_path = args.cache / "ws_candidates.json"
    if not ws_path.is_file():
        raise FileNotFoundError(f"Missing {ws_path}")
    ws_data = json.loads(ws_path.read_text(encoding="utf-8"))

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for hab_num, folio, topic in PAGES:
        src_img = args.cache / "pages" / f"hab_{hab_num:05d}.jpg"
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing {src_img}")
        raw_ws = ws_data[str(hab_num)]
        gt_text = extract_ws_text(raw_ws, hab_num)

        page_id = f"f{folio}_p{hab_num:03d}"
        img_name = f"{SOURCE}__{page_id}.jpg"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        with Image.open(src_img) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if max(w, h) > args.max_edge:
                scale = args.max_edge / max(w, h)
                rgb = rgb.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
            rgb.save(img_out, format="JPEG", quality=90, optimize=True)
            width, height = rgb.size

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text)
        total_chars += chars

        img_url = f"https://diglib.hab.de/inkunabeln/153-4-quod-2f-1/max/{hab_num:05d}.jpg"
        ws_url = f"https://de.wikisource.org/wiki/Seite:Thomas_Lirer_Schw%C3%A4bische_Chronik.djvu/{hab_num}"

        rows.append(
            {
                "collection": (
                    "Herzog August Bibliothek Wolfenbüttel (153.4 Quod. 2° (1), PPN 470371943); "
                    "transcription via German Wikisource pagequality level=4 (CC BY-SA 4.0)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Normalized-diplomatic Early New High German transcription from de.wikisource "
                    "double-proofread level=4 edition. Original 1486 spelling, v/u and y/i usage, "
                    "Roman numerals, and period punctuation preserved; long-s (ſ) standardized to s; "
                    "nasal macrons/abbreviations expanded; superscript u^o encoded as uͦ (u+U+0366); "
                    "NFC normalized. Three pixel-verified micro-fixes applied (p055: bru^p->bruͦ; "
                    "p065: Clemens->Cemens, bru^e->bruͦ)."
                ),
                "doc_type": "print",
                "document_date": "1486",
                "edition_url": WORK_URL,
                "era": "15c German incunabula (1486, Konrad Dinckmut Ulm Schwabacher/Bastarda type)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": WORK_URL,
                "kind": f"15c German vernacular incunable — Schwäbische Chronik, f. {folio} ({topic})",
                "language": "German",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Ulm",
                "publication_country": "Germany",
                "publish_image": False,
                "reference_url": ws_url,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"f. {folio} (HAB 153-4-quod-2f-1 img {hab_num:05d}, de.ws djvu/{hab_num})",
                "source_work": "Schwäbische Chronik (Thomas Lirer, Ulm: Konrad Dinckmut, 1486, GW M18548)",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": 1,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:10s} | {width}x{height} | {chars:4d} chars | {gt_text[:52]}")

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
