#!/usr/bin/env python3
"""Stage N317: Early 20th-century Russian civil cursive letters (1934-1937, ERAF.62).

Source:
  The National Archives of Estonia (Rahvusarhiiv), ArchXAI project (Interreg Central
  Baltic Programme), Hugging Face dataset `Rahvusarhiiv/ru_handwriting_complete`:
    https://huggingface.co/datasets/Rahvusarhiiv/ru_handwriting_complete
  Commit SHA: b64a63e1f81112cf35e9cf7f3a7cdadd8100ee6a
  Created: 2026-11-27, last modified: 2026-12-01 (post-CHURRO-DS cutoff).
  License: CC0-1.0 (public domain).
  Archive files: `ERAF.62.3.1` and `ERAF.62.1.212` (*Ajalehe Edasi toimetus (Leningrad)* —
  correspondence, statements, petitions, and character references from the Leningrad
  editorial office of the Estonian-language Soviet newspaper *Edasi*).

Selection (12 clean, diverse-hand, pure-Russian handwritten letters/statements):
  8+ distinct writers, ink and pencil, plain and lined paper, zero tables/ledgers,
  post-1918 modern Russian orthography matching the scans (unlike the pre-1918 EAA.*
  files in the same parquet, which normalize ѣ->е and і->и in the transcripts while
  preserving ъ):
    - ERAF.62.3.1 p009 (Eduard Veske statement, 9 June 1935)
    - ERAF.62.3.1 p019 (E. Bekler explanatory letter, March 1935)
    - ERAF.62.3.1 p022 (E. Bekler explanatory letter closing, 22 March 1935)
    - ERAF.62.3.1 p053 (K. Trein resignation statement, 3 Oct 1934)
    - ERAF.62.3.1 p059 (K. K. Trein note on stolen party card, 7 Sept 1934)
    - ERAF.62.3.1 p060 (Partorg Kiaspert certificate in pencil, Sept 1934)
    - ERAF.62.3.1 p061 (Character reference for V. M. Uus, Sept 1934)
    - ERAF.62.3.1 p065 (E. Nilskaya complaint letter, 16 July 1934)
    - ERAF.62.3.1 p075 (Report memo to T. Parishev, Feb 1934)
    - ERAF.62.3.1 p077 (Report memo closing, 26 Feb 1934)
    - ERAF.62.1.212 p074 (Joint letter by A. Ya. Maurer & O. A. Madisson, Feb 1937)
    - ERAF.62.1.212 p102 (O. Ryastas closing letter to Frunze Raikom, 23 Aug 1937)

Truth:
  Transkribus PAGE XML `<TextLine>/<TextEquiv><Unicode>` extracted unmodified in
  `<ReadingOrder>` order (NFC-normalized, blank lines dropped, zero scan-based edits).
  Kept conservatively at Tier 2 (`external-human-unreviewed`) because occasional
  transcriber typos (e.g., `Коммуниверитет`, `Робочих`, `начинаеть`) occur.
  `publish_image=false` pending any future human-verification pass.

Run with `~/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python` (pyarrow).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET
from typing import Any

import pyarrow.parquet as pq
from PIL import Image

STRATUM = "N317"
SOURCE = "rahvusarhiiv-eraf62-ru-cursive-1934-1937"
HF_REPO = "Rahvusarhiiv/ru_handwriting_complete"
HF_REVISION = "b64a63e1f81112cf35e9cf7f3a7cdadd8100ee6a"
DATASET_URL = f"https://huggingface.co/datasets/{HF_REPO}"
PARQUET_URL = f"https://huggingface.co/datasets/{HF_REPO}/resolve/{HF_REVISION}/Russian.parquet"
EXPECTED_PARQUET_SIZE = 3108477131
EXPECTED_PARQUET_SHA256 = "195a2b32a8681afcc713dbab807c4c581c3ad866dfd0c9ff306248615ae78805"

# (ais_reference, page_number, page_id_suffix, era, writer_note)
PAGES: list[tuple[str, str, str, str, str]] = [
    ("ERAF.62.3.1", "9", "eraf_62_3_1_p009", "1935", "Eduard Veske statement (9 June 1935)"),
    ("ERAF.62.3.1", "19", "eraf_62_3_1_p019", "1935", "E. Bekler explanatory letter p. 1 (March 1935)"),
    ("ERAF.62.3.1", "22", "eraf_62_3_1_p022", "1935", "E. Bekler explanatory letter closing (22 March 1935)"),
    ("ERAF.62.3.1", "53", "eraf_62_3_1_p053", "1934", "K. Trein statement (3 Oct 1934)"),
    ("ERAF.62.3.1", "59", "eraf_62_3_1_p059", "1934", "K. K. Trein stolen-card note (7 Sept 1934)"),
    ("ERAF.62.3.1", "60", "eraf_62_3_1_p060", "1934", "Partorg Kiaspert pencil certificate (Sept 1934)"),
    ("ERAF.62.3.1", "61", "eraf_62_3_1_p061", "1934", "Character reference for V. M. Uus (Sept 1934)"),
    ("ERAF.62.3.1", "65", "eraf_62_3_1_p065", "1934", "E. Nilskaya complaint letter (16 July 1934)"),
    ("ERAF.62.3.1", "75", "eraf_62_3_1_p075", "1934", "Report memo to T. Parishev p. 1 (Feb 1934)"),
    ("ERAF.62.3.1", "77", "eraf_62_3_1_p077", "1934", "Report memo closing (26 Feb 1934)"),
    ("ERAF.62.1.212", "74", "eraf_62_1_212_p074", "1937", "Joint letter by A. Ya. Maurer & O. A. Madisson (Feb 1937)"),
    ("ERAF.62.1.212", "102", "eraf_62_1_212_p102", "1937", "O. Ryastas closing letter to Frunze Raikom (23 Aug 1937)"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_page_lines(page_xml: str) -> list[str]:
    """Extract unmodified TextLine Unicode strings in ReadingOrder order."""
    root = ET.fromstring(page_xml)
    ns = ""
    if root.tag.startswith("{"):
        ns = root.tag.split("}")[0] + "}"
    order: dict[str, int] = {}
    ro = root.find(f".//{ns}ReadingOrder/{ns}OrderedGroup")
    if ro is not None:
        for rr in ro.findall(f"{ns}RegionRefIndexed"):
            order[rr.attrib["regionRef"]] = int(rr.attrib["index"])
    page_el = root.find(f"{ns}Page")
    if page_el is None:
        raise ValueError("Missing <Page> element in PAGE XML")
    regions: list[tuple[int, int, list[str]]] = []
    for idx, tr in enumerate(page_el.findall(f"{ns}TextRegion")):
        rid = tr.attrib.get("id", "")
        rord = order.get(rid, 10000 + idx)
        lines: list[str] = []
        for tl in tr.findall(f"{ns}TextLine"):
            te = tl.find(f"{ns}TextEquiv/{ns}Unicode")
            if te is not None and te.text is not None:
                val = unicodedata.normalize("NFC", te.text.strip())
                if val:
                    lines.append(val)
        if lines:
            regions.append((rord, idx, lines))
    regions.sort()
    return [ln for _, _, lns in regions for ln in lns]


def stage(parquet_path: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    if not parquet_path.exists():
        raise FileNotFoundError(f"Missing parquet file: {parquet_path}")
    actual_size = parquet_path.stat().st_size
    if actual_size != EXPECTED_PARQUET_SIZE:
        raise ValueError(
            f"Parquet size mismatch for {parquet_path}: got {actual_size}, expected {EXPECTED_PARQUET_SIZE}"
        )

    wanted_map = {(ais, pnum): (pid, era, note) for ais, pnum, pid, era, note in PAGES}
    found: dict[tuple[str, str], tuple[bytes, str, str]] = {}

    pf = pq.ParquetFile(parquet_path)
    for rg in range(pf.num_row_groups):
        t_meta = pf.read_row_group(rg, columns=["AIS_reference", "page_number", "document_title", "page"])
        ais_list = t_meta["AIS_reference"].to_pylist()
        pnum_list = t_meta["page_number"].to_pylist()
        idxs = [i for i, (a, p) in enumerate(zip(ais_list, pnum_list)) if (a, str(p)) in wanted_map]
        if not idxs:
            continue
        t_img = pf.read_row_group(rg, columns=["image"])
        imgs = t_img["image"].to_pylist()
        titles = t_meta["document_title"].to_pylist()
        pages_xml = t_meta["page"].to_pylist()
        for i in idxs:
            key = (ais_list[i], str(pnum_list[i]))
            if key in found:
                raise ValueError(f"Duplicate row for {key}")
            found[key] = (imgs[i]["bytes"], pages_xml[i], titles[i])

    missing = set(wanted_map.keys()) - set(found.keys())
    if missing:
        raise ValueError(f"Missing pages from parquet: {sorted(missing)}")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    collection = "National Archives of Estonia (Rahvusarhiiv) ArchXAI; HF Rahvusarhiiv/ru_handwriting_complete"
    licence = "CC0-1.0 (public domain; Rahvusarhiiv/ru_handwriting_complete dataset card)."
    convention = (
        "Unmodified Transkribus PAGE XML <TextLine>/<TextEquiv><Unicode> extraction in "
        "<ReadingOrder> order, NFC-normalized with blank lines dropped; zero scan-based edits. "
        "Post-1918 modern Russian orthography matches the ink (unlike pre-1918 EAA.* files in "
        "the same parquet, which normalize yat/decimal-i). Occasional archival transcriber typos "
        "retained verbatim; conservatively Tier 2 (external-human-unreviewed)."
    )
    contamination = (
        "Dataset created 2026-11-27 (last modified 2026-12-01), after the CHURRO-DS cutoff; "
        "verified via pinned CHURRO-DS streaming overlap audit. Note: Kansallisarkisto/"
        "cyrillic-large-handwritten was developed in the same ArchXAI project and should be "
        "treated as potentially exposed."
    )

    records: list[dict[str, Any]] = []
    for ais, pnum, page_id, era, note in PAGES:
        img_bytes, page_xml, doc_title = found[(ais, pnum)]
        img_path = pages_dir / f"{SOURCE}__{page_id}.jpg"
        txt_path = pages_dir / f"{SOURCE}__{page_id}.txt"
        img_path.write_bytes(img_bytes)

        with Image.open(img_path) as im:
            w, h = im.size

        lines = extract_page_lines(page_xml)
        if not lines:
            raise ValueError(f"No text lines extracted for {ais} p{pnum}")
        txt = "\n".join(lines) + "\n"
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rec = {
            "ais_reference": ais,
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": DATASET_URL,
            "era": era,
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_bytes(img_bytes),
            "image_url": PARQUET_URL,
            "item_url": f"https://ais.ra.ee/en/description-unit/search?refcode={ais}",
            "kind": "early 20th-century handwritten Russian civil cursive letters and statements",
            "language": "Russian",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "publish_image": False,
            "reference_title": f"{ais} p.{pnum} — {doc_title}: {note}",
            "reference_url": DATASET_URL,
            "script": "Cyrl",
            "source": SOURCE,
            "source_page": int(pnum),
            "stratum": STRATUM,
            "truth_chars": len(txt),
            "truth_lines": len(lines),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
        }
        records.append(rec)

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode(
            "utf-8"
        )
    )
    return {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(records),
        "total_chars": sum(r["truth_chars"] for r in records),
        "total_lines": sum(r["truth_lines"] for r in records),
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest": draw_digest,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--parquet",
        type=pathlib.Path,
        default=pathlib.Path.home()
        / "Library/Caches/ArchiveSuiteRehearsal/ru-hw-rahvusarhiiv-complete/Russian.parquet",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.parquet, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
