#!/usr/bin/env python3
"""Deterministic extractor for N380 (15c Middle Low German Hanseatic assembly recesses).

Source:
  Hugging Face dataset `fgho/hanse-kurrent-xv` (MIT license, ungated), published by
  Forschungsstelle für die Geschichte der Hanse und des Ostseeraums (FGHO),
  European Hansemuseum Lübeck (citizen science project "Hanse.Quellen.Lesen!").
  Transcription guidelines: FGHO (2026), Zenodo https://doi.org/10.5281/zenodo.20746642

Selection (12 pages across 4 distinct recesses, 2 archives: Stralsund SAHST & Lübeck AHL):
  - 1476-05-28 Hanserezess, Lübeck Purificatio Mariä 1476 (SAHST Rep. 2, I 030): 3 pp.
  - 1485-04-18 Versammlung der wendischen Hansestädte zu Lübeck (AHL 105): 3 pp.
  - 1490-12-13 Versammlung der wendischen Hansestädte zu Lübeck (AHL 113): 3 pp.
  - 1492-03-14 Hanserezess, Lübeck Mittwoch nach Invocavit 1492 (SAHST Rep. 2, I 036): 3 pp.

Usage:
  uv run --with pyarrow --with pillow python3 n380_gml_hanse_xv.py \
      --input-dir ~/Library/Caches/ArchiveSuiteRehearsal/w52-hanse-xv \
      --stage-dir ~/Library/Caches/ArchiveSuiteRehearsal/w52-hanse-xv/stage
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import unicodedata
import xml.etree.ElementTree as ET

import pyarrow.parquet as pq
from PIL import Image

STRATUM = "N380"
SOURCE_ID = "gml-hanse-xv-recesses"
HF_REPO = "fgho/hanse-kurrent-xv"
HF_BASE_URL = f"https://huggingface.co/datasets/{HF_REPO}"

SELECTIONS: list[dict[str, object]] = [
    {
        "project": "1476-05-28_Hanserezess,_Lübeck_Purificatio_Mariä_1476_(SAHST_Rep__2,_I_030)",
        "date": "1476-05-28",
        "city": "Stralsund",
        "archive": "Stadtarchiv Stralsund (SAHST Rep. 2, I 030)",
        "title": "Hanserezess, Lübeck Purificatio Mariä 1476",
        "files": [
            ("p01", "1589279_0078_60131085.jpg"),
            ("p02", "1589279_0080_60131087.jpg"),
            ("p03", "1589279_0082_60131089.jpg"),
        ],
    },
    {
        "project": "1485-04-18_Versammlung_der_(wendischen)_Hansestädte_zu_Lübeck,_1485_Montag_nach_misericordia_domini_(April_18)_(AHL_105)",
        "date": "1485-04-18",
        "city": "Lübeck",
        "archive": "Archiv der Hansestadt Lübeck (AHL 105)",
        "title": "Versammlung der wendischen Hansestädte zu Lübeck, 1485",
        "files": [
            ("p04", "4639975_0001_80325542.jpg"),
            ("p05", "4639975_0002_80325543.jpg"),
            ("p06", "4639975_0004_80325546.jpg"),
        ],
    },
    {
        "project": "1490_12_Versammlung_der_(wendischen)_Hansestädte_zu_Lübeck,_1490_Lucie_(Dez__13)_(AHL_113)",
        "date": "1490-12-13",
        "city": "Lübeck",
        "archive": "Archiv der Hansestadt Lübeck (AHL 113)",
        "title": "Versammlung der wendischen Hansestädte zu Lübeck, 1490",
        "files": [
            ("p07", "3384747_0003_75436180.jpg"),
            ("p08", "3384747_0004_75436234.jpg"),
            ("p09", "3384747_0005_75436181.jpg"),
        ],
    },
    {
        "project": "1492-03-14_Hanserezess,_Lübeck_Mittwoch_nach_Invocavit_1492_(SAHST_Rep__2,_I_036)",
        "date": "1492-03-14",
        "city": "Stralsund",
        "archive": "Stadtarchiv Stralsund (SAHST Rep. 2, I 036)",
        "title": "Hanserezess, Lübeck Mittwoch nach Invocavit 1492",
        "files": [
            ("p10", "1588929_0002_60120551.jpg"),
            ("p11", "1588929_0005_60120554.jpg"),
            ("p12", "1588929_0007_60120556.jpg"),
        ],
    },
]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_pagexml_lines(xml_content: str) -> list[str]:
    """Extract non-empty TextLine Unicode strings ordered by ReadingOrder."""
    root = ET.fromstring(xml_content)
    ns_uri = root.tag.split("}")[0].strip("{") if "}" in root.tag else ""
    ns = {"p": ns_uri} if ns_uri else {}

    def findall(el: ET.Element, path: str) -> list[ET.Element]:
        return el.findall(path, ns) if ns else el.findall(path.replace("p:", ""))

    def find(el: ET.Element, path: str) -> ET.Element | None:
        return el.find(path, ns) if ns else el.find(path.replace("p:", ""))

    regions_by_id: dict[str, ET.Element] = {}
    for tr in findall(root, ".//p:TextRegion"):
        regions_by_id[tr.attrib.get("id", "")] = tr

    ordered_ids: list[str] = []
    ro = find(root, ".//p:ReadingOrder")
    if ro is not None:
        indexed: list[tuple[int, str]] = []
        for rr in findall(ro, ".//p:RegionRefIndexed"):
            indexed.append((int(rr.attrib.get("index", "0")), rr.attrib.get("regionRef", "")))
        indexed.sort(key=lambda item: item[0])
        ordered_ids = [rid for _, rid in indexed if rid in regions_by_id]
    for rid in regions_by_id:
        if rid not in ordered_ids:
            ordered_ids.append(rid)

    lines: list[str] = []
    for rid in ordered_ids:
        tr = regions_by_id[rid]
        for tl in findall(tr, "./p:TextLine"):
            u = find(tl, "./p:TextEquiv/p:Unicode")
            if u is not None and u.text:
                s = unicodedata.normalize("NFC", u.text.strip())
                if s:
                    lines.append(s)
    if not lines:
        raise ValueError("PageXML produced zero text lines")
    return lines


def build_stage(input_dir: Path, stage_dir: Path) -> None:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    total_lines = 0
    total_chars = 0

    for group in SELECTIONS:
        proj = str(group["project"])
        pq_path = input_dir / "data" / "train" / proj / "20260212_180729-0000.parquet"
        if not pq_path.is_file():
            raise FileNotFoundError(f"missing parquet shard: {pq_path}")
        shard_sha = _sha256_bytes(pq_path.read_bytes())
        table = pq.read_table(pq_path, columns=["filename", "project_name", "xml_content", "image"])
        by_fn = {table["filename"][i].as_py(): i for i in range(table.num_rows)}

        for ptag, fn in group["files"]:  # type: ignore[union-attr]
            if fn not in by_fn:
                raise KeyError(f"{fn} not found in {pq_path}")
            i = by_fn[fn]
            img_bytes: bytes = table["image"][i].as_py()["bytes"]
            xml_content: str = table["xml_content"][i].as_py()
            lines = extract_pagexml_lines(xml_content)
            text = "\n".join(lines) + "\n"
            for bad in ("□", "<TextLine", "<Unicode", "<?xml"):
                if bad in text:
                    raise ValueError(f"{ptag} ({fn}): unexpected marker {bad!r} in extracted text")

            with Image.open(io.BytesIO(img_bytes)) as im:
                width, height = im.size
                fmt = (im.format or "").upper()
            if fmt != "JPEG":
                raise ValueError(f"{ptag} ({fn}): expected JPEG, got {fmt}")

            page_id = f"{STRATUM}-{ptag}"
            stem = f"{SOURCE_ID}__{page_id}"
            img_out = pages_dir / f"{stem}.jpg"
            txt_out = pages_dir / f"{stem}.txt"
            txt_bytes = text.encode("utf-8")
            img_out.write_bytes(img_bytes)
            txt_out.write_bytes(txt_bytes)

            row: dict[str, object] = {
                "stratum": STRATUM,
                "source": SOURCE_ID,
                "page_id": page_id,
                "source_filename": fn,
                "source_project": proj,
                "source_parquet_sha256": shard_sha,
                "archive": group["archive"],
                "document_title": group["title"],
                "document_date": group["date"],
                "holding_city": group["city"],
                "publication_city": "Lübeck",
                "publication_country": "Germany",
                "language": "Middle Low German",
                "script": "Latn",
                "era": "1476–1492 (late 15th-century Hanseatic assembly recesses)",
                "era_bucket": "1400_1499",
                "document_type": "Late medieval Hanseatic chancery assembly minutes (Hanserezesse) in Gothic Bastarda cursive",
                "kind": "15th-century Middle Low German Hanseatic assembly recesses (Hanserezesse, 1476–1492)",
                "collection": "FGHO / Hanse.Quellen.Lesen! (Transkribus PageXML)",
                "data_source": (
                    f"fgho/hanse-kurrent-xv (MIT license) — Transkribus PageXML transcriptions from "
                    f"Forschungsstelle für die Geschichte der Hanse und des Ostseeraums (FGHO), "
                    f"extracted deterministically by n380_gml_hanse_xv.py."
                ),
                "convention": (
                    "Transkribus PageXML TextLine Unicode ordered by ReadingOrder RegionRefIndexed; "
                    "NFC-normalized; soft line-break hyphenation mark '¬' preserved diplomatically "
                    "per FGHO Transkriptionsrichtlinien (doi:10.5281/zenodo.20746642)."
                ),
                "licence": "MIT (fgho/hanse-kurrent-xv); original 15th-century manuscripts in public domain",
                "licence_permits_images": True,
                "publish_image": False,
                "image_url": f"{HF_BASE_URL}/tree/main/data/train",
                "reference_url": HF_BASE_URL,
                "item_url": HF_BASE_URL,
                "work_url": "https://doi.org/10.5281/zenodo.20746642",
                "width": width,
                "height": height,
                "image_sha256": _sha256_bytes(img_bytes),
                "truth_sha256": _sha256_bytes(txt_bytes),
                "truth_lines": len(lines),
                "truth_chars": len(text) - 1,
                "contamination": (
                    "Pending freeze_stratum.py CHURRO-DS audit. Temporally distinct from "
                    "fgho/trocr-hanseXVI-kurrent (16c) and fgho/trocr-hanseXVII-kurrent (17c)."
                ),
            }
            rows.append(row)
            total_lines += len(lines)
            total_chars += len(text) - 1

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    print(json.dumps({
        "status": "ok",
        "stratum": STRATUM,
        "pages": len(rows),
        "total_lines": total_lines,
        "total_chars": total_chars,
        "stage_dir": str(stage_dir),
    }, indent=2, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-hanse-xv",
    )
    parser.add_argument(
        "--stage-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-hanse-xv/stage",
    )
    args = parser.parse_args()
    build_stage(args.input_dir, args.stage_dir)


if __name__ == "__main__":
    main()
