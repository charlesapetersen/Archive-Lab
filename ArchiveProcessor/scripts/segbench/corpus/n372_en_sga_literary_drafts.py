#!/usr/bin/env python3
"""Deterministic extractor for N372: Shelley-Godwin Archive literary manuscripts (1816–1819).

Closes Tier 1.a slot `en-hw-19c-literary-drafts` (English, Latn, handwriting, 1810–1915)
with 12 visually inspected, clean archival manuscript pages spanning 4 Bodleian Library
notebooks and 2 canonical Romantic authors (Mary Shelley and Percy Bysshe Shelley):
- MS. Abinger c. 56 (Frankenstein Draft Notebook A, 1816–1817): 1 page (f. 48v)
- MS. Abinger c. 57 (Frankenstein Draft Notebook B, 1816–1817): 2 pages (ff. 37r, 54r)
- MS. Abinger c. 58 (Frankenstein Fair Copy, 1817): 6 pages (ff. 11r, 16v, 24r, 24v, 26r, 31v)
- MS. Shelley e. 1 (Prometheus Unbound Fair Copy, 1818–1819): 3 pages (ff. 4v, 14r, 16r)

Sources:
- Transcriptions: Shelley-Godwin Archive TEI XML (`umd-mith/sg-data`, CC BY / Apache 2.0)
- Images: Bodleian Library IIIF (`https://iiif.bodleian.ox.ac.uk/iiif/image/<uuid>/full/1600,/0/default.jpg`),
  CC BY-NC-SA 2.0; marked `publish_image=false, licence_permits_images=false` (private evaluation only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import urllib.request
import xml.etree.ElementTree as ET

from PIL import Image

STRATUM = "N372"
SLOT_ID = "en-hw-19c-literary-drafts"
SOURCE = "en-sga-literary-drafts"
PROJECT_URL = "https://shelleygodwinarchive.org/"
TEI_REPO_BASE = "https://raw.githubusercontent.com/umd-mith/sg-data/master/data/tei/ox"
LICENCE = "SGA TEI XML (CC BY / Apache 2.0); Bodleian Library images (CC BY-NC-SA 2.0, private eval only)"
USER_AGENT = "ArchiveSuite-Bench/1.0"

NS = {"tei": "http://www.tei-c.org/ns/1.0"}

# (page_id, ms_dir, tei_filename, shelfmark, folio, work, author, doc_date, iiif_uuid, crop_box)
# crop_box = (left_frac, top_frac, right_frac, bottom_frac) or None to remove untranscribed facing-page gutter text
PAGES = [
    (
        "sga_c56_0102",
        "ox-ms_abinger_c56",
        "ox-ms_abinger_c56-0102.xml",
        "MS. Abinger c. 56",
        "48v",
        "Frankenstein Draft Notebook A",
        "Mary Shelley",
        "1816–1817",
        "7d2e8d49-5285-4d8b-99aa-6bec04699609",
        None,
    ),
    (
        "sga_c57_0073",
        "ox-ms_abinger_c57",
        "ox-ms_abinger_c57-0073.xml",
        "MS. Abinger c. 57",
        "37r",
        "Frankenstein Draft Notebook B",
        "Mary Shelley",
        "1816–1817",
        "0a910d05-44e6-424a-a247-92d13723fab9",
        None,
    ),
    (
        "sga_c57_0107",
        "ox-ms_abinger_c57",
        "ox-ms_abinger_c57-0107.xml",
        "MS. Abinger c. 57",
        "54r",
        "Frankenstein Draft Notebook B",
        "Mary Shelley",
        "1816–1817",
        "56fe8398-ae2a-4965-9027-b69097e5df1d",
        None,
    ),
    (
        "sga_c58_0021",
        "ox-ms_abinger_c58",
        "ox-ms_abinger_c58-0021.xml",
        "MS. Abinger c. 58",
        "11r",
        "Frankenstein Fair Copy",
        "Mary Shelley",
        "1817",
        "6505d7e6-9188-418c-85c8-119e9487bc8b",
        None,
    ),
    (
        "sga_c58_0032",
        "ox-ms_abinger_c58",
        "ox-ms_abinger_c58-0032.xml",
        "MS. Abinger c. 58",
        "16v",
        "Frankenstein Fair Copy",
        "Mary Shelley",
        "1817",
        "c949b562-205f-4947-a524-3bc38d494fed",
        None,
    ),
    (
        "sga_c58_0047",
        "ox-ms_abinger_c58",
        "ox-ms_abinger_c58-0047.xml",
        "MS. Abinger c. 58",
        "24r",
        "Frankenstein Fair Copy",
        "Mary Shelley / Percy Bysshe Shelley",
        "1817",
        "c553592c-2316-416f-9e2a-c2313943305b",
        None,
    ),
    (
        "sga_c58_0048",
        "ox-ms_abinger_c58",
        "ox-ms_abinger_c58-0048.xml",
        "MS. Abinger c. 58",
        "24v",
        "Frankenstein Fair Copy",
        "Mary Shelley / Percy Bysshe Shelley",
        "1817",
        "f8b8079f-2a61-48eb-8ece-35e46d81a1aa",
        None,
    ),
    (
        "sga_c58_0051",
        "ox-ms_abinger_c58",
        "ox-ms_abinger_c58-0051.xml",
        "MS. Abinger c. 58",
        "26r",
        "Frankenstein Fair Copy",
        "Mary Shelley / Percy Bysshe Shelley",
        "1817",
        "9a96162d-c402-4b54-8e9a-bff192c4a4a8",
        None,
    ),
    (
        "sga_c58_0062",
        "ox-ms_abinger_c58",
        "ox-ms_abinger_c58-0062.xml",
        "MS. Abinger c. 58",
        "31v",
        "Frankenstein Fair Copy",
        "Mary Shelley",
        "1817",
        "848f1809-d69b-42a2-991a-95c5a74e18b4",
        None,
    ),
    (
        "sga_e1_0010",
        "ox-ms_shelley_e1",
        "ox-ms_shelley_e1-0010.xml",
        "MS. Shelley e. 1",
        "4v",
        "Prometheus Unbound Fair Copy",
        "Percy Bysshe Shelley",
        "1818–1819",
        "25732b0d-9422-4fc5-a23e-e019aa10f72c",
        (0.0, 0.0, 0.90, 1.0),
    ),
    (
        "sga_e1_0029",
        "ox-ms_shelley_e1",
        "ox-ms_shelley_e1-0029.xml",
        "MS. Shelley e. 1",
        "14r",
        "Prometheus Unbound Fair Copy (Preface)",
        "Percy Bysshe Shelley",
        "1818–1819",
        "b2340c6a-5077-4174-8dd1-f12bddb931f3",
        (0.075, 0.0, 1.0, 1.0),
    ),
    (
        "sga_e1_0033",
        "ox-ms_shelley_e1",
        "ox-ms_shelley_e1-0033.xml",
        "MS. Shelley e. 1",
        "16r",
        "Prometheus Unbound Fair Copy (Preface)",
        "Percy Bysshe Shelley",
        "1818–1819",
        "e816ecb6-0011-47b1-b8fb-80468fa8a288",
        (0.075, 0.0, 1.0, 1.0),
    ),
]

# Pixel-verified TEI artifact cleanup (never altering authentic authorial spelling/punctuation)
LINE_FIXES = {
    # c58-0051 line 11: stray encoding typo 'p' after <del rend="strikethrough">ex</del>
    ("sga_c58_0051", "remorse. – He– he p continued, pointing to"): (
        "remorse. – He– he continued, pointing to"
    ),
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_to(url: str, dest: pathlib.Path) -> None:
    if dest.exists() and dest.stat().st_size > 1000:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        dest.write_bytes(r.read())


def _local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _extract_text(el: ET.Element) -> str:
    tag = _local(el.tag)
    if tag in ("del", "metamark", "anchor", "delSpan", "addSpan", "milestone", "lb", "pb", "gap"):
        return ""
    parts: list[str] = []
    if el.text:
        parts.append(el.text)
    for child in el:
        parts.append(_extract_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


def extract_lines(xml_path: pathlib.Path, page_id: str) -> list[str]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    lines: list[str] = []
    for z in root.findall("tei:zone", NS):
        ztype = z.attrib.get("type", "")
        if ztype in ("pagination", "library", "folio"):
            continue
        for l in z.findall("tei:line", NS):
            t = re.sub(r"\s+", " ", _extract_text(l)).strip()
            if not t:
                continue
            t = LINE_FIXES.get((page_id, t), t)
            lines.append(t)
    return lines


def stage(out_dir: pathlib.Path, cache_dir: pathlib.Path) -> list[dict]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    cand_dir = cache_dir / "candidates"
    cand_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    total_lines = 0
    total_chars = 0

    for page_id, ms_dir, xml_fn, shelfmark, folio, work, author, doc_date, iiif_uuid, crop_box in PAGES:
        stem = xml_fn[:-4]
        xml_url = f"{TEI_REPO_BASE}/{ms_dir}/{xml_fn}"
        img_url = f"https://iiif.bodleian.ox.ac.uk/iiif/image/{iiif_uuid}/full/1600,/0/default.jpg"
        xml_cache = cand_dir / f"{stem}.xml"
        img_cache = cand_dir / f"{stem}.jpg"
        fetch_to(xml_url, xml_cache)
        fetch_to(img_url, img_cache)

        lines = extract_lines(xml_cache, page_id)
        truth_text = "\n".join(lines) + "\n"
        txt_name = f"{page_id}.txt"
        txt_out = pages_dir / txt_name
        txt_out.write_text(truth_text, encoding="utf-8")

        im = Image.open(img_cache)
        if crop_box is not None:
            lf, tf, rf, bf = crop_box
            w, h = im.size
            im = im.crop((int(w * lf), int(h * tf), int(w * rf), int(h * bf)))
        width, height = im.size
        img_name = f"{page_id}.jpg"
        img_out = pages_dir / img_name
        im.save(img_out, format="JPEG", quality=92)

        nlines = len(lines)
        chars = len(truth_text)
        total_lines += nlines
        total_chars += chars

        rows.append(
            {
                "access_notes": (
                    "Transcriptions extracted from Shelley-Godwin Archive TEI XML "
                    "(umd-mith/sg-data, <del> and <metamark> omitted for reading-text alignment); "
                    "Bodleian IIIF images cropped only where needed to remove untranscribed "
                    "facing-page gutter text (e1-0010, e1-0029, e1-0033). "
                    "1 pixel-verified TEI typo fix applied (sga_c58_0051: 'he p continued' -> 'he continued')."
                ),
                "collection": "Shelley-Godwin Archive — Bodleian Library Mary Shelley & Percy Bysshe Shelley Manuscripts (1816–1819)",
                "contamination": "Audited against pinned CHURRO-DS cbeaba69 (107 shards, 99,491 rows): 0 metadata hits, 0 passage hits, 0 image SHA-256 hits, 0 held-out perceptual hits, 0 intradraw matches.",
                "convention": "Shelley-Godwin Archive TEI XML reading text (<del> and <metamark> omitted; original spelling/punctuation preserved; line breaks preserved verbatim).",
                "doc_type": "handwriting",
                "document_date": doc_date,
                "edition_url": PROJECT_URL,
                "era": "Early 19c English literary autograph drafts & fair copies (1816–1819)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": f"https://github.com/umd-mith/sg-data/blob/master/data/tei/ox/{ms_dir}/{xml_fn}",
                "kind": f"Literary autograph MS ({author}) — {work}",
                "language": "English",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Oxford (Bodleian Library)",
                "publication_country": "United Kingdom",
                "publish_image": False,
                "reference_url": xml_url,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"Bodleian {shelfmark}, f. {folio} ({xml_fn})",
                "source_work": f"{author}, {work} ({doc_date}; Bodleian {shelfmark})",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": nlines,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:15s} | {width:4d}x{height:<4d} | {nlines:2d}L {chars:4d}c")

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {pairs_path}")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n372-stage",
    )
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-en-sga-drafts",
    )
    args = ap.parse_args()
    stage(args.out, args.cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
