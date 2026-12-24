#!/usr/bin/env python3
"""Stage N221: 25 pages of the East Syriac Story and Proverbs of Ahiqar,
Berlin, Staatsbibliothek, Sachau 336 (Tellkepe, 1883, scribe Francis Miri).

Truth is the Goettingen Ahiqar project's TEI transcription (editor Simon Birol,
TextGrid 3r671.5, CC BY-SA 4.0), extracted by the fixed rules below; nothing is
authored, checked or corrected by an LLM or against the scans.

Selection: every third page from fol. 18r to fol. 55r. Fol. 17v (Arabic reader's
note with an illegible span) and fol. 55v (partial closing page) are outside it.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import common as corpus

STRATUM = "N221"
SOURCE = "syc-ahiqar-sachau336-1883"
TEI_SHA256 = "557f726409cd6351508ca9630fe13423aa0f45abd24e6b809a30ddf40351c1b3"
TEI_NS = "{http://www.tei-c.org/ns/1.0}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
EDITION_URL = "https://textgridlab.org/1.0/tgcrud-public/rest/textgrid:3r671.5/data"
ITEM_URL = "https://ahiqar.uni-goettingen.de/"
IMAGE_URL = "https://content.staatsbibliothek-berlin.de/dc/862954495-{:04d}/full/full/0/default.jpg"

# Index 0 is fol. 18r, whose scan is Berlin canvas 39.
INDICES = list(range(0, 75, 3))
FIRST_CANVAS = 39

# Editorial apparatus, not on the page: corrections, expansions, supplied text
# and the biblical-parallel notes. <sic> and <abbr> (the scribe's forms) stay.
DROPPED = {"corr", "expan", "supplied", "note", "bibl"}

LICENCE = (
    "Transcription CC BY-SA 4.0 (Goettingen Ahiqar project, ed. Simon Birol). "
    "Scans Public Domain Mark 1.0 (Staatsbibliothek zu Berlin, PPN862954495). "
    "Sealed extension holdout (publish_image: false)."
)

CONVENTION = (
    "Single-page scan of an 1883 East Syriac paper manuscript, vocalized, one "
    "<ab> per manuscript line. Diplomatic reading: <sic>/<abbr> kept; <corr>, "
    "<expan>, editorial <supplied> and apparatus <note>/<bibl> dropped; "
    "catchwords on their own last line; text struck by the editor's <del> inside "
    "a <corr> falls away with the <corr>, other <del> text (on the page) is kept. "
    "A marginal insertion stays inline at the point the edition gives it; folio "
    "numbers are not transcribed. Whitespace collapsed, NFC. Encoding choices of the edition (including "
    "Arabic-block vowel marks and tatweel line fillers) are kept as published."
)

CONTAMINATION = (
    "Non-scriptural wisdom tale with biblical parallels. The work is known in "
    "scholarship; this copy's text was printed in 1917 (Gruenberg, sayings; "
    "scan on archive.org) and 1936 (Guzik, narrative), and the Goettingen TEI is "
    "public on TextGrid, so model exposure cannot be excluded. Known Syriac HTR "
    "sets (Nomos: Alqosh 65; Vienna 2025: SMMJ 36) use other manuscripts."
)


def folio(index: int) -> str:
    return f"{18 + index // 2}{'r' if index % 2 == 0 else 'v'}"


def extract_pages(tei_path: Path) -> dict[str, str]:
    """Return {folio: text} for the transcription <text>, split at <pb>."""
    root = ET.parse(tei_path).getroot()
    bodies = [t for t in root.iter(TEI_NS + "text") if t.get("type") == "transcription"]
    if len(bodies) != 1:
        raise SystemExit(f"expected one transcription <text>, found {len(bodies)}")

    pages: dict[str, list[str]] = {}
    current: list[str] | None = None

    def emit(s: str | None) -> None:
        if s and current is not None:
            current.append(re.sub(r"\s+", " ", s))

    def brk() -> None:
        if current is not None:
            current.append("\n")

    def walk(el: ET.Element) -> None:
        nonlocal current
        tag = el.tag.removeprefix(TEI_NS)
        if tag == "pb":
            current = pages.setdefault(el.get("n", ""), [])
            return
        if tag in DROPPED:
            return
        if tag == "choice":
            # Indentation inside <choice> is markup, not a space on the page.
            kept = [c for c in el if c.tag.removeprefix(TEI_NS) in ("sic", "abbr")]
            for child in kept:
                walk(child)
            return
        block = tag in ("ab", "head", "catchwords")
        if block:
            brk()
        emit(el.text)
        for child in el:
            walk(child)
            emit(child.tail)
        if block:
            brk()

    walk(bodies[0])

    out: dict[str, str] = {}
    for n, parts in pages.items():
        text = unicodedata.normalize("NFC", "".join(parts))
        lines = [re.sub(r" +", " ", ln).strip() for ln in text.split("\n")]
        out[n] = "\n".join(ln for ln in lines if ln) + "\n"
    return out


def stage(tei: Path, images_dir: Path, out_dir: Path, tei_sha256: str) -> list[dict]:
    got = corpus.sha256(tei)
    if got != tei_sha256:
        raise SystemExit(f"TEI SHA-256 mismatch: {got} != {tei_sha256}")
    pages = extract_pages(tei)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for index in INDICES:
        fol = folio(index)
        canvas = FIRST_CANVAS + index
        text = pages[fol]
        src = images_dir / f"f{fol}.jpg"
        pid = f"f{fol}"
        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        shutil.copyfile(src, dst_img)
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_txt.write_text(text, encoding="utf-8")
        with Image.open(dst_img) as im:
            width, height = im.size
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": canvas,
            "source_filename": f"862954495-{canvas:04d}.jpg",
            "collection": "Berlin, Staatsbibliothek zu Berlin, Ms. Sachau 336, fols 17v-55r",
            "language": "Classical Syriac",
            "iso_639_3": "syc",
            "script": "Syrc",
            "era": "1883 East Syriac manuscript copy",
            "era_bucket": "1750_1900",
            "document_date": "1883",
            "publication_city": "Tellkepe",
            "publication_country": "Iraq",
            "kind": "East Syriac vocalized literary manuscript (Story and Proverbs of Ahiqar)",
            "item_url": ITEM_URL,
            "image_url": IMAGE_URL.format(canvas),
            "reference_url": EDITION_URL,
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(text.splitlines()),
            "truth_chars": len(text),
            "image_sha256": corpus.sha256(dst_img),
            "truth_sha256": corpus.sha256(dst_txt),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_lines'] for r in rows)} lines, "
          f"{sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tei", type=Path, required=True)
    parser.add_argument("--images-dir", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--write-fetch-manifest", type=Path, help="Only write the fetch-job image manifest.")
    args = parser.parse_args()
    if args.write_fetch_manifest:
        import json
        files = [{"url": IMAGE_URL.format(FIRST_CANVAS + i), "filename": f"f{folio(i)}.jpg"} for i in INDICES]
        args.write_fetch_manifest.write_text(json.dumps({"files": files}, indent=1), encoding="utf-8")
        return
    stage(args.tei, args.images_dir, args.out, TEI_SHA256)


if __name__ == "__main__":
    main()
