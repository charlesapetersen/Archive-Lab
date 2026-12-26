#!/usr/bin/env python3
"""Deterministic builder for N429 — BSB Clm 4460 Frankish Capitularies (11th c., South Germany).

Extracts 10 clean, undamaged, non-scriptural 11th-century Romanesque/late-Caroline
Latin monastic bookhand manuscript pages (24r, 24v, 92r [lower 9-line block],
92v, 93r, 93v, 94r, 94v, 95r, 95v) from:
  - Facsimile scans: München, Bayerische Staatsbibliothek, Clm 4460
    (IIIF manifest bsb00090297, full/full/0/default.jpg, Public Domain Mark 1.0).
  - Diplomatic-interpretative TEI P5 XML edition:
    Karl Ubl, Britta Mischke, Tobias Jansen, Sören Kaschke (eds.),
    "Capitularia. Edition der fränkischen Herrschererlasse" —
    München, Bayerische Staatsbibliothek, Lat. 4460 (muenchen-bsb-lat-4460.xml,
    CC BY-SA 4.0, https://capitularia.uni-koeln.de/en/mss/muenchen-bsb-lat-4460/).

Ground-truth convention per page (witness-faithful, expanded abbreviations):
  - <choice><abbr>/<expan>: keeps <expan> (clean standard Latin Unicode without
    PUA abbreviation glyphs; matches N313 convention).
  - <expan> outside <choice>: kept as text.
  - <choice><orig>/<reg>: keeps <orig> (authentic 11th-c. orthography).
  - <choice><sic>/<corr>: keeps <sic> (what is written on the parchment).
  - <subst>/<del>/<add>: skips <del>, keeps scribal <add>.
  - <note type="editorial">, <metamark>, <gap>: omitted (not parchment body text).
  - <mod>/<hi>/<seg>/<rs>/<date>: recurses into text content.
  - On f. 24r, the right-margin <add> contains two clipped/unreadable edge tokens
    marked <gap unit="chars">; the main 24-line text block is 100% intact.
  - On f. 92r, only the bottom capitulary block is transcribed in Capitularia XML,
    so the JPEG is deterministically cropped to lines 16–24 (y=0.580..0.900) and
    GT starts cleanly at "quę aliqui ex missis ad nostram noticiam detulerunt ."
    (zero untranscribed body lines on the crop).
  - Physical line breaks (<lb/>) preserved as newlines; <lb break="no"/> joins
    hyphenless end-of-line word splits with a newline (matching parchment lineation);
    NFC-normalized; 0 PUA glyphs asserted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

STRATUM = "N429"
SOURCE_KEY = "bsb-clm-4460"
TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_URL = "https://capitularia.uni-koeln.de/cap/publ/mss/muenchen-bsb-lat-4460.xml"
BSB_ID = "bsb00090297"
BSB_MANIFEST_URL = f"https://api.digitale-sammlungen.de/iiif/presentation/v2/{BSB_ID}/manifest"
CONVENTION = (
    "Witness-faithful expanded-abbreviation diplomatic transcription from Capitularia TEI P5 XML "
    "(choice keeps expan/orig/sic; subst skips del and keeps scribal add; notes/metamarks/gaps dropped; "
    "f.24r clipped right-margin add with gap dropped; f.92r cropped to lines 16–24 matching XML; "
    "physical line breaks preserved; NFC; 0 PUA)."
)

# Folio label -> BSB IIIF image sequence number (verified against manifest)
SELECTED_PAGES: list[tuple[str, str, dict | None]] = [
    ("24r", "0051", None),
    ("24v", "0052", None),
    ("92r", "0187", {"crop_box_frac": (0.0, 0.580, 1.0, 0.900), "start_after": "quę aliqui ex missis"}),
    ("92v", "0188", None),
    ("93r", "0189", None),
    ("93v", "0190", None),
    ("94r", "0191", None),
    ("94v", "0192", None),
    ("95r", "0193", None),
    ("95v", "0194", None),
]

DEFAULT_RAW_DIR = Path(os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/w52-clm4460/raw"))
DEFAULT_OUT_DIR = Path(os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/w52-clm4460/stage"))

SKIP_TAGS = {"note", "metamark", "gap", "del", "abbr", "reg", "corr", "fw"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


class CapitulariaTEIExtractor:
    """Walks TEI <body>, splitting on <cb n='...'> and preserving <lb/> lines."""

    def __init__(self) -> None:
        self.pages: dict[str, list[str]] = {}
        self.cur_page: str | None = None
        self.cur_line: list[str] = []
        self.cur_lines: list[str] = []

    def _flush_line(self) -> None:
        if self.cur_page is None:
            self.cur_line = []
            return
        line = "".join(self.cur_line)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            self.cur_lines.append(line)
        self.cur_line = []

    def _start_page(self, label: str) -> None:
        self._flush_line()
        if self.cur_page is not None:
            self.pages[self.cur_page] = self.cur_lines
        self.cur_page = label
        self.cur_lines = []

    def _append_text(self, s: str | None) -> None:
        if s and self.cur_page is not None:
            self.cur_line.append(s)

    def walk(self, elem: ET.Element, in_choice: bool = False) -> None:
        tag = local_name(elem.tag)

        if tag == "cb":
            n = elem.attrib.get("n")
            if n:
                self._start_page(n.strip())
            self._append_text(elem.tail)
            return

        if tag == "lb":
            self._flush_line()
            self._append_text(elem.tail)
            return

        if tag == "ab":
            # New paragraph/section block begins on its own line if previous text exists
            if self.cur_line:
                self._flush_line()
            self._append_text(elem.text)
            for child in elem:
                self.walk(child, in_choice=in_choice)
            self._flush_line()
            self._append_text(elem.tail)
            return

        if tag in SKIP_TAGS:
            # Skip element text/children, keep tail
            self._append_text(elem.tail)
            return

        if tag == "add":
            # On f.24r, the right-margin clipped addition contains <gap> elements;
            # skip any marginal <add> containing a <gap> so GT has zero partial edge tokens.
            has_gap = any(local_name(c.tag) == "gap" for c in elem.iter())
            if has_gap:
                self._append_text(elem.tail)
                return

        if tag in ("choice", "subst"):
            # Pretty-printed XML puts indentation whitespace between <abbr>/<expan>
            # and <del>/<add>; drop pure-whitespace text inside these wrapper tags so
            # inline corrections (e.g. conpell<subst><del>end</del><add>andvs</add></subst>)
            # never acquire spurious intra-word spaces.
            if elem.text and elem.text.strip():
                self._append_text(elem.text)
            for child in elem:
                saved_tail = child.tail
                if saved_tail is not None and not saved_tail.strip():
                    child.tail = None
                self.walk(child, in_choice=True)
                child.tail = saved_tail
            self._append_text(elem.tail)
            return

        self._append_text(elem.text)
        for child in elem:
            self.walk(child, in_choice=in_choice)
        self._append_text(elem.tail)

    def extract(self, xml_path: Path) -> dict[str, list[str]]:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        body = root.find(f".//{{{TEI_NS}}}body")
        if body is None:
            raise RuntimeError(f"No TEI <body> found in {xml_path}")
        self.walk(body)
        self._flush_line()
        if self.cur_page is not None:
            self.pages[self.cur_page] = self.cur_lines
        return self.pages


def build(raw_dir: Path, out_dir: Path) -> None:
    xml_path = raw_dir / "muenchen-bsb-lat-4460.xml"
    if not xml_path.exists():
        raise FileNotFoundError(f"Missing TEI XML: {xml_path}")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    extractor = CapitulariaTEIExtractor()
    all_pages = extractor.extract(xml_path)
    xml_sha = sha256_file(xml_path)

    manifest_rows = []
    total_chars = 0
    total_lines = 0

    for idx, (folio, seq, opts) in enumerate(SELECTED_PAGES, 1):
        lines = all_pages.get(folio)
        if not lines:
            raise RuntimeError(f"No lines extracted for folio {folio}")

        if opts and "start_after" in opts:
            needle = opts["start_after"].lower()
            found_idx = None
            for li, line in enumerate(lines):
                if needle in line.lower():
                    found_idx = li
                    break
            if found_idx is None:
                def strip_acc(s: str) -> str:
                    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()
                needle_plain = strip_acc(needle)
                for li, line in enumerate(lines):
                    if needle_plain in strip_acc(line):
                        found_idx = li
                        break
            if found_idx is None:
                raise RuntimeError(f"Could not find start_after={needle!r} in folio {folio}: {lines[:5]}")
            lines = lines[found_idx:]
            pos = lines[0].lower().find(needle)
            if pos > 0:
                lines[0] = lines[0][pos:].strip()

        text = unicodedata.normalize("NFC", "\n".join(lines).strip()) + "\n"
        pua = [hex(ord(ch)) for ch in text if 0xE000 <= ord(ch) <= 0xF8FF or ord(ch) >= 0xF0000]
        if pua:
            raise RuntimeError(f"PUA chars found in folio {folio}: {pua}")

        src_img = raw_dir / f"{BSB_ID}_{folio}.jpg"
        if not src_img.exists():
            raise FileNotFoundError(src_img)

        pid = f"f{folio}"
        img_name = f"{SOURCE_KEY}__{pid}.jpg"
        txt_name = f"{SOURCE_KEY}__{pid}.txt"
        dst_img = pages_dir / img_name
        gt_path = pages_dir / txt_name

        if opts and "crop_box_frac" in opts:
            fx0, fy0, fx1, fy1 = opts["crop_box_frac"]
            with Image.open(src_img) as im:
                w, h = im.size
                box = (int(w * fx0), int(h * fy0), int(w * fx1), int(h * fy1))
                im.crop(box).save(dst_img, quality=92)
        else:
            shutil.copy2(src_img, dst_img)

        with Image.open(dst_img) as im:
            iw, ih = im.size

        truth_bytes = text.encode("utf-8")
        gt_path.write_bytes(truth_bytes)

        out_lines = text.splitlines()
        total_chars += len(text)
        total_lines += len(out_lines)
        iiif_url = f"https://api.digitale-sammlungen.de/iiif/image/v2/{BSB_ID}_{seq}/full/full/0/default.jpg"
        manifest_rows.append({
            "collection": "Bayerische Staatsbibliothek Clm 4460 / Capitularia (University of Cologne / CCeH)",
            "contamination": "Public IIIF scan on BSB Munich and TEI P5 XML on capitularia.uni-koeln.de. Pinned CHURRO-DS overlap audit required before freeze.",
            "convention": CONVENTION,
            "data_source": "Frankish Capitularies — München, BSB, Clm 4460 (11th c., South Germany). Extracted deterministically by n429_la_clm4460_romanesque.py from Capitularia TEI P5 XML.",
            "document_date": "1000-1099",
            "document_type": "manuscript",
            "era": "11th c. Romanesque / late Caroline monastic bookhand",
            "era_bucket": "1000_1499",
            "height": ih,
            "image": f"pages/{img_name}",
            "image_sha256": sha256_file(dst_img),
            "image_url": iiif_url,
            "item_url": f"https://www.digitale-sammlungen.de/view/{BSB_ID}",
            "kind": "11th c. single-column Latin monastic legal manuscript (Frankish Capitularies)",
            "language": "Latin",
            "licence": "Images: Public Domain Mark 1.0 (BSB); GT: CC BY-SA 4.0 (Capitularia / CCeH)",
            "licence_permits_images": True,
            "page_id": pid,
            "publication_country": "Germany",
            "publish_image": False,
            "reference_url": "https://capitularia.uni-koeln.de/en/mss/muenchen-bsb-lat-4460/",
            "script": "Latn",
            "source": SOURCE_KEY,
            "source_page": idx,
            "source_reference": f"BSB Clm 4460, f.{folio} (IIIF {BSB_ID}_{seq})",
            "source_tei_xml_sha256": xml_sha,
            "stratum": STRATUM,
            "truth": f"pages/{txt_name}",
            "truth_chars": len(text),
            "truth_lines": len(out_lines),
            "truth_sha256": hashlib.sha256(truth_bytes).hexdigest(),
            "width": iw,
        })
        print(f"{STRATUM}_p{idx:02d} ({SOURCE_KEY}__{pid}): {iw}x{ih}px, {len(text):4d} chars, {len(out_lines):2d} lines")

    manifest_path = out_dir / "manifest.jsonl"
    pairs_path = out_dir / "source-pairs.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for row in manifest_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    shutil.copy2(manifest_path, pairs_path)
    print(f"DONE: {len(manifest_rows)} pages, {total_chars:,} chars, {total_lines} lines -> {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    build(args.raw_dir, args.out_dir)


if __name__ == "__main__":
    main()
