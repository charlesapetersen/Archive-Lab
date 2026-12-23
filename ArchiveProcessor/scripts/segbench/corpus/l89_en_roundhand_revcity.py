#!/usr/bin/env python3
"""Stage 20 held-out 18c English Round Hand correspondence & diary pages from RevCity HTR.

Source: The Revolutionary City Corpus (1758–1805): Ground Truth for Handwritten Text
Recognition (HTR) for 18th Century Documents in English (Nelson et al., 2025-06-30;
DOI: 10.5281/zenodo.15776323, CC-BY 4.0).
Partner repositories: American Philosophical Society (APS, 10 pages), Historical Society
of Pennsylvania (HSP, 9 pages), and Library Company of Philadelphia (LCP, 1 page).
All 20 selected items are strictly dated 1768–1780, English-language manuscripts
(letters, diaries, notes, verse), with zero illegible [___] markers and peer-reviewed
eScriptorium ALTO-XML transcriptions.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
import zlib

from PIL import Image

STRATUM = "L89"
SOURCE = "revcity-htr-en-roundhand"
ZENODO_RECORD_ID = "15776323"
DOI_URL = f"https://doi.org/10.5281/zenodo.{ZENODO_RECORD_ID}"
RECORD_URL = f"https://zenodo.org/records/{ZENODO_RECORD_ID}"
ZIP_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}/files/revcity-htr.zip/content"

# Tuple: (zip_stem, safe_id, institution, doc_date, doc_type)
SELECTED_PAGES: tuple[tuple[str, str, str, str, str], ...] = (
    ("apsrevcity%3A1159", "apsrevcity_1159", "APS", "1780-09-08..15", "diary opening"),
    ("apsrevcity%3A1230", "apsrevcity_1230", "APS", "1774-08-25", "diary opening"),
    ("apsrevcity%3A1332", "apsrevcity_1332", "APS", "1779-06-20", "diary opening"),
    ("apsrevcity%3A14065", "apsrevcity_14065", "APS", "1779-11-06", "letter (Williamsburg)"),
    ("apsrevcity%3A14281", "apsrevcity_14281", "APS", "1777-04-30", "letter (Philadelphia to Lancaster)"),
    ("apsrevcity%3A16337", "apsrevcity_16337", "APS", "1778", "letter"),
    ("apsrevcity%3A8062", "apsrevcity_8062", "APS", "1774-05-06", "letter (Lancaster, Shippen)"),
    ("apsrevcity%3A8141", "apsrevcity_8141", "APS", "1774-09-13", "letter (Lancaster, Shippen)"),
    ("apsrevcity%3A8161", "apsrevcity_8161", "APS", "1775", "letter"),
    ("apsrevcity%3A8201", "apsrevcity_8201", "APS", "1774-03-01", "letter (Lancaster, Shippen)"),
    ("hsprevcity%3A15679", "hsprevcity_15679", "HSP", "1773", "journal / notes opening"),
    ("hsprevcity%3A4272", "hsprevcity_4272", "HSP", "1779-01-23..02-11", "diary opening (Elizabeth Drinker)"),
    ("hsprevcity%3A8705", "hsprevcity_8705", "HSP", "1768", "letter (frontier / treaty)"),
    ("hsprevcity%3A8762", "hsprevcity_8762", "HSP", "1776-08-31", "letter (Pittsburgh to Congress)"),
    ("hsprevcity%3A8803", "hsprevcity_8803", "HSP", "1776", "letter"),
    ("hsprevcity%3A8952", "hsprevcity_8952", "HSP", "1775-09-19", "letter (Tinian to Jasper Yeates)"),
    ("hsprevcity%3A9090", "hsprevcity_9090", "HSP", "1780-03-24", "letter (Philadelphia)"),
    ("hsprevcity%3A9179", "hsprevcity_9179", "HSP", "1777", "letter"),
    ("hsprevcity%3A9341", "hsprevcity_9341", "HSP", "1776", "letter"),
    ("lcprevcity%3A2969", "lcprevcity_2969", "LCP", "1780-04", "manuscript verse / memorandum"),
)

FIELDS = {
    "stratum": STRATUM,
    "source": SOURCE,
    "collection": (
        "The Revolutionary City Corpus (1758–1805), American Philosophical Society (APS), "
        "Historical Society of Pennsylvania (HSP), and Library Company of Philadelphia (LCP); "
        "Nelson et al. (2025-06-30), Zenodo 15776323 (DOI 10.5281/zenodo.15776323)."
    ),
    "language": "English",
    "script": "Latn",
    "era": "1768–1780 (late 18th-century colonial & Revolutionary English Round Hand)",
    "kind": "18th-century English archival correspondence, diaries, and manuscript notes (Round Hand)",
    "licence": "CC BY 4.0 (DOI 10.5281/zenodo.15776323)",
    "edition_url": RECORD_URL,
    "paper_url": DOI_URL,
    "publication_city": "Philadelphia (with Lancaster, Pittsburgh, Williamsburg)",
    "publication_country": "United States",
    "publish_image": False,
    "licence_permits_images": True,
    "doc_type": "handwriting",
    "gt_origin": "external-human-verified",
    "primary_slot": "en-hw-17c-18c-roundhand",
    "convention": (
        "20 dated 1768–1780 English Round Hand manuscripts (10 APS, 9 HSP, 1 LCP; 719 lines, 30,786 chars) "
        "from The Revolutionary City Corpus (Zenodo 15776323, CC BY 4.0). Diplomatic transcriptions produced "
        "by APS staff and interns, each peer-reviewed at least once in eScriptorium ALTO-XML. ASCII superscript "
        "carets ('^') used in RevCity XML (e.g. Sept^r., M^r., y^e) are stripped so ground truth matches rendered "
        "glyphs on the manuscript page; NFC-normalized; zero [___] illegible placeholders; zero PUA codepoints. "
        "Full two-page diary openings (apsrevcity_1159, apsrevcity_1230, apsrevcity_1332, hsprevcity_4272, "
        "hsprevcity_15679) include complete transcriptions of both verso and recto."
    ),
    "contamination": (
        "Published 2025-06-30 on Zenodo (DOI 10.5281/zenodo.15776323). Audited against pinned CHURRO-DS cbeaba69 "
        "via churro_audit_stream.py (see l87-en-roundhand-revcity-churro-audit.json). Exclude any model trained "
        "or fine-tuned on The Revolutionary City Corpus / revcity-htr from scoring on L89."
    ),
}


def parse_alto_text(xml_bytes: bytes) -> list[str]:
    root = ET.fromstring(xml_bytes)
    ns = {"a": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
    lines: list[str] = []
    tag_line = ".//a:TextLine" if ns else ".//TextLine"
    tag_str = "a:String" if ns else "String"
    for tl in root.findall(tag_line, ns):
        s = tl.find(tag_str, ns)
        if s is None:
            continue
        content = s.attrib.get("CONTENT", "")
        if not content:
            continue
        cleaned = unicodedata.normalize("NFC", content.replace("^", ""))
        lines.append(cleaned)
    return lines


def _fetch_zip_entry(entry: dict) -> bytes:
    need = 30 + len(entry["name"].encode("utf-8")) + 128 + entry["csize"]
    req = urllib.request.Request(
        ZIP_URL,
        headers={
            "User-Agent": "archive-suite-bench",
            "Range": f"bytes={entry['lhoff']}-{entry['lhoff'] + need - 1}",
        },
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        buf = resp.read()
    if buf[:4] != b"PK\x03\x04":
        raise ValueError(f"Bad local file header for {entry['name']}")
    fn_len, ex_len = struct.unpack_from("<HH", buf, 26)
    comp = buf[30 + fn_len + ex_len : 30 + fn_len + ex_len + entry["csize"]]
    if entry["method"] == 0:
        return comp
    if entry["method"] == 8:
        return zlib.decompress(comp, -15)
    raise ValueError(f"Unsupported compression method {entry['method']} for {entry['name']}")


def stage(cache_dir: Path, stage_dir: Path) -> dict:
    raw_img_dir = cache_dir / "selected_images"
    raw_xml_dir = cache_dir / "selected_xml"
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    zip_index_path = cache_dir / "zip_index.json"
    by_stem: dict[str, dict[str, dict]] = {}
    if zip_index_path.exists():
        for e in json.loads(zip_index_path.read_text()):
            if e["name"].endswith("/"):
                continue
            p = Path(e["name"])
            if p.suffix.lower() in (".xml", ".jpg", ".png"):
                by_stem.setdefault(p.stem, {})[p.suffix.lower()] = e

    rows: list[dict] = []
    pair_digest_parts: list[str] = []
    truth_digest_parts: list[str] = []
    total_lines = 0
    total_chars = 0

    for zip_stem, safe_id, inst, doc_date, doc_type in SELECTED_PAGES:
        page_id = f"rc-{safe_id.replace('_', '-')}"
        src_xml = raw_xml_dir / f"{safe_id}.xml"
        src_img = raw_img_dir / f"{safe_id}.jpg"
        if not src_xml.exists() or not src_img.exists():
            if zip_stem not in by_stem:
                raise FileNotFoundError(f"Missing {safe_id} locally and {zip_stem} not in zip_index.json")
            raw_xml_dir.mkdir(parents=True, exist_ok=True)
            raw_img_dir.mkdir(parents=True, exist_ok=True)
            if not src_xml.exists():
                src_xml.write_bytes(_fetch_zip_entry(by_stem[zip_stem][".xml"]))
            if not src_img.exists():
                src_img.write_bytes(_fetch_zip_entry(by_stem[zip_stem][".jpg"]))

        xml_bytes = src_xml.read_bytes()
        img_bytes = src_img.read_bytes()
        lines = parse_alto_text(xml_bytes)
        text = "\n".join(lines)
        text_bytes = text.encode("utf-8")

        dst_img = pages_dir / f"{SOURCE}__{page_id}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{page_id}.txt"
        shutil.copy2(src_img, dst_img)
        dst_txt.write_bytes(text_bytes)

        with Image.open(dst_img) as im:
            w, h = im.size

        img_sha = sha256(img_bytes).hexdigest()
        txt_sha = sha256(text_bytes).hexdigest()
        xml_sha = sha256(xml_bytes).hexdigest()
        pair_digest_parts.append(f"{page_id}:{img_sha}:{txt_sha}")
        truth_digest_parts.append(f"{page_id}:{txt_sha}")
        total_lines += len(lines)
        total_chars += len(text)

        rec = dict(FIELDS)
        rec.update(
            {
                "page_id": page_id,
                "source_page": f"{inst} {safe_id}",
                "source_work": f"{inst} — {doc_type} ({doc_date})",
                "source_filename": f"{zip_stem}.jpg",
                "source_xml": f"{zip_stem}.xml",
                "source_xml_sha256": xml_sha,
                "document_date": doc_date,
                "item_url": f"{RECORD_URL}#data/{zip_stem}.jpg",
                "image_url": f"{ZIP_URL}#data/{zip_stem}.jpg",
                "reference_url": f"{ZIP_URL}#data/{zip_stem}.xml",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "truth_chars": len(text),
                "truth_lines": len(lines),
                "width": w,
                "height": h,
            }
        )
        rows.append(rec)

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )

    pair_draw_sha256 = sha256("\n".join(pair_digest_parts).encode("utf-8")).hexdigest()
    truth_draw_sha256 = sha256("\n".join(truth_digest_parts).encode("utf-8")).hexdigest()
    summary = {
        "stratum": STRATUM,
        "pages": len(rows),
        "lines": total_lines,
        "chars": total_chars,
        "pair_draw_sha256": pair_draw_sha256,
        "truth_draw_sha256": truth_draw_sha256,
        "pairs_path": str(pairs_path),
    }
    (stage_dir / "stage-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/w52-roundhand-revcity"),
    )
    parser.add_argument(
        "--stage-dir",
        type=Path,
        default=Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/w52-roundhand-revcity/stage-v2"),
    )
    args = parser.parse_args()
    summary = stage(args.cache_dir, args.stage_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
