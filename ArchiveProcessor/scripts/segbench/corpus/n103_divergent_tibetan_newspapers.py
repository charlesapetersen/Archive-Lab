#!/usr/bin/env python3
"""Freeze N103: 30 mid-20th-century Tibetan newspaper pages (1951–1965, Divergent Discourses).

Draws strictly from the official Zenodo deposit (DOI 10.5281/zenodo.17802925, CC BY 4.0):

    Franz Xaver Erhard (2025-12-03), *Ground Truth Training Dataset for Tibetan
    Generic 0.1 HTR Model for Tibetan Newspapers* (Divergent Discourses project,
    AHRC/DFG, University of Leipzig).
    Archive: Divergent_Discourses_Tibetan_Generic01_Ground_Truth.zip
    Size:    3,235,447,612 bytes
    MD5:     2cc16fcc0e0a06f12d90722a031381fa

Selection rule (deterministic, non-text):
  1. Newspaper-named entries inside 9582495/HTR_Tibetan_Generic_0_1/ matching
     known newspaper series prefixes (QTN_, TID_, TIM_, TIF_, FRD_, ZMX_, GDN_,
     SGN_, XMX_, MJN_, DTF_, NIB_, bod ljongs, dkar mdzes, ming kyang, mtsho sngon,
     kan lho, AS Z AG, AC168).
  2. Strict quality filters: width >= 1500 px, height >= 1500 px, >= 10 non-empty
     PAGE-XML TextLines, 1,000 <= chars <= 7,500, >= 90% Tibetan Unicode
     (U+0F00..U+0FFF), 0 Latin letters (A-Z/a-z), 0 CJK Unified Ideographs
     (U+4E00..U+9FFF), and no placeholder/markup characters ([]{}<>□■\ufffd).
  3. Exact image-byte SHA-256 deduplication.
  4. Round-robin draw across sorted newspaper prefixes (sorted lexicographically
     by image filename within each prefix), capped at 30 pages for maximal title
     and year diversity across 1951–1965.

Ground truth is extracted directly from PAGE-XML TextRegion/TextLine/TextEquiv/Unicode
in XML order, NFC-normalized with non-breaking spaces normalized to ASCII spaces,
trailing whitespace trimmed, and blank lines removed. Zero LLM edits; original JPEG/PNG
bytes preserved verbatim without re-encoding.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

import common as corpus
import extension_manifest as ext

STRATUM = "N103"
SOURCE = "divergent-tibetan-newspapers-1951-1965"
ZIP_INNER_DIR = "9582495/HTR_Tibetan_Generic_0_1"
EXPECTED_SIZE = 3235447612
EXPECTED_MD5 = "2cc16fcc0e0a06f12d90722a031381fa"
DOI = "10.5281/zenodo.17802925"
ITEM_URL = "https://zenodo.org/records/17802925"
API_URL = (
    "https://zenodo.org/api/records/17802925/files/"
    "Divergent_Discourses_Tibetan_Generic01_Ground_Truth.zip/content"
)

MAX_PAGES = 30
EXCLUDE_FILENAMES: set[str] = {
    "0510_AC16809715_1963_01_19-0001.jpg",          # English "FREEDOM" masthead omitted from GT
    "0197_AS Z AG 11-1953_08_01_006.jpg",          # Table page with untranscribed cells
    "0683_TID_1965_12_29_005_SB_Zsn128162MR0.jpg",  # Photo-spread page
}

NEWS_RE = re.compile(
    r"(QTN_|TID_|TIM_|TIF_|FRD_|ZMX_|GDN_|SGN_|XMX_|MJN_|DTF_|"
    r"bod ljongs|dkar mdzes|ming kyang|mtsho sngon|kan lho|AS Z AG|AC168)",
    re.I,
)
YEAR_RE = re.compile(r"(195\d|196\d)")
PREFIX_RE = re.compile(r"^\d{4}_([A-Za-z' ]+?)[-_0-9]")

LICENCE = (
    "CC BY 4.0 — Franz Xaver Erhard (2025-12-03), Ground Truth Training Dataset for "
    "Tibetan Generic 0.1 HTR Model for Tibetan Newspapers, Divergent Discourses project "
    "(AHRC/DFG, University of Leipzig), Zenodo DOI 10.5281/zenodo.17802925."
)

CONVENTION = (
    "Full-page scan of a mid-20th-century (1951–1965) Tibetan movable-type printed "
    "newspaper (bod / Tibt; Uchen script; multi-column newspaper layout with occasional "
    "CJK punctuation ，。、「」 and Arabic numerals as printed). Ground truth extracted "
    "deterministically from double-annotated Transkribus PAGE-XML "
    "(TextRegion/TextLine/TextEquiv/Unicode in XML order), NFC-normalized with "
    "U+00A0 mapped to ASCII space, blank lines dropped, and trailing whitespace trimmed "
    "(zero transliteration, zero LLM edits). Strict filters: w,h >= 1,500 px, >= 10 lines, "
    "1,000..7,500 chars, >= 90% Tibetan Unicode (U+0F00..U+0FFF), 0 Latin letters, "
    "0 CJK ideographs, 0 markup/placeholder chars. Original embedded JPEG/PNG bytes "
    "preserved without re-encoding."
)

CONTAMINATION = (
    "Clean of CHURRO-DS cbeaba69 (see n103-divergent-tibetan-newspapers-churro-audit.json). "
    "Fills the open bo-type-modern-print Tier 1.b coverage slot (20c modern movable-type "
    "Tibetan newspaper). Distinct from N85 (BDRC Uchen pecha manuscripts, bo-hw-pecha). "
    "Bench images stay outside the published repo (publish_image: false). Exclude any "
    "Divergent Discourses HTR_Tibetan_Generic_0_1 checkpoint trained or tuned on Zenodo 17802925."
)


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def prefix_of(filename: str) -> str:
    m = PREFIX_RE.match(filename)
    return m.group(1).strip() if m else filename[:16]


def year_of(filename: str) -> str | None:
    m = YEAR_RE.search(filename)
    return m.group(1) if m else None


def extract_page_text(xml_bytes: bytes) -> tuple[int, int, str, int, list[str]]:
    root = ET.fromstring(xml_bytes)
    ns_uri = root.tag.split("}")[0].strip("{") if "}" in root.tag else ""
    page = root.find(f"{{{ns_uri}}}Page" if ns_uri else "Page")
    if page is None:
        return 0, 0, "", 0, []
    w = int(page.attrib.get("imageWidth", 0))
    h = int(page.attrib.get("imageHeight", 0))
    img_fn = page.attrib.get("imageFilename", "")
    regions = list(page.findall(f"{{{ns_uri}}}TextRegion" if ns_uri else "TextRegion"))
    lines: list[str] = []
    for tr in regions:
        for tl in tr.findall(f"{{{ns_uri}}}TextLine" if ns_uri else "TextLine"):
            te = tl.find(f"{{{ns_uri}}}TextEquiv" if ns_uri else "TextEquiv")
            if te is None:
                continue
            u = te.find(f"{{{ns_uri}}}Unicode" if ns_uri else "Unicode")
            if u is None or not u.text:
                continue
            ln = unicodedata.normalize("NFC", u.text.replace("\u00a0", " "))
            ln = re.sub(r"[ \t]+", " ", ln).strip()
            if ln:
                lines.append(ln)
    return w, h, img_fn, len(regions), lines


def stage(zip_path: Path, out_dir: Path, *, max_pages: int = MAX_PAGES, keep: bool = False) -> list[dict]:
    size = zip_path.stat().st_size
    if size != EXPECTED_SIZE:
        raise ValueError(f"Zip size mismatch: got {size}, expected {EXPECTED_SIZE}")
    digest_md5 = md5_file(zip_path)
    if digest_md5 != EXPECTED_MD5:
        raise ValueError(f"Zip MD5 mismatch: got {digest_md5}, expected {EXPECTED_MD5}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = ext.kept_root() / STRATUM
    if keep:
        kept_dir.mkdir(parents=True, exist_ok=True)

    candidates_by_prefix: dict[str, list[dict]] = defaultdict(list)
    seen_img_sha: set[str] = set()
    dup_count = 0

    with zipfile.ZipFile(zip_path) as z:
        xml_paths = sorted(
            n for n in z.namelist()
            if n.startswith(f"{ZIP_INNER_DIR}/page/") and n.endswith(".xml")
        )
        for xp in xml_paths:
            stem = xp.split("/")[-1].removesuffix(".xml")
            if not NEWS_RE.search(stem):
                continue
            w, h, img_fn, n_regions, lines = extract_page_text(z.read(xp))
            if not img_fn or img_fn in EXCLUDE_FILENAMES:
                continue
            if w < 1500 or h < 1500 or len(lines) < 10:
                continue
            text = "\n".join(lines)
            if not (1000 <= len(text) <= 7500):
                continue
            tibt = sum(1 for c in text if "\u0f00" <= c <= "\u0fff")
            latin = sum(1 for c in text if ("A" <= c <= "Z") or ("a" <= c <= "z"))
            han = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
            if latin > 0 or han > 0 or (tibt / max(1, len(text))) < 0.90:
                continue
            if any(c in text for c in ("□", "■", "\ufffd", "[", "]", "{", "}", "<", ">")):
                continue
            img_zip = f"{ZIP_INNER_DIR}/{img_fn}"
            try:
                img_bytes = z.read(img_zip)
            except KeyError:
                continue
            img_sha = hashlib.sha256(img_bytes).hexdigest()
            if img_sha in seen_img_sha:
                dup_count += 1
                continue
            seen_img_sha.add(img_sha)
            pref = prefix_of(img_fn)
            candidates_by_prefix[pref].append({
                "xml_path": xp,
                "img_fn": img_fn,
                "img_zip": img_zip,
                "img_sha": img_sha,
                "w": w,
                "h": h,
                "n_regions": n_regions,
                "lines": lines,
                "text": text,
                "tibt_chars": tibt,
                "prefix": pref,
                "year": year_of(img_fn),
            })

        # Deterministic round-robin across sorted prefixes
        prefixes = sorted(candidates_by_prefix.keys())
        for pref in prefixes:
            candidates_by_prefix[pref].sort(key=lambda r: r["img_fn"])

        chosen: list[dict] = []
        round_idx = 0
        while len(chosen) < max_pages:
            added_any = False
            for pref in prefixes:
                bucket = candidates_by_prefix[pref]
                if round_idx < len(bucket):
                    chosen.append(bucket[round_idx])
                    added_any = True
                    if len(chosen) >= max_pages:
                        break
            if not added_any:
                break
            round_idx += 1

        chosen.sort(key=lambda r: (r["prefix"], r["img_fn"]))

        rows: list[dict] = []
        for idx, rec in enumerate(chosen, 1):
            pid = f"p{idx:03d}"
            ext_suffix = Path(rec["img_fn"]).suffix.lower()
            if ext_suffix == ".jpeg":
                ext_suffix = ".jpg"
            img_out = pages_dir / f"{SOURCE}__{pid}{ext_suffix}"
            img_out.write_bytes(z.read(rec["img_zip"]))

            with Image.open(img_out) as im:
                width, height = im.size

            txt_out = pages_dir / f"{SOURCE}__{pid}.txt"
            txt_out.write_text(rec["text"], encoding="utf-8")

            if keep:
                shutil.copy2(img_out, kept_dir / img_out.name)
                shutil.copy2(txt_out, kept_dir / txt_out.name)

            year = rec["year"] or "1951–1965"
            rows.append({
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": pid,
                "source_filename": rec["img_fn"],
                "source_xml": rec["xml_path"],
                "newspaper_prefix": rec["prefix"],
                "collection": (
                    "Divergent Discourses Tibetan Generic 0.1 Ground Truth "
                    "(Zenodo 10.5281/zenodo.17802925; 1951–1965 Tibetan-language newspapers)"
                ),
                "language": "Tibetan",
                "iso_639_3": "bod",
                "script": "Tibt",
                "era": "Mid-20th century (1951–1965 Tibetan movable-type newspapers)",
                "era_bucket": "1900_plus",
                "document_date": year,
                "kind": "Printed newspaper (mid-20c Tibetan movable-type Uchen)",
                "modality": "print",
                "item_url": ITEM_URL,
                "image_url": f"{API_URL}#{rec['img_fn']}",
                "reference_url": f"https://doi.org/{DOI}",
                "licence": LICENCE,
                "licence_permits_images": True,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": width,
                "height": height,
                "text_regions": rec["n_regions"],
                "truth_lines": len(rec["lines"]),
                "truth_chars": len(rec["text"]),
                "tibetan_chars": rec["tibt_chars"],
                "image_sha256": corpus.sha256(img_out),
                "truth_sha256": corpus.sha256(txt_out),
            })

    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    digest = corpus.sha256(out_dir / "source-pairs.jsonl")
    total_lines = sum(r["truth_lines"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    print(
        f"Pool: {sum(len(v) for v in candidates_by_prefix.values())} unique clean pages "
        f"across {len(prefixes)} prefixes (deduped {dup_count} exact image dupes)"
    )
    print(f"Staged {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {out_dir}")
    print(f"source-pairs.jsonl sha256: {digest}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    stage(args.zip, args.out, max_pages=args.max_pages, keep=args.keep)


if __name__ == "__main__":
    main()
