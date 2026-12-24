#!/usr/bin/env python3
"""Stage N242: Morawské Nowiny (Brno, 1848–1849), Czech mixed Antiqua/Fraktur newspaper.

Source: SKRIPTOR SSPT1 ground-truth deposit (Zenodo record 11218527, Katuščák et al., 2024).
Contains 20 distinct two-column pages of the revolutionary-era Moravian newspaper
*Morawské Nowiny* (ed. F. M. Klácel & A. W. Šembera; printer Karel Winiker, Brno),
combining Antiqua (imperial/parliamentary news) and Fraktur (Moravian/regional news)
columns on the same page with real archival show-through/bleed-through.

XML index mapping (1-based sorted XML list in page.zip):
  - PDF page = xml_index + 1 (title/cover page offset in SSPT1.pdf).
  - Included 20 distinct pages: 174, 175, 176, 205, 206, 245..258, 476.
  - Excluded duplicate: 477 (0.997 text similarity duplicate of 258).

CHURRO-DS overlap:
  SSPT1 is CHURRO-DS's `slovensky` subset (release cbeaba69). Freeze with
  `--allow-churro-overlap`, record the overlap explicitly, and exclude CHURRO-3B,
  every CHURRO-DS-trained model, and Transkribus model 78289.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from PIL import Image

STRATUM = "N242"
SOURCE_ID = "cs-sspt1-morawske-nowiny-1849"
DEFAULT_CACHE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/sk-skriptor-sspt1"
DEFAULT_STAGE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staged/N242"
PDF_NAME = "Copy_of_HTR_Train_Set_'SLOVAK_Supermodel_print&typewriter'.pdf"
PAGE_ZIP_NAME = "page.zip"

# 1-based indices into sorted *.xml entries of page.zip (pdf_page = xml_index + 1)
XML_INDICES = [174, 175, 176, 205, 206] + list(range(245, 259)) + [476]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_page_text(xml_bytes: bytes) -> tuple[str, int, str]:
    root = ET.fromstring(xml_bytes)
    m = re.match(r"\{([^}]+)\}", root.tag)
    pns = {"p": m.group(1)} if m else {}
    lines: list[str] = []
    for te in root.findall(".//p:TextLine/p:TextEquiv/p:Unicode", pns):
        if te.text:
            s = te.text.strip()
            if s:
                lines.append(unicodedata.normalize("NFC", s))
    md = root.find(".//p:TranskribusMetadata", pns)
    status = md.attrib.get("status", "") if md is not None else ""
    text = "\n".join(lines) + "\n"
    return text, len(lines), status


def extract_pdf_page_image(pdf_path: Path, pdf_page: int, out_dir: Path) -> tuple[Path, str]:
    with tempfile.TemporaryDirectory(prefix="sspt1_img_") as td:
        prefix = Path(td) / "img"
        subprocess.check_call(
            ["pdfimages", "-j", "-f", str(pdf_page), "-l", str(pdf_page), str(pdf_path), str(prefix)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        candidates = sorted(p for p in Path(td).iterdir() if p.is_file())
        if len(candidates) != 1:
            raise RuntimeError(f"PDF page {pdf_page}: expected 1 embedded image, got {len(candidates)}: {candidates}")
        src = candidates[0]
        ext = src.suffix.lower()
        if ext in (".jpg", ".jpeg"):
            out_ext = ".jpg"
            dst = out_dir / f"{SOURCE_ID}__p{pdf_page:03d}{out_ext}"
            dst.write_bytes(src.read_bytes())
        else:
            out_ext = ".png"
            dst = out_dir / f"{SOURCE_ID}__p{pdf_page:03d}{out_ext}"
            with Image.open(src) as im:
                im.save(dst, format="PNG")
        return dst, out_ext


def build_stage(cache_dir: Path, stage_dir: Path) -> None:
    pdf_path = cache_dir / PDF_NAME
    page_zip_path = cache_dir / PAGE_ZIP_NAME
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Missing PDF: {pdf_path}")
    if not page_zip_path.is_file():
        raise FileNotFoundError(f"Missing page.zip: {page_zip_path}")

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    pdf_sha = sha256_file(pdf_path)
    zip_sha = sha256_file(page_zip_path)
    src_meta_sha = sha256_bytes(f"{pdf_sha}:{zip_sha}:{XML_INDICES}".encode("utf-8"))

    pairs: list[dict] = []
    total_chars = 0
    total_lines = 0

    with zipfile.ZipFile(page_zip_path) as zf:
        xml_names = sorted(n for n in zf.namelist() if n.endswith(".xml"))
        if len(xml_names) != 483:
            raise RuntimeError(f"Expected 483 XML entries in page.zip, got {len(xml_names)}")

        for seq, xml_idx in enumerate(XML_INDICES, start=1):
            xml_name = xml_names[xml_idx - 1]
            pdf_page = xml_idx + 1
            page_id = f"p{pdf_page:03d}"

            xml_bytes = zf.read(xml_name)
            truth_text, n_lines, status = extract_page_text(xml_bytes)
            if status != "GT":
                raise RuntimeError(f"{xml_name}: expected status=GT, got {status!r}")
            if not truth_text.strip():
                raise RuntimeError(f"{xml_name}: empty transcription")

            img_path, _ = extract_pdf_page_image(pdf_path, pdf_page, pages_dir)
            with Image.open(img_path) as im:
                width, height = im.size

            txt_path = pages_dir / f"{SOURCE_ID}__{page_id}.txt"
            truth_bytes = truth_text.encode("utf-8")
            txt_path.write_bytes(truth_bytes)

            img_sha = sha256_file(img_path)
            truth_sha = sha256_bytes(truth_bytes)
            n_chars = len(truth_text.rstrip("\n"))

            total_chars += n_chars
            total_lines += n_lines

            row = {
                "stratum": STRATUM,
                "source": SOURCE_ID,
                "page_id": page_id,
                "source_page": seq,
                "image_file": f"pages/{img_path.name}",
                "truth_file": f"pages/{txt_path.name}",
                "image_sha256": img_sha,
                "truth_sha256": truth_sha,
                "width": width,
                "height": height,
                "truth_chars": n_chars,
                "truth_lines": n_lines,
                "source_metadata_sha256": src_meta_sha,
                "source_reference": f"SSPT1 page.zip:{xml_name}",
                "item_url": "https://zenodo.org/records/11218527?member=Morawske_Nowiny_1849",
                "image_url": "https://zenodo.org/records/11218527/files/SSPT1.pdf.zip",
                "reference_url": "https://zenodo.org/records/11218527/files/page.zip",
                "collection": (
                    "Morawské Nowiny (Brno, Dec 1848–Jan 1849; ed. F. M. Klácel & A. W. Šembera; "
                    "printer Karel Winiker)"
                ),
                "language": "Czech",
                "script": "Latn",
                "document_type": "newspaper",
                "document_date": "1848–1849",
                "era": "1848–1849 (19c mixed Antiqua/Fraktur newspaper)",
                "kind": (
                    "Two-column 1848–1849 Czech newspaper mixing Antiqua (imperial/parliamentary news) "
                    "and Fraktur (Moravian/regional news) on the same page"
                ),
                "publication_city": "Brno",
                "publication_country": "Czechia",
                "licence": (
                    "SSPT1 (Katuščák et al., 2024): record metadata says CC BY 4.0, its description also "
                    "says CC BY-NC-SA. The 1848–1849 newspaper is public domain."
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "track": "depth",
                "convention": (
                    "Line-level diplomatic transcription in PAGE region reading order from SKRIPTOR SSPT1 "
                    "(Transkribus status=GT): 19c Czech orthography (w, au, g) kept; U+00AC soft-hyphen "
                    "line-break markers preserved as deposited; Fraktur long s normalized to s/ss as transcribed. NFC."
                ),
                "contamination": (
                    "CHURRO-DS (release cbeaba69) holds SSPT1 in its `slovensky` subset, taken from this same "
                    "Zenodo 11218527 deposit; exclude CHURRO-3B (churro), every CHURRO-DS-trained model, and "
                    "Transkribus model 78289."
                ),
            }
            pairs.append(row)

    out_jsonl = stage_dir / "source-pairs.jsonl"
    out_jsonl.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in pairs) + "\n",
        encoding="utf-8",
    )

    meta = {
        "stratum": STRATUM,
        "audit": {
            "identifiers": r"slovensky/2386879|Morawské Nowiny|Morawske Nowiny|Winiker|Klácel|Šembera",
            "allow_churro_overlap": True,
        },
        "register": {
            "region": "central_eastern_europe",
            "era": "1750_1900",
            "medium": "newspaper",
            "period_detail": "1848–1849 (19c mixed Antiqua/Fraktur newspaper)",
            "script": "Latn",
            "languages": "Czech",
            "kind": "1848–1849 Czech two-column newspaper mixing Antiqua and Fraktur",
            "corpus": "extension",
            "countries": "CZ",
            "lat": 49.1951,
            "lon": 16.6068,
            "place": "Brno, Czechia",
            "precision": "provenance",
            "basis": "Published and printed in Brno (Moravia) by Karel Winiker, Dec 1848–Jan 1849",
            "coverage_assignment": {
                "tier": "1.b",
                "language_id": "cs",
                "language_name": "Czech",
                "slot_id": "cs-type-19c-newspaper",
            },
            "note": (
                "20 distinct two-column pages of Morawské Nowiny (Dec 1848–Jan 1849; PDF pp. 175–177, "
                "206–207, 246–259, 477; duplicate XML #477 excluded) from SKRIPTOR SSPT1 (Zenodo 11218527). "
                "Tier 2 reference (human Transkribus GT; independent proofreading undocumented and no peer-reviewed dataset paper)."
            ),
        },
        "gt_review": {
            "script": "n242_cs_sspt1_morawske_nowiny.py",
            "gt_origin": "external-human-unreviewed",
            "host": "zenodo.org",
            "publisher": "SSPT1 ground truth, Katuščák et al. (Zenodo record 11218527, 2024)",
            "url_field": "reference_url",
            "review_evidence": (
                "Tier 2: human transcription in Transkribus, PAGE XML marked GT, no documented review "
                "and no peer-reviewed dataset paper. All 20 distinct pages of the 1848–1849 Czech newspaper "
                "Morawské Nowiny in SSPT1 (XML #174–176, 205–206, 245–258, 476; PDF pp. = XML + 1; "
                "duplicate #477 excluded at 0.997 text similarity vs #258). Deterministic extraction of "
                "native 2048x3072 grayscale JPEG streams from SSPT1 PDF; no text amended. Spot-checked "
                "rendered PDF pp. 175, 256, 259, 477. CHURRO-DS slovensky subset overlap acknowledged; "
                "CHURRO-trained models and Transkribus 78289 excluded."
            ),
        },
        "summary": {
            "pages": len(pairs),
            "total_chars": total_chars,
            "total_lines": total_lines,
            "pdf_sha256": pdf_sha,
            "page_zip_sha256": zip_sha,
        },
    }
    meta_path = stage_dir / "freeze-meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Staged {len(pairs)} pages, {total_lines} lines, {total_chars} chars -> {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    build_stage(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
