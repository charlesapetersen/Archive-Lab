#!/usr/bin/env python3
"""Deterministic extractor for N430: British Library India Office Records (1786-1856).

Source dataset:
  Ground truth transcriptions of 18th & 19th century English language documents
  relating to botany from the India Office Records (2024)
  DOI: https://doi.org/10.23636/gfva-yn20
  Repository: https://bl.iro.bl.uk/handle/britishlibrary-iro/20025
  Transcribed by Alex Hailey and Antonia Moon (British Library, Transkribus 2016-2017).
  Licence: Open Government Licence (OGL v3).

Selection: 12 interior manuscript folios across 4 distinct archival documents
spanning 70 years and 2 East India Company presidencies (Fort St George / Madras
and Bombay Castle):
  - IOR/P/274/40 (17 Jun 1786, pp. 1251-66)  — 3 folios
  - IOR/P/242/38 (Feb 1802, pp. 406-24)      — 3 folios
  - IOR/P/347/46 (18 May 1836, nos. 65-70A)  — 3 folios
  - IOR/P/249/57 (16 Sep 1856, pp. 4852-62)  — 3 folios

Images are copied byte-for-byte from the pinned archive (JPEG) and ground-truth
text is extracted verbatim from the Transkribus PAGE-XML files in reading order
(NFC normalized, no editorial edits).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import List, Tuple

from PIL import Image

STRATUM = "N430"
SOURCE_ID = "bl-ior-botany-htr-2024"
ARCHIVE_DEFAULT = Path(
    "/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/"
    "bl-ior-botany-htr-2024/ior_htr_groundtruth.zip"
)
ARCHIVE_SHA256 = "96072e60fad759db4f40cabb2cfb18261449e6eb02ec4e7c8b26c84d50026934"
EDITION_URL = "https://doi.org/10.23636/gfva-yn20"
HANDLE_URL = "https://bl.iro.bl.uk/handle/britishlibrary-iro/20025"

COLLECTION = (
    "British Library India Office Records, Botany in British India HTR Ground Truth "
    "(1786-1856; Fort St George / Madras and Bombay Castle Proceedings, doi:10.23636/gfva-yn20)"
)
LICENCE = (
    "Images and transcriptions: Open Government Licence (OGL v3), British Library "
    "Research Repository (doi:10.23636/gfva-yn20, transcribed by Alex Hailey & Antonia Moon)."
)
CONVENTION = (
    "Diplomatic British Library Transkribus PAGE-XML transcription of 18c-19c East India "
    "Company administrative manuscript dispatches (1786, 1802, 1836, 1856) exported verbatim "
    "in region/line reading order (Unicode NFC normalized). Includes page numbers, headers "
    "(including printed letterhead on 1856 Fort St George folios), marginalia, body paragraphs, "
    "and catchwords exactly as transcribed by BL curators; manuscript hyphenation and "
    "spelling variants are preserved."
)

# (page_id, zip_doc_folder, page_index_0based, doc_ref, doc_date, kind)
PICKS: List[Tuple[str, str, int, str, str, str]] = [
    (
        "bl-ior-1786-f001v",
        "ior!p!274!40_17_Jun_1786_pp_1251-66",
        1,
        "IOR/P/274/40 (17 Jun 1786, pp. 1251-66)",
        "1786-06-17",
        "18c East India Company administrative dispatch (Fort St George, 1786) with left marginalia",
    ),
    (
        "bl-ior-1786-f003r",
        "ior!p!274!40_17_Jun_1786_pp_1251-66",
        4,
        "IOR/P/274/40 (17 Jun 1786, pp. 1251-66)",
        "1786-06-17",
        "18c East India Company administrative dispatch (Fort St George, 1786)",
    ),
    (
        "bl-ior-1786-f005r",
        "ior!p!274!40_17_Jun_1786_pp_1251-66",
        8,
        "IOR/P/274/40 (17 Jun 1786, pp. 1251-66)",
        "1786-06-17",
        "18c East India Company administrative dispatch (Fort St George, 1786) with closing signature",
    ),
    (
        "bl-ior-1802-f001v",
        "ior!p!242!38_Feb_1802_pp_406-24",
        1,
        "IOR/P/242/38 (Feb 1802, pp. 406-24)",
        "1802-02",
        "Early 19c East India Company administrative dispatch (Fort St George, 1802) with marginalia and show-through",
    ),
    (
        "bl-ior-1802-f004r",
        "ior!p!242!38_Feb_1802_pp_406-24",
        6,
        "IOR/P/242/38 (Feb 1802, pp. 406-24)",
        "1802-02",
        "Early 19c East India Company administrative dispatch (Fort St George, 1802)",
    ),
    (
        "bl-ior-1802-f007r",
        "ior!p!242!38_Feb_1802_pp_406-24",
        12,
        "IOR/P/242/38 (Feb 1802, pp. 406-24)",
        "1802-02",
        "Early 19c East India Company administrative dispatch (Fort St George, 1802)",
    ),
    (
        "bl-ior-1836-f002r",
        "ior!p!347!46_18_May_1836_nos_65-70A",
        2,
        "IOR/P/347/46 (18 May 1836, nos. 65-70A)",
        "1836-05-18",
        "Mid-19c East India Company memorandum (Bombay Castle General Department, 1836) with right marginalia",
    ),
    (
        "bl-ior-1836-f004v",
        "ior!p!347!46_18_May_1836_nos_65-70A",
        7,
        "IOR/P/347/46 (18 May 1836, nos. 65-70A)",
        "1836-05-18",
        "Mid-19c East India Company memorandum (Bombay Castle General Department, 1836)",
    ),
    (
        "bl-ior-1836-f007r",
        "ior!p!347!46_18_May_1836_nos_65-70A",
        12,
        "IOR/P/347/46 (18 May 1836, nos. 65-70A)",
        "1836-05-18",
        "Mid-19c East India Company memorandum (Bombay Castle General Department, 1836)",
    ),
    (
        "bl-ior-1856-f002r",
        "ior!p!249!57_16_Sep_1856_pp_4852-62",
        2,
        "IOR/P/249/57 (16 Sep 1856, pp. 4852-62)",
        "1856-09-16",
        "Mid-19c East India Company proceedings with printed letterhead (Fort St George, 1856)",
    ),
    (
        "bl-ior-1856-f004r",
        "ior!p!249!57_16_Sep_1856_pp_4852-62",
        6,
        "IOR/P/249/57 (16 Sep 1856, pp. 4852-62)",
        "1856-09-16",
        "Mid-19c East India Company proceedings with printed letterhead (Fort St George, 1856)",
    ),
    (
        "bl-ior-1856-f006r",
        "ior!p!249!57_16_Sep_1856_pp_4852-62",
        10,
        "IOR/P/249/57 (16 Sep 1856, pp. 4852-62)",
        "1856-09-16",
        "Mid-19c East India Company proceedings with printed letterhead and closing signature (Fort St George, 1856)",
    ),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_page_xml_text(xml_bytes: bytes) -> str:
    root = ET.fromstring(xml_bytes)
    regions: List[Tuple[int, List[str]]] = []
    for idx_dom, el in enumerate(root.iter()):
        if not el.tag.endswith("TextRegion"):
            continue
        custom = el.attrib.get("custom", "")
        m = re.search(r"readingOrder\s*\{\s*index:(\d+);", custom)
        ro = int(m.group(1)) if m else 10000 + idx_dom
        lines: List[Tuple[int, str]] = []
        for l_idx, tl in enumerate(el.iter()):
            if not tl.tag.endswith("TextLine"):
                continue
            tcustom = tl.attrib.get("custom", "")
            tm = re.search(r"readingOrder\s*\{\s*index:(\d+);", tcustom)
            tro = int(tm.group(1)) if tm else 10000 + l_idx
            text = ""
            for ch in tl.iter():
                if ch.tag.endswith("Unicode") and ch.text:
                    text = unicodedata.normalize("NFC", ch.text.strip())
                    break
            if text:
                lines.append((tro, text))
        lines.sort(key=lambda x: x[0])
        if lines:
            regions.append((ro, [t for _, t in lines]))
    regions.sort(key=lambda x: x[0])
    flat = [line for _, ls in regions for line in ls]
    if not flat:
        raise ValueError("Empty PAGE-XML transcription")
    return "\n".join(flat) + "\n"


def build(archive_path: Path, out_dir: Path, script_path: Path) -> List[dict]:
    actual_sha = sha256_file(archive_path)
    if actual_sha != ARCHIVE_SHA256:
        raise RuntimeError(
            f"Archive SHA-256 mismatch: expected {ARCHIVE_SHA256}, got {actual_sha}"
        )
    script_sha = sha256_file(script_path)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: List[dict] = []
    with zipfile.ZipFile(archive_path, "r") as zf:
        all_names = zf.namelist()
        for page_id, doc_folder, idx, doc_ref, doc_date, kind in PICKS:
            prefix = f"ior_htr_groundtruth/{doc_folder}/page/"
            xmls = sorted(
                n
                for n in all_names
                if n.startswith(prefix) and n.endswith(".xml") and not n.endswith("mets.xml")
            )
            if idx >= len(xmls):
                raise IndexError(f"{doc_folder}: index {idx} >= {len(xmls)} XML files")
            xml_name = xmls[idx]
            jpg_name = xml_name.replace("/page/", "/").replace(".xml", ".jpg")
            if jpg_name not in all_names:
                raise FileNotFoundError(f"Missing paired JPEG for {xml_name}: {jpg_name}")

            jpg_bytes = zf.read(jpg_name)
            with Image.open(io.BytesIO(jpg_bytes)) as im:
                width, height = im.size
                mode = im.mode

            truth_text = extract_page_xml_text(zf.read(xml_name))
            truth_bytes = truth_text.encode("utf-8")

            img_rel = f"pages/{page_id}.jpg"
            txt_rel = f"pages/{page_id}.txt"
            (out_dir / img_rel).write_bytes(jpg_bytes)
            (out_dir / txt_rel).write_bytes(truth_bytes)

            row = {
                "collection": COLLECTION,
                "contamination": (
                    "Checked via churro_audit_stream.py against CHURRO-DS cbeaba69; "
                    f"see {STRATUM}-churro-audit.json for scope and results."
                ),
                "convention": CONVENTION,
                "doc_type": "handwriting",
                "document_date": doc_date,
                "edition_url": EDITION_URL,
                "era": "18c-19c colonial India administrative dispatches (1786-1856, EIC)",
                "extraction_script_sha256": script_sha,
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": img_rel,
                "image_sha256": sha256_bytes(jpg_bytes),
                "image_url": HANDLE_URL,
                "item_url": EDITION_URL,
                "kind": kind,
                "language": "English",
                "licence": LICENCE,
                "licence_permits_images": True,
                "mode": mode,
                "page_id": page_id,
                "publication_country": "IN",
                "publish_image": False,
                "reference_url": EDITION_URL,
                "script": "Latn",
                "source": SOURCE_ID,
                "source_archive_sha256": actual_sha,
                "source_cluster_id": f"{STRATUM}:bl-ior-botany-htr-2024",
                "source_filename": f"{page_id}.jpg",
                "source_page": f"{doc_ref} — {xml_name.split('/')[-1]}",
                "source_work": f"India Office Records {doc_ref}",
                "stratum": STRATUM,
                "truth": txt_rel,
                "truth_chars": len(truth_text.rstrip("\n")),
                "truth_lines": len(truth_text.rstrip("\n").splitlines()),
                "truth_sha256": sha256_bytes(truth_bytes),
                "width": width,
            }
            rows.append(row)

    manifest_path = out_dir / "manifest_rows.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE_DEFAULT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = build(args.archive, args.out, Path(__file__).resolve())
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(f"Built {STRATUM}: {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {args.out}")


if __name__ == "__main__":
    main()
