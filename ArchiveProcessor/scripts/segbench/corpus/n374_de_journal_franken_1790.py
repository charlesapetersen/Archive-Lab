#!/usr/bin/env python3
"""Stage N374: Journal von und für Franken, Bd. 1, Heft 4, pp. 477–488 (Nürnberg: Raw, 1790).

Closes Tier 1.a slot ``de-type-18c-journal-almanac`` (18c German Enlightenment
periodicals, Intelligenzblätter & calendars) with 12 clean, single-column
periodical prose pages (Fraktur with mixed Antiqua loanwords and Roman numerals)
from *Journal von und für Franken*, Band 1, Heft 4 (1790), edited by
Johann Caspar Bundschuh and Johann Christian Siebenkees.

Sources:
- Images: Universitätsbibliothek Bielefeld, Record ``2096404_001``
  (URN ``urn:nbn:de:0070-disa-7583677``, master TIFs ``00000515.tif``–``00000526.tif``,
  2900×4100 native, fetched at max-edge 2048 px via UB Bielefeld IIIF Image API
  ``https://ds.ub.uni-bielefeld.de/viewer/api/v1/records/2096404_001/manifest/``).
  Public-domain 1790 periodical (``publish_image=True``; PD-1923 / PD-old).
- Transcriptions: German Wikisource ``Index:Miscellaneen (Journal von und für Franken, Band 1, 4)``
  (``Seite:Miscellaneen (Journal von und für Franken, Band 1, 4).pdf/<1..12>``),
  all 12 pages double-proofread ``pagequality level="4"`` human diplomatic
  transcriptions (CC BY-SA 4.0) keyed 1:1 to pp. 477–488.

GT policy (Tier 2 reference, external-human-unreviewed):
- Normalized-diplomatic 18c German transcription per ``de.wikisource`` ``level="4"``
  conventions: original 1790 orthography (``bey``, ``seyn``, ``daß``, ``Geschäffte``,
  ``ausserordentlich``, ``Miscellaneen``, ``Mayn``, ``Anspach``) and punctuation
  are preserved. Long-s (``ſ``) is standardized to ``s``; umlauts printed with
  superscript ``e`` are normalized to modern NFC umlauts (``ä/ö/ü``); running
  headers, page numbers, signatures (``Hh 3``–``Hh 5``), and catchwords are
  omitted as non-body chrome.
- Visual pixel checks against UB Bielefeld IIIF ``!2048,2048`` scans confirmed
  exact 1:1 page alignment across all 12 pages and applied three verified fixes:
    1. p477 (img 00000515): Prepended the 10-line closing block of the preceding
       Bamberg decree (*Industrieschul-Anstalten*), which appears in the upper half
       of the printed page above ``VIII. Miscellaneen.`` but is outside the
       Wikisource section scope.
    2. p483 (img 00000521, misprinted ``481``): Replaced Wikisource annotation
       ``{{an|?????}}`` with ``.`` to match the blank/dotted redaction printed on
       the page.
    3. p483 (img 00000521, line 14): Fixed Wikisource typo ``mancher seiner
       nichtswürdigen Enkel`` -> printed ``manche seiner nichtswürdigen Enkel``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata
from PIL import Image

STRATUM = "N374"
SOURCE = "de-journal-franken-1790"
WORK_URL = "https://ds.ub.uni-bielefeld.de/viewer/api/v1/records/2096404_001/manifest/"
WS_INDEX_URL = "https://de.wikisource.org/wiki/Index:Miscellaneen_(Journal_von_und_f%C3%BCr_Franken,_Band_1,_4)"
LICENCE = (
    "Images: UB Bielefeld 2096404_001 (1790 public-domain periodical, IIIF; "
    "private local eval only, publish_image=false); "
    "Transcription: German Wikisource pagequality level=4 (CC BY-SA 4.0)."
)

# (ws_page_num, printed_page_num, iiif_img_num, topic)
PAGES = [
    (1, 477, 515, "Closing of Bamberg Industrieschul-Anstalten decree (14 June 1790) & VIII. Miscellaneen 1"),
    (2, 478, 516, "Miscellaneen 1: Biographical sketch of Samuel Wolf of Oettingen/Niederwerrn"),
    (3, 479, 517, "Miscellaneen 1: Trade in Schweinfurt and Bildhausen monastery commission"),
    (4, 480, 518, "Miscellaneen 1: Bildhausen, Würzburg, Bayreuth and Ansbach connections"),
    (5, 481, 519, "Miscellaneen 1: Hildburghausen mint and Kammerjoll-Zeichen dispute"),
    (6, 482, 520, "Miscellaneen 1: Reichshofrath trial and move from Niederwerrn to Heidingsfeld"),
    (7, 483, 521, "Miscellaneen 1 (header misprinted 481): Family, charity, and Niederwerrn departure"),
    (8, 484, 522, "Miscellaneen 1 end, 2 (ministers Seckendorf & Gemmingen), 3 (Ansbach ABC-Buch)"),
    (9, 485, 523, "Miscellaneen 3 end & 4 (Schweinfurt inquiry on Kirchenbuße)"),
    (10, 486, 524, "Miscellaneen 4: Legal history and reform debate on Kirchenbuße"),
    (11, 487, 525, "Miscellaneen 4: Analysis of republican constitution and factual timeline"),
    (12, 488, 526, "Miscellaneen 4 end & IX. Anfragen (items 7–11 on Franconian history)"),
]

P477_PREFIX = (
    "nicht nur um den Eifer und die Thätigkeit der geistlichen und weltlichen "
    "Vorsteher näher kennen zu lernen, sondern auch um den nöthigen Bedacht zu "
    "nehmen: wie die unvermöglichsten Gemeinden, besonders in den ersteren "
    "Jahren dieser Industrial-Anstalten zu unterstützen seyn mögten. Gegeben "
    "Bamberg den 14ten Juny 1790. Franz Ludwig, B. u. F. zu B. u. W. Hz. zu "
    "Fr. 2c. (L. S.) "
)


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_ws_text(raw_wikitext: str, ws_num: int) -> str:
    body = re.sub(r"^<noinclude>.*?</noinclude>", "", raw_wikitext, flags=re.S)
    body = re.sub(r"<noinclude>.*?</noinclude>$", "", body, flags=re.S)

    # Remove section markers and anchor templates.
    body = re.sub(r"<section\s+(?:begin|end)=[^/>]+/>", "", body)
    body = re.sub(r"\{\{Anker\|[^}]*\}\}", "", body)
    body = body.replace("{{line}}", " ").replace("{{PRZU}}", " ")

    # Pixel-verified fix on p483: printed page has a blank dot for redacted city name.
    if ws_num == 7:
        body = body.replace("{{an|?????}}", ".")
        if "mancher seiner nichtswürdigen Enkel" in body:
            body = body.replace(
                "mancher seiner nichtswürdigen Enkel",
                "manche seiner nichtswürdigen Enkel",
                1,
            )
        else:
            raise ValueError("Expected typo substring not found on ws_num=7 (p483)")

    # Unwrap centering/sizing templates.
    body = re.sub(r"\{\{LineCenterSize\|1\|7\|\.\}\}", " ", body)
    body = re.sub(r"\{\{LineCenterSize\|[^|]*\|[^|]*\|([^}]*)\}\}", r" \1 ", body)
    body = re.sub(r"\{\{center\|([^}]*)\}\}", r" \1 ", body)

    # Strip inline HTML/wikitext formatting.
    body = body.replace("<tt>", "").replace("</tt>", "")
    body = body.replace("'''", "").replace("''", "")
    body = body.replace("&nbsp;", " ")

    # Assert no leftover markup.
    for tok in ("{{", "}}", "[[", "]]", "<", ">"):
        if tok in body:
            raise ValueError(f"Leftover markup {tok!r} on ws_num={ws_num}: {body[:200]}")

    s = re.sub(r"\s+", " ", body).strip()

    # Restore exact printed page boundaries for 5 cross-page hyphenated splits
    # (Wikisource rejoins these onto the preceding page for continuous reading).
    boundary_end = {
        2: ("Schweinfurt,", "Schwein"),
        3: ("Umstände", "Um"),
        6: ("seiner", "sei"),
        8: ("Schulmeistern", "Schulmeis"),
        11: ("hinter", "hin"),
    }
    boundary_start = {
        3: "furt, ",
        4: "stände ",
        7: "ner ",
        9: "stern ",
        12: "ter ",
    }
    if ws_num in boundary_end:
        old_end, new_end = boundary_end[ws_num]
        if not s.endswith(old_end):
            raise ValueError(f"Expected ending {old_end!r} on ws_num={ws_num}, got {s[-30:]!r}")
        s = s[: -len(old_end)] + new_end
    if ws_num in boundary_start:
        s = boundary_start[ws_num] + s
    if ws_num == 1:
        s = P477_PREFIX + s

    return unicodedata.normalize("NFC", s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path(
            "/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/de-type-18c-journal-almanac/cache"
        ),
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path(
            "/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/de-type-18c-journal-almanac/stage-N374"
        ),
    )
    ap.add_argument("--max-edge", type=int, default=2048)
    args = ap.parse_args()

    ws_path = args.cache / "ws_pages.json"
    if not ws_path.is_file():
        raise FileNotFoundError(f"Missing {ws_path}")
    ws_data = json.loads(ws_path.read_text(encoding="utf-8"))

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for ws_num, pp, img_num, topic in PAGES:
        src_img = args.cache / "iiif" / f"p{pp}_{img_num:08d}.jpg"
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing {src_img}")
        gt_text = extract_ws_text(ws_data[str(ws_num)], ws_num)

        page_id = f"p{pp:03d}"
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

        img_url = (
            f"https://ds.ub.uni-bielefeld.de/viewer/api/v1/records/2096404_001/"
            f"files/images/{img_num:08d}.tif/full/!2048,2048/0/default.jpg"
        )
        ws_url = (
            "https://de.wikisource.org/wiki/Seite:Miscellaneen_"
            f"(Journal_von_und_f%C3%BCr_Franken,_Band_1,_4).pdf/{ws_num}"
        )

        rows.append(
            {
                "collection": (
                    "Universitätsbibliothek Bielefeld (2096404_001, "
                    "urn:nbn:de:0070-disa-7583677); transcription via German Wikisource "
                    "pagequality level=4 (CC BY-SA 4.0)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Normalized-diplomatic 18c German transcription from de.wikisource "
                    "double-proofread level=4 edition. Original 1790 spelling, punctuation, "
                    "and mixed Fraktur/Antiqua orthography preserved; long-s (ſ) standardized "
                    "to s; umlauts normalized to NFC; running headers, page numbers, "
                    "signatures (Hh 3–Hh 5), and catchwords omitted as non-body chrome. "
                    "Five cross-page hyphenated word splits restored to exact printed page "
                    "boundaries (p478/479, p479/480, p482/483, p484/485, p487/488). "
                    "Pixel-verified fixes applied: p477 prepended closing block of Bamberg "
                    "Industrieschul-Anstalten decree; p483 replaced {{an|?????}} with '.' "
                    "and corrected typo 'mancher' -> 'manche'."
                ),
                "doc_type": "print",
                "document_date": "1790",
                "edition_url": WORK_URL,
                "era": "18c German Enlightenment periodical (1790, Nürnberg: Raw, Fraktur with Antiqua loanwords)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": WORK_URL,
                "kind": f"18c German Enlightenment periodical — Journal von und für Franken Bd. 1, H. 4, p. {pp} ({topic})",
                "language": "German",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Nürnberg",
                "publication_country": "Germany",
                "publish_image": False,
                "reference_url": ws_url,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"p. {pp} (UB Bielefeld 2096404_001 img {img_num:08d}, de.ws pdf/{ws_num})",
                "source_work": "Journal von und für Franken, Band 1, Heft 4 (ed. J. K. Bundschuh & J. C. Siebenkees, Nürnberg: Raw, 1790)",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": 1,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:6s} | {width}x{height} | {chars:4d} chars | {gt_text[:52]}")

    pairs_path = args.out / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
