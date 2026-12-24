#!/usr/bin/env python3
"""Stage L144: 1926–1927 Corsican printed books (Stamparia di a Muvra, Ajaccio).

Source: PSL-Chartes-HTR-Students/HN2021-OCR-Poesie-Corse (École nationale des
chartes, CC BY 4.0), pinned to commit a87cc1221ec88188478e189d0f3e27ecc6bb3b8c.
- 27 substantial pages (>=200 chars) of Saveriu Malaspina (Ageniu Grimaldi),
  *A nostra Santa Fede — Catechismu Corsu* (Ajaccio: Stamparia di a Muvra, 1926),
  a non-scriptural Corsican autonomist political tract in question-and-answer form.
- 9 pure Corsican verse pages of Petru Rocca, *Pontenôvu* (Ajaccio: Stamparia di
  a Muvra, 1927), excluding French prose pages (pp. 9–14, 25) and the Italian
  poem page (p. 23).

Reads already-fetched PNG/JPG scans and ALTO XML files from local cache
directories (fetched via Agent Manager `fetch-job`), normalizes Unicode to NFC,
maps SegmOnto line-break `¬` to the printed `-`, and writes `source-pairs.jsonl`
plus `pages/` for `freeze_stratum.py`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image

STRATUM = "L144"
SOURCE = "enc-ocr-corse-1926-1927"
REPO_COMMIT = "a87cc1221ec88188478e189d0f3e27ecc6bb3b8c"
RAW_BASE = (
    f"https://raw.githubusercontent.com/PSL-Chartes-HTR-Students/"
    f"HN2021-OCR-Poesie-Corse/{REPO_COMMIT}"
)
ITEM_URL = (
    "https://github.com/PSL-Chartes-HTR-Students/HN2021-OCR-Poesie-Corse"
    f"/tree/{REPO_COMMIT}"
)

CATECHISMU_PAGES = [
    11, 12, 13, 14, 15, 16, 17,
    19, 20, 21, 22, 23, 24,
    26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38,
    40,
]

PONTENOVU_STEMS = [
    ("15_cd54d_default", 15),
    ("16_d037d_default", 16),
    ("17_f0e12_default", 17),
    ("18_56d3a_default", 18),
    ("19_a96e9_default", 19),
    ("20_0e716_default", 20),
    ("21_0b362_default", 21),
    ("22_3065b_default", 22),
    ("24_4a417_default", 24),
]

CONVENTION = (
    "Single page of 1926–1927 Corsican letterpress print (Stamparia di a Muvra, Ajaccio). "
    "Human-transcribed and quality-controlled ALTO XML (École nationale des chartes, SegmOnto). "
    "Page numbers and all printed lines kept in reading order; Unicode NFC; SegmOnto line-break "
    "'¬' mapped to printed '-'."
)

CONTAMINATION = (
    "Original upstream CC BY 4.0 deposit (PSL-Chartes-HTR-Students/HN2021-OCR-Poesie-Corse, "
    f"commit {REPO_COMMIT}). Model-scoped contamination: this deposit appears in CHURRO-DS as "
    "subset hn-pontenovu and in small-models-for-glam/kraken-ppocrv6-medium; exclude CHURRO-3B "
    "and any model trained on CHURRO-DS or OCR Corse. Images stay outside the published repo "
    "(publish_image: false)."
)

LICENCE = (
    "CC BY 4.0 (PSL-Chartes-HTR-Students/HN2021-OCR-Poesie-Corse, "
    "École nationale des chartes; historical 1926–1927 Corsican prints)."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def extract_alto_text(xml_path: Path) -> str:
    root = ET.parse(xml_path).getroot()
    lines: list[str] = []
    for tl in root.iter():
        if tl.tag.endswith("TextLine"):
            words = [
                el.attrib.get("CONTENT", "")
                for el in tl
                if el.tag.endswith("String")
            ]
            line = " ".join(w for w in words if w).strip()
            if line:
                line = unicodedata.normalize("NFC", line).replace("¬", "-")
                lines.append(line)
    return "\n".join(lines).strip() + "\n"


def build_stage(
    catechismu_dir: Path,
    pontenovu_dir: Path,
    stage_dir: Path,
) -> list[dict]:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    def add_page(
        *,
        img_src: Path,
        xml_src: Path,
        page_id: str,
        source_page: int,
        collection: str,
        doc_date: str,
        kind: str,
        rel_img: str,
        rel_xml: str,
    ) -> None:
        if not img_src.is_file():
            raise FileNotFoundError(f"missing image: {img_src}")
        if not xml_src.is_file():
            raise FileNotFoundError(f"missing ALTO XML: {xml_src}")
        ext = img_src.suffix.lower()
        dst_img = pages_dir / f"{SOURCE}__{page_id}{ext}"
        dst_txt = pages_dir / f"{SOURCE}__{page_id}.txt"
        shutil.copy2(img_src, dst_img)
        text = extract_alto_text(xml_src)
        if len(text.strip()) < 200:
            raise ValueError(f"{page_id}: extracted text too short ({len(text.strip())} chars)")
        dst_txt.write_text(text, encoding="utf-8")
        with Image.open(dst_img) as im:
            width, height = im.size
        img_sha = sha256_file(dst_img)
        txt_sha = sha256_file(dst_txt)
        xml_sha = sha256_file(xml_src)
        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": page_id,
                "source_page": source_page,
                "collection": collection,
                "language": "Corsican",
                "script": "Latn",
                "era": "1926–1927 (Corsican letterpress books)",
                "document_date": doc_date,
                "document_type": "printed book",
                "kind": kind,
                "publication_city": "Ajaccio",
                "publication_country": "France",
                "width": width,
                "height": height,
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "truth_chars": len(text.strip()),
                "truth_lines": len(text.strip().splitlines()),
                "image_url": f"{RAW_BASE}/{rel_img}",
                "reference_url": f"{RAW_BASE}/{rel_xml}",
                "item_url": ITEM_URL,
                "source_reference": f"{rel_xml}@{REPO_COMMIT[:12]}",
                "source_metadata_sha256": xml_sha,
                "licence": LICENCE,
                "licence_permits_images": True,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
            }
        )

    for pno in CATECHISMU_PAGES:
        stem = f"catechismu-corsu.pdf_page_{pno}"
        add_page(
            img_src=catechismu_dir / f"{stem}.png",
            xml_src=catechismu_dir / f"{stem}.xml",
            page_id=f"catechismu-p{pno:02d}",
            source_page=pno,
            collection="A nostra Santa Fede — Catechismu Corsu (Saveriu Malaspina, 1926)",
            doc_date="1926",
            kind="Corsican printed political tract, Ajaccio (1926)",
            rel_img=f"data/CatechismuCorsu/{stem}.png",
            rel_xml=f"data/CatechismuCorsu/{stem}.xml",
        )

    for stem, pno in PONTENOVU_STEMS:
        add_page(
            img_src=pontenovu_dir / f"{stem}.jpg",
            xml_src=pontenovu_dir / f"{stem}.xml",
            page_id=f"pontenovu-p{pno:02d}",
            source_page=pno,
            collection="Pontenôvu (Petru Rocca, 1927)",
            doc_date="1927",
            kind="Corsican printed verse collection, Ajaccio (1927)",
            rel_img=f"data/Pontenovu/{stem}.jpg",
            rel_xml=f"data/Pontenovu/{stem}.xml",
        )

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--catechismu-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/corse-catechismu",
    )
    parser.add_argument(
        "--pontenovu-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/corse-pontenovu",
    )
    parser.add_argument(
        "--stage",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/stage-L144",
    )
    args = parser.parse_args()
    rows = build_stage(args.catechismu_dir, args.pontenovu_dir, args.stage)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(json.dumps({"stratum": STRATUM, "pages": len(rows), "chars": total_chars, "lines": total_lines}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
