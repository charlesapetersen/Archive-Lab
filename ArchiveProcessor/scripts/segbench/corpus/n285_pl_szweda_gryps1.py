#!/usr/bin/env python3
"""Stage N285: 1942 Polish handwritten clandestine letter (gryps) — Fr. Konrad Szweda, Gryps nr 1.

Work: Fr. Konrad Szweda (prisoner #7669, KL Auschwitz), Gryps nr 1 (clandestine letter
  smuggled out of Auschwitz-Birkenau to aunt Łucja Szymura and uncle Jan, March 1942).
Archive: Archiwum Państwowego Muzeum Auschwitz-Birkenau.
Transcription: IBL PAN TEI Panorama (tei.nplp.pl), doc 1751, version 1813
  ("Gryps 1 ks. Konrada Szwedy | transkrypcja"), CC BY 4.0.
Scans: IBL PAN TEI Panorama (tei.nplp.pl), doc 1751, version 1814
  ("Gryps 1 ks. Konrada Szwedy | skany rękopisu"), 13 JPEG scans (page 6 missing from v1814).
  Exact 1-to-1 div mapping: text div idx 1..5 -> scan idx 1..5 (p01..p05),
  text div idx 6 (scan div 6 EMPTY, skipped), text div idx 7..14 -> scan idx 7..14 (p07..p14).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

DOC_URL = "https://tei.nplp.pl/documents/1751"
COLLECTION_URL = "https://tei.nplp.pl/categories/grypsy-ksiedza-konrada-szwedy"
TEXT_XML_URL = "https://tei.nplp.pl/api/versions/1813/xml"
SCAN_XML_URL = "https://tei.nplp.pl/api/versions/1814/xml"
SITE_BASE = "https://tei.nplp.pl"
SOURCE_ID = "pl-szweda-gryps1-1942"
STRATUM = "N285"

TEI_NS = "http://www.tei-c.org/ns/1.0"
NS = {"t": TEI_NS}

# 13 paired pages (0-based div index in both v1813.xml and v1814.xml; idx 5 is empty in v1814.xml).
PAIRED_PAGES = [
    (0, 1, "p01"),
    (1, 2, "p02"),
    (2, 3, "p03"),
    (3, 4, "p04"),
    (4, 5, "p05"),
    # idx 5 (scan_n=6) has empty scan div in v1814.xml — skipped
    (6, 7, "p07"),
    (7, 8, "p08"),
    (8, 9, "p09"),
    (9, 10, "p10"),
    (10, 11, "p11"),
    (11, 12, "p12"),
    (12, 13, "p13"),
    (13, 14, "p14"),
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "ArchiveSuiteBench/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def jpeg_size(data: bytes) -> tuple[int, int]:
    i = 2
    n = len(data)
    while i < n:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < n and data[i] == 0xFF:
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9):
            continue
        if i + 2 > n:
            break
        seg_len = struct.unpack(">H", data[i : i + 2])[0]
        if marker in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", data[i + 3 : i + 7])
            return w, h
        i += seg_len
    raise ValueError("Could not parse JPEG dimensions")


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _collect_diplomatic(elem: ET.Element, out: list[str]) -> None:
    if elem.text:
        out.append(elem.text)
    for child in elem:
        lt = _local_tag(child.tag)
        if lt in ("note", "desc"):
            pass  # skip modern editorial footnotes and entity glosses
        elif lt == "mod" and child.attrib.get("rendition") == "adding":
            pass  # skip editorial bracketed expansions (e.g. [iętą], [niemiecki])
        elif lt == "lb":
            out.append("\n")
        else:
            _collect_diplomatic(child, out)
        if child.tail:
            out.append(child.tail)


def extract_diplomatic_text(div_elem: ET.Element) -> str:
    parts: list[str] = []
    _collect_diplomatic(div_elem, parts)
    raw = "".join(parts)
    # Normalize each line, drop empty lines caused by dropped notes/comments
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"[ \t\r]+", " ", line).strip()
        if line:
            lines.append(line)
    txt = "\n".join(lines)
    txt = unicodedata.normalize("NFC", txt)
    return txt


def main() -> int:
    stage = Path(
        os.environ.get(
            "STAGE_DIR",
            os.path.expanduser(
                "~/Library/Caches/ArchiveSuiteRehearsal/stage-n285-pl-szweda-gryps1"
            ),
        )
    )
    cache_dir = Path(
        os.environ.get(
            "CACHE_DIR",
            os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/pl-szweda-probe"),
        )
    )
    pages_dir = stage / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    t_cache = cache_dir / "v1813.xml"
    s_cache = cache_dir / "v1814.xml"
    text_xml_bytes = t_cache.read_bytes() if t_cache.exists() else fetch(TEXT_XML_URL)
    scan_xml_bytes = s_cache.read_bytes() if s_cache.exists() else fetch(SCAN_XML_URL)
    text_xml_sha = sha256_bytes(text_xml_bytes)
    scan_xml_sha = sha256_bytes(scan_xml_bytes)
    print(f"v1813.xml bytes={len(text_xml_bytes)} sha256={text_xml_sha}")
    print(f"v1814.xml bytes={len(scan_xml_bytes)} sha256={scan_xml_sha}")

    t_divs = ET.fromstring(text_xml_bytes).findall(".//t:body/t:div", NS)
    s_divs = ET.fromstring(scan_xml_bytes).findall(".//t:body/t:div", NS)
    if len(t_divs) != 14 or len(s_divs) != 14:
        print(f"ERROR: expected 14/14 divs, got {len(t_divs)}/{len(s_divs)}", file=sys.stderr)
        return 1

    # Map cached scan filenames from probe dir
    cached_scans = {}
    scans_cache = cache_dir / "scans"
    if scans_cache.exists():
        for p in scans_cache.glob("v1814_*.jpg"):
            m = re.match(r"v1814_\d+_(.+)$", p.name)
            if m:
                cached_scans[m.group(1)] = p

    rows = []
    for div_idx, scan_n, page_id in PAIRED_PAGES:
        td = t_divs[div_idx]
        sd = s_divs[div_idx]
        g = sd.find(".//t:graphic", NS)
        if g is None:
            print(f"ERROR: missing graphic in scan div idx={div_idx}", file=sys.stderr)
            return 1
        rel_url = g.attrib["url"]
        img_url = SITE_BASE + rel_url
        src_fname = os.path.basename(rel_url)

        txt = extract_diplomatic_text(td)
        if len(txt) < 400:
            print(f"ERROR: {page_id} text too short ({len(txt)} chars)", file=sys.stderr)
            return 1

        img_path = pages_dir / f"{SOURCE_ID}__{page_id}.jpg"
        txt_path = pages_dir / f"{SOURCE_ID}__{page_id}.txt"

        if img_path.exists() and img_path.stat().st_size > 10000:
            img_bytes = img_path.read_bytes()
        elif src_fname in cached_scans:
            img_bytes = cached_scans[src_fname].read_bytes()
            img_path.write_bytes(img_bytes)
        else:
            img_bytes = fetch(img_url)
            img_path.write_bytes(img_bytes)

        txt_bytes = (txt + "\n").encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        w, h = jpeg_size(img_bytes)
        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE_ID,
                "page_id": page_id,
                "source_page": scan_n,
                "source_filename": src_fname,
                "image_url": img_url,
                "item_url": DOC_URL,
                "reference_url": TEXT_XML_URL,
                "image_sha256": sha256_bytes(img_bytes),
                "truth_sha256": sha256_bytes(txt_bytes),
                "truth_chars": len(txt),
                "truth_lines": len(txt.splitlines()),
                "width": w,
                "height": h,
                "language": "Polish",
                "iso_639_3": "pol",
                "script": "Latn",
                "era": "1942 Polish handwritten clandestine camp letter (graphite pencil)",
                "era_bucket": "1900_1950",
                "document_date": "1942-03",
                "kind": "Handwritten personal clandestine letter (gryps) from KL Auschwitz",
                "collection": (
                    "Archiwum Państwowego Muzeum Auschwitz-Birkenau; "
                    "IBL PAN TEI Panorama (tei.nplp.pl), doc 1751"
                ),
                "publication_city": "Oświęcim / Warsaw",
                "publication_country": "Poland",
                "licence": (
                    "Transcription CC BY 4.0 (IBL PAN TEI Panorama, Patriotyzm i pamięć w wybranych "
                    "egodokumentach, 2023). Archival manuscript scans held by Archiwum Państwowego "
                    "Muzeum Auschwitz-Birkenau (sealed extension holdout; publish_image: false)."
                ),
                "licence_permits_images": False,
                "publish_image": False,
                "convention": (
                    "Single-page archival JPEG scan of a 1942 Polish cursive handwritten clandestine "
                    "letter (graphite pencil on lined paper, faint contrast, minor archival border/marks). "
                    "Diplomatic transcription extracted from IBL PAN TEI-XML version 1813, aligned 1-to-1 "
                    "with scan version 1814 (p06 omitted because scan div 6 is empty). Modern editorial "
                    "<note>, <desc>, HTML comments, and bracketed expansions (<mod rendition=\"adding\">) "
                    "are stripped so GT matches the handwritten ink. NFC normalized, <lb/> preserved as newline."
                ),
                "contamination": (
                    "Archival ego-document held by Auschwitz-Birkenau State Museum and digitized on "
                    "IBL PAN TEI Panorama (tei.nplp.pl, 2023). Distinct from Polish metrical registers, "
                    "Kraśnik civil registers (Zenodo 22695369), and public OCR benchmarks (CHURRO-DS, "
                    "Polish OCRBench). Text is public CC BY 4.0 on tei.nplp.pl."
                ),
            }
        )
        print(
            f"  staged {page_id} (scan_n={scan_n:2d}) {w}x{h} "
            f"img={len(img_bytes):>6}B chars={len(txt):>4} lines={len(txt.splitlines())}"
        )

    pairs_path = stage / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    print(f"Wrote {len(rows)} rows to {pairs_path} (total chars={sum(r['truth_chars'] for r in rows)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
