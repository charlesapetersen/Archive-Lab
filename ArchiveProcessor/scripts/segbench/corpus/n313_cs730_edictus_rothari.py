#!/usr/bin/env python3
"""Deterministic builder for N313 — Edictum Rothari (Cod. Sang. 730, CLA VII 949, c. 670–700 CE).

Extracts 12 clean, undamaged, non-scriptural 7th-century Roman uncial parchment
manuscript pages (pp. 4, 12, 18, 19, 20, 23, 29, 31, 32, 34, 38, 59) from:
  - Facsimile scans: e-codices St. Gallen, Stiftsbibliothek, Cod. Sang. 730
    (IIIF manifest csg-0730, full/1800,/0/default.jpg, Public Domain Mark 1.0).
  - Diplomatic-interpretative TEI/XML edition:
    Marina Buzzoni & Roberto Rosselli Del Turco (eds.),
    "Edizione diplomatico-interpretativa con facsimile digitale dell'Edictum Rothari,
    St. Gallen, Stiftsbibliothek, Cod. Sang. 730", Edizioni Ca' Foscari, 2026
    (DOI 10.30687/979-12-5742-051-2/001; tei.zip -> CS730_ER_diplomatic.xml,
    Public Domain Mark 1.0).

Ground-truth convention per page (witness-faithful, expanded abbreviations):
  - <choice><abbr>/<expan>: keeps <expan> (clean standard Latin Unicode without
    combining/PUA abbreviation glyphs such as #pbardes, #amacr, #emacr, #umacr).
  - <choice><orig>/<reg>: keeps <orig> (exact 7th-c. orthography: haldius,
    mercides, medeci, alequis, ficerit, etc.).
  - <choice><sic>/<corr>: keeps <sic> (what is written on the parchment).
  - <subst>/<del>/<add>: skips <del>, keeps scribal <add>; skips later-hand
    marginal chapter numbers (<add hand="unknown">) and later page numbers (<fw>).
  - <c corresp="#v">u</c> and decorated initials (<hi rend="decorated">) kept.
  - Physical line breaks (<lb/>) preserved as newlines; per-line whitespace
    collapsed; empty lines dropped; NFC-normalized; 0 PUA glyphs asserted.
  - Kept at Tier 1 (external-human-verified scholarly edition, PRIN 2022 PNRR).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

SCRATCH_SRC = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/w52-la-uncial-sang730"
XML_PATH = SCRATCH_SRC / "tei/unzipped/CS730_ER_diplomatic.xml"
IMG_SRC_DIR = SCRATCH_SRC / "images/named"
TEI_ZIP_PATH = SCRATCH_SRC / "tei/tei.zip"

PACK_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-cs730-edictus-rothari/pack/N313"

# 12 visually inspected Roman uncial pages (0 damage/gap/supplied on-page).
# p. 47 rejected due to severe blue reagent destruction; p. 63/66/67/71 skipped for heavier tint;
# p. 16/21 skipped due to cut/repaired bottoms; p. 33 skipped due to fading.
SELECTED_PAGES: list[str] = [
    "04", "12", "18", "19", "20", "23", "29", "31", "32", "34", "38", "59",
]

# Known inline <g ref="#..."> mappings inside non-abbr content
GLYPH_MAP: dict[str, str] = {
    "#aelig": "æ",
    "#oelig": "œ",
    "#ntlig": "nt",
    "#urlig": "ur",
    "#nslig": "ns",
    "#etlig": "et",
    "#stlig": "st",
    "#ctlig": "ct",
    "#amacr": "ā",
    "#emacr": "ē",
    "#imacr": "ī",
    "#omacr": "ō",
    "#umacr": "ū",
    "#ymacr": "ȳ",
    "#atilde": "ã",
    "#etilde": "ẽ",
    "#utilde": "ũ",
    "#ucap": "U",
    "#vcap": "V",
    "#u": "u",
    "#v": "v",
    "#punct": ".",
    "#punctelev": "‧",
    "#interpunct": "·",
}

SPACE_BEFORE_TAGS = {"w", "label", "num", "term", "gloss"}


def local_name(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class TEIExtractor:
    def __init__(self) -> None:
        self.pages: dict[str, list[str]] = {}
        self.cur_page: str | None = None
        self.cur_line: list[str] = []
        self.unhandled_glyphs: set[str] = set()
        self.word_open_across_lb = False

    def _flush_line(self) -> None:
        if self.cur_page is not None:
            text = "".join(self.cur_line)
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                self.pages[self.cur_page].append(text)
        self.cur_line = []

    def _emit(self, s: str | None) -> None:
        if s and self.cur_page is not None:
            self.cur_line.append(s)

    def walk(self, el: ET.Element, in_word: bool = False) -> None:
        tag = local_name(el.tag)

        # Page break switches active page
        if tag == "pb":
            self._flush_line()
            n = el.attrib.get("n", "")
            self.cur_page = n
            self.pages.setdefault(n, [])
            return

        # Physical line break starts a new line (even inside <w>)
        if tag == "lb":
            self._flush_line()
            self.word_open_across_lb = in_word
            return

        # Skip later-hand folio numbers, later-hand marginal numbers, deletions, and gaps
        if tag in ("fw", "del", "gap", "space"):
            return
        if tag == "add" and el.attrib.get("hand") == "unknown":
            return

        # Choice: prefer expan > orig > sic
        if tag == "choice":
            children = {local_name(c.tag): c for c in el}
            if "expan" in children:
                self.walk(children["expan"], in_word=in_word)
            elif "orig" in children:
                self.walk(children["orig"], in_word=in_word)
            elif "sic" in children:
                self.walk(children["sic"], in_word=in_word)
            else:
                for c in el:
                    self.walk(c, in_word=in_word)
            return

        # Glyph reference
        if tag == "g":
            ref = el.attrib.get("ref", "")
            if self.cur_page in SELECTED_PAGES:
                if ref in GLYPH_MAP:
                    self._emit(GLYPH_MAP[ref])
                elif el.text:
                    self._emit(el.text)
                else:
                    self.unhandled_glyphs.add(ref)
            return

        # Add word separator before standalone <w> / <label> when not already inside a word
        add_space = (tag in ("w", "label")) and (not in_word) and bool(self.cur_line)
        if add_space and not self.cur_line[-1].endswith(" "):
            self._emit(" ")

        next_in_word = in_word or (tag == "w")

        # Element text
        if el.text:
            self._emit(el.text)

        # Recurse into children + tails
        for child in el:
            self.walk(child, in_word=next_in_word)
            if child.tail:
                self._emit(child.tail)

    def extract(self, xml_path: Path) -> dict[str, list[str]]:
        tree = ET.parse(str(xml_path))
        root = tree.getroot()
        ns = {"t": "http://www.tei-c.org/ns/1.0"}
        body = root.find("t:text/t:body", ns)
        assert body is not None, "Missing <text><body>"
        self.walk(body)
        self._flush_line()
        return self.pages


def main() -> None:
    out_img_dir = PACK_DIR / "images"
    out_gt_dir = PACK_DIR / "gt"
    out_img_dir.mkdir(parents=True, exist_ok=True)
    out_gt_dir.mkdir(parents=True, exist_ok=True)

    extractor = TEIExtractor()
    all_pages = extractor.extract(XML_PATH)
    if extractor.unhandled_glyphs:
        raise RuntimeError(f"Unhandled <g ref=...> in selected pages: {sorted(extractor.unhandled_glyphs)}")

    pages_meta = []
    total_chars = 0
    total_lines = 0

    for idx, pg in enumerate(SELECTED_PAGES, 1):
        lines = all_pages.get(pg)
        if not lines:
            raise RuntimeError(f"No lines extracted for page {pg}")
        text = unicodedata.normalize("NFC", "\n".join(lines).strip())
        # Verify 0 PUA chars
        pua = [ch for ch in text if 0xE000 <= ord(ch) <= 0xF8FF or ord(ch) >= 0xF0000]
        if pua:
            raise RuntimeError(f"PUA chars found in page {pg}: {pua}")

        src_img = IMG_SRC_DIR / f"csg-0730_{int(pg):03d}.jpg"
        if not src_img.exists():
            raise FileNotFoundError(src_img)
        dst_img = out_img_dir / f"N313_p{idx:02d}.jpg"
        shutil.copy2(src_img, dst_img)

        gt_path = out_gt_dir / f"N313_p{idx:02d}.txt"
        gt_path.write_text(text, encoding="utf-8")

        out_lines = text.splitlines()
        total_chars += len(text)
        total_lines += len(out_lines)
        pages_meta.append({
            "page": idx,
            "ms_page": int(pg),
            "tei_id": f"CS730_folio_{pg}",
            "iiif_url": f"https://www.e-codices.ch/iip/csg/csg-0730/csg-0730_{int(pg):03d}.jp2/full/1800,/0/default.jpg",
            "image": f"images/{dst_img.name}",
            "image_sha256": sha256_file(dst_img),
            "gt": f"gt/{gt_path.name}",
            "gt_sha256": sha256_file(gt_path),
            "chars": len(text),
            "lines": len(out_lines),
        })
        print(f"N313_p{idx:02d} (Cod. Sang. 730 p.{pg}): {len(text):4d} chars, {len(out_lines):2d} lines")

    meta = {
        "stratum": "N313",
        "title": "Edictum Rothari (St. Gallen, Stiftsbibliothek, Cod. Sang. 730, CLA VII 949, c. 670–700 CE)",
        "language": "Latin (lat)",
        "script": "Latin (Roman uncial)",
        "date": "670-700 CE",
        "source_facsimile": "https://www.e-codices.unifr.ch/en/list/one/csg/0730",
        "source_gt": "https://edizionicafoscari.unive.it/en/edizioni/libri/979-12-5742-051-2/st-gallen-stiftsbibliothek-cod-sang-730/",
        "source_gt_doi": "10.30687/979-12-5742-051-2/001",
        "source_tei_zip_sha256": sha256_file(TEI_ZIP_PATH),
        "source_tei_xml_sha256": sha256_file(XML_PATH),
        "gt_origin": "external-human-verified (Edizioni Ca' Foscari / PRIN 2022 PNRR, Public Domain Mark 1.0)",
        "pages": len(pages_meta),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "page_records": pages_meta,
    }
    meta_path = PACK_DIR / "pack_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"DONE: {len(pages_meta)} pages, {total_chars:,} chars, {total_lines} lines -> {PACK_DIR}")


if __name__ == "__main__":
    main()
