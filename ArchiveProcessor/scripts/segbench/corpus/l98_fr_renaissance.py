#!/usr/bin/env python3
"""Stage L98: 15c–16c French Renaissance archival cursive & correspondence (20 pp.).

Sources (all pinned to exact GitHub commits, original untouched archival images):
1. HTR-United/CREMMA-MSS-16 @ fcc972941bd9a13a0344a97a503c64c6fad14d3c (CC BY 4.0)
   7 pp. of 16c French royal/diplomatic letters (recueil-de-lettres-originales).
   CHURRO-DS cbeaba69 dev (f196) and test (f141) pages are strictly excluded.
   The 7 included pages (f53, f57, f84, f97, f132, f165, f195) occur only in
   CHURRO-DS train-00054-of-00101; exclude CHURRO-3B / CHURRO-DS-trained models
   from scoring on L98.
2. PSL-Chartes-HTR-Students/HN2021-ChateauChavigny @ 033b0193fa3709e4e9e674fefbe48bc0a96f8bf2 (CC BY 4.0)
   4 pp. (2, 3, 4, 5) of the 1568–1569 Touraine judicial inquest (Temoignage du
   pillage du Chateau de Chavigny, Lerne, near Chinon; ENC, QC Simon Gabay).
   CHURRO-DS cbeaba69 dev (1) and test (6) pages are strictly excluded.
   The 4 included pages occur only in CHURRO-DS train-00055-of-00101.
3. pippaJeanne/HTR-Jean-Calvin @ 28288fd40d3a81bd08a461dc6d2f0acf3cc37e75 (CC BY-SA 4.0)
   9 pp. of Jean Calvin's 16c French handwritten correspondence (1541–1564,
   Bibliotheque de Geneve Ms. fr. 194, Ms. fr. 196). Personal correspondence,
   not Scripture. Completely absent from CHURRO-DS cbeaba69 (0 hits).
   Skips ms_fr_0194_f008v (3-line fold back), SeigNeuch1541 (16 lines),
   ms_lat_107_f035r (low-res/mixed), and heavy-strikethrough fullSizeImage-3/6/7.

Fills Tier 1.a slot `fr-hw-renaissance-financiere` (French 9/10 -> 10/10).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from PIL import Image

STRATUM = "L98"
PRIMARY_SLOT = "fr-hw-renaissance-financiere"

CREMMA16_SHA = "fcc972941bd9a13a0344a97a503c64c6fad14d3c"
CHAVIGNY_SHA = "033b0193fa3709e4e9e674fefbe48bc0a96f8bf2"
CALVIN_SHA = "28288fd40d3a81bd08a461dc6d2f0acf3cc37e75"

CREMMA16_PAGES = ["f53", "f57", "f84", "f97", "f132", "f165", "f195"]
CHAVIGNY_PAGES = ["2", "3", "4", "5"]
CALVIN_PAGES = [
    ("ManTest1.pdf_page_1", "ManTest1.pdf_page_1.png", "1541–1564", "Instructions données à Viret (Neuchâtel)"),
    ("MmeFallais1543", "MmeFallais1543.jpeg", "1543-10-14", "Calvin à Mme de Falais (14 oct. 1543)"),
    ("MmeFallais1543_01", "MmeFallais1543_01.jpeg", "1543", "Calvin à Mme de Falais (f. 2)"),
    ("fullSizeImage-4", "fullSizeImage-4.jpeg", "1540s–1550s", "Calvin à Madame de Ferrare (f. 2)"),
    ("fullSizeImage-5", "fullSizeImage-5.jpeg", "1540s–1550s", "Calvin à Madame de Ferrare (f. 3)"),
    ("fullSizeImage-8", "fullSizeImage-8.jpeg", "1540s–1550s", "Calvin à Madame de Ferrare (f. 6)"),
    ("ms_fr_0194_f007r", "ms_fr_0194_f007r.jpg", "1544-06-24", "Calvin à Jacques le Franc / M. de Falais (BGE Ms. fr. 194 f. 7r)"),
    ("ms_fr_0194_f007v", "ms_fr_0194_f007v.jpg", "1544-06-24", "Calvin à Jacques le Franc / M. de Falais (BGE Ms. fr. 194 f. 7v)"),
    ("ms_fr_0194_f008r", "ms_fr_0194_f008r.jpg", "1544-06-24", "Calvin à Jacques le Franc / M. de Falais (BGE Ms. fr. 194 f. 8r)"),
]


def extract_alto_lines(xml_path: Path) -> tuple[str, int]:
    """Extract ALTO XML TextLine/String CONTENT in document order, NFC-normalized."""
    root = ET.parse(xml_path).getroot()
    lines: list[str] = []
    for tl in root.iter():
        if tl.tag.endswith("TextLine"):
            parts: list[str] = []
            for s in tl.iter():
                if s.tag.endswith("String"):
                    content = s.attrib.get("CONTENT", "")
                    if content:
                        parts.append(content)
            if parts:
                line = " ".join(parts).strip()
                if line:
                    lines.append(line)
    text = unicodedata.normalize("NFC", "\n".join(lines) + ("\n" if lines else ""))
    return text, len(lines)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _check_unicode(text: str, page_id: str) -> None:
    pua = sum(1 for c in text if 0xE000 <= ord(c) <= 0xF8FF)
    fffd = text.count("\ufffd")
    if pua or fffd:
        raise ValueError(f"{page_id}: invalid Unicode detected (pua={pua}, fffd={fffd})")
    if not text.strip():
        raise ValueError(f"{page_id}: empty ground truth text")


def _stage_one(
    pages_dir: Path,
    *,
    source: str,
    page_id: str,
    image_path: Path,
    xml_path: Path,
    out_ext: str,
    extra: dict[str, Any],
) -> dict[str, Any]:
    text, nlines = extract_alto_lines(xml_path)
    _check_unicode(text, page_id)
    out_img = pages_dir / f"{source}__{page_id}{out_ext}"
    out_txt = pages_dir / f"{source}__{page_id}.txt"
    shutil.copy2(image_path, out_img)
    txt_bytes = text.encode("utf-8")
    out_txt.write_bytes(txt_bytes)
    with Image.open(out_img) as im:
        width, height = im.size
    row: dict[str, Any] = {
        "stratum": STRATUM,
        "source": source,
        "page_id": page_id,
        "language": "French",
        "script": "Latn",
        "doc_type": "handwriting",
        "primary_slot": PRIMARY_SLOT,
        "gt_origin": "external-human-verified",
        "image_sha256": _sha256_file(out_img),
        "truth_sha256": _sha256_bytes(txt_bytes),
        "truth_lines": nlines,
        "truth_chars": len(text),
        "width": width,
        "height": height,
        "publish_image": False,
        "licence_permits_images": True,
    }
    row.update(extra)
    return row


def stage_l98(repos_root: Path, stage_dir: Path, audit_out: Path) -> list[dict[str, Any]]:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    convention_note = (
        "20 pages of 16th-century French Renaissance archival cursive, judicial inquest, and "
        "correspondence across 3 human-verified eScriptorium ALTO-XML deposits: "
        "(1) HTR-United/CREMMA-MSS-16 (7 pp., diplomatic abbreviations preserved: long-s, ꝑ, ꝙ, ⁊), "
        "(2) PSL-Chartes-HTR-Students/HN2021-ChateauChavigny (4 pp., ENC, bracketed expansions [dict]/[ent] and [?] uncertainties), "
        "(3) pippaJeanne/HTR-Jean-Calvin (9 pp., BGE correspondence, diplomatic long-s and nasal macrons). "
        "All TextLine/String CONTENT lines joined in document order, NFC-normalized; 0 PUA, 0 U+FFFD."
    )
    contamination_note = (
        "Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py. "
        "CHURRO-DS dev/test pages strictly excluded (cremma-mss-16 f196 dev & f141 test; "
        "hn-chavigny 1 dev & 6 test). The 11 included CREMMA-MSS-16 (7) and ChateauChavigny (4) "
        "pages occur in CHURRO-DS train-00054/00055-of-00101; HTR-Jean-Calvin (9 pp.) has 0 hits. "
        "Exclude CHURRO-3B and any CHURRO-DS-trained model from scoring on L98."
    )

    # 1. CREMMA-MSS-16 (7 pp.)
    cremma_base = repos_root / "CREMMA-MSS-16" / "data" / "recueil-de-lettres-originales"
    for stem in CREMMA16_PAGES:
        rows.append(
            _stage_one(
                pages_dir,
                source="cremma-mss-16",
                page_id=f"l98-cremma16-{stem}",
                image_path=cremma_base / f"{stem}.jpeg",
                xml_path=cremma_base / f"{stem}.xml",
                out_ext=".jpg",
                extra={
                    "collection": "HTR-United/CREMMA-MSS-16 — Recueil de lettres originales (16c French, BnF/CREMMA)",
                    "kind": "16c French royal/diplomatic letters (gothique cursive / financière)",
                    "era": "1500–1599 (16c French Renaissance chancery/diplomatic correspondence)",
                    "document_date": "16c (1500–1599)",
                    "publication_city": "Paris",
                    "publication_country": "France",
                    "licence": "CC BY 4.0 (HTR-United/CREMMA-MSS-16; Clérice, Chagué & Mazoue)",
                    "edition_url": "https://github.com/HTR-United/CREMMA-MSS-16",
                    "paper_url": "https://github.com/HTR-United/CREMMA-MSS-16",
                    "item_url": f"https://github.com/HTR-United/CREMMA-MSS-16/blob/{CREMMA16_SHA}/data/recueil-de-lettres-originales/{stem}.xml",
                    "reference_url": f"https://raw.githubusercontent.com/HTR-United/CREMMA-MSS-16/{CREMMA16_SHA}/data/recueil-de-lettres-originales/{stem}.xml",
                    "source_filename": f"data/recueil-de-lettres-originales/{stem}.xml",
                    "source_page": f"recueil-de-lettres-originales {stem}",
                    "source_work": "CREMMA-MSS-16: Recueil de lettres originales (16c)",
                    "convention": convention_note,
                    "contamination": contamination_note,
                },
            )
        )

    # 2. ChateauChavigny (4 pp.)
    chav_base = repos_root / "ChateauChavigny" / "data"
    for stem in CHAVIGNY_PAGES:
        rows.append(
            _stage_one(
                pages_dir,
                source="enc-chateau-chavigny",
                page_id=f"l98-chavigny-{stem}",
                image_path=chav_base / f"{stem}.JPG",
                xml_path=chav_base / f"{stem}.xml",
                out_ext=".jpg",
                extra={
                    "collection": "PSL-Chartes-HTR-Students/HN2021-ChateauChavigny — Témoignage du pillage du Château de Chavigny (1568–1569, ENC)",
                    "kind": "16c French judicial inquest register (Touraine, gothique cursive / financière)",
                    "era": "1568–1569 (French Wars of Religion judicial deposition register)",
                    "document_date": "1568–1569",
                    "publication_city": "Lerné / Chinon (Touraine)",
                    "publication_country": "France",
                    "licence": "CC BY 4.0 (PSL-Chartes-HTR-Students/HN2021-ChateauChavigny; Pascual, Franchet d'Espèrey & Gabay)",
                    "edition_url": "https://github.com/PSL-Chartes-HTR-Students/HN2021-ChateauChavigny",
                    "paper_url": "https://github.com/PSL-Chartes-HTR-Students/HN2021-ChateauChavigny",
                    "item_url": f"https://github.com/PSL-Chartes-HTR-Students/HN2021-ChateauChavigny/blob/{CHAVIGNY_SHA}/data/{stem}.xml",
                    "reference_url": f"https://raw.githubusercontent.com/PSL-Chartes-HTR-Students/HN2021-ChateauChavigny/{CHAVIGNY_SHA}/data/{stem}.xml",
                    "source_filename": f"data/{stem}.xml",
                    "source_page": f"Château de Chavigny register opening {stem}",
                    "source_work": "Témoignage du pillage du Château de Chavigny (1568–1569)",
                    "convention": convention_note,
                    "contamination": contamination_note,
                },
            )
        )

    # 3. HTR-Jean-Calvin (9 pp.)
    calv_base = repos_root / "HTR-Jean-Calvin" / "GroundTruth"
    for stem, img_name, doc_date, label in CALVIN_PAGES:
        safe_id = stem.replace(".", "_")
        ext = ".png" if img_name.lower().endswith(".png") else ".jpg"
        rows.append(
            _stage_one(
                pages_dir,
                source="htr-jean-calvin",
                page_id=f"l98-calvin-{safe_id}",
                image_path=calv_base / img_name,
                xml_path=calv_base / f"{stem}.xml",
                out_ext=ext,
                extra={
                    "collection": "pippaJeanne/HTR-Jean-Calvin — Correspondance française de Jean Calvin (1538–1564, BGE Ms. fr. 194/196)",
                    "kind": "16c French handwritten correspondence (Renaissance cursive)",
                    "era": "1541–1564 (16c French Renaissance correspondence, Geneva)",
                    "document_date": doc_date,
                    "publication_city": "Geneva",
                    "publication_country": "Switzerland",
                    "licence": "CC BY-SA 4.0 (pippaJeanne/HTR-Jean-Calvin; Yanet Hernández Pedraza)",
                    "edition_url": "https://github.com/pippaJeanne/HTR-Jean-Calvin",
                    "paper_url": "https://lettres-calvin.netlify.app",
                    "item_url": f"https://github.com/pippaJeanne/HTR-Jean-Calvin/blob/{CALVIN_SHA}/GroundTruth/{stem}.xml",
                    "reference_url": f"https://raw.githubusercontent.com/pippaJeanne/HTR-Jean-Calvin/{CALVIN_SHA}/GroundTruth/{stem}.xml",
                    "source_filename": f"GroundTruth/{stem}.xml",
                    "source_page": label,
                    "source_work": f"Correspondance française de Jean Calvin — {label}",
                    "convention": convention_note,
                    "contamination": contamination_note,
                },
            )
        )

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )

    meta = {
        "stratum": STRATUM,
        "churro_audit": {
            "allow_churro_overlap": True,
            "require_heldout_perceptual": True,
            "language": "French",
            "identifiers": "cremma-mss-16|recueil-de-lettres-originales|chavigny|calvin|ms_fr_0194|ms_fr_194|ms_lat_107|fallais|neuch",
            "audit_out": str(audit_out),
        },
        "gt_review": {
            "gt_origin": "external-human-verified",
            "host": "raw.githubusercontent.com",
            "url_field": "reference_url",
            "publisher": "HTR-United / CREMMA, École nationale des chartes (PSL-Chartes-HTR-Students), and Lettres de Calvin (Yanet Hernández Pedraza)",
            "notes": (
                "20 pages of 16c French Renaissance archival cursive, judicial inquest, and correspondence: "
                "CREMMA-MSS-16 @ fcc97294 (7 pp., CC BY 4.0, CHURRO-DS train-only), "
                "HN2021-ChateauChavigny @ 033b0193 (4 pp., CC BY 4.0, CHURRO-DS train-only), "
                "HTR-Jean-Calvin @ 28288fd4 (9 pp., CC BY-SA 4.0, 0 CHURRO-DS hits). "
                "CHURRO-DS dev/test pages strictly excluded."
            ),
            "script": "l98_fr_renaissance.py",
        },
        "register": {
            "region": "west_europe_americas",
            "era": "1500_1750",
            "medium": "handwriting",
            "period_detail": "1500–1599 (16c Renaissance archival cursive, judicial inquest & correspondence)",
            "script": "Latin",
            "languages": "French",
            "kind": "16c French Renaissance archival cursive, judicial inquest & correspondence",
            "corpus": "extension",
            "note": (
                "20 pp. across CREMMA-MSS-16 (7 pp., @ fcc97294), ENC HN2021-ChateauChavigny "
                "(4 pp., 1568–1569 Touraine, @ 033b0193), and HTR-Jean-Calvin (9 pp., 1541–1564 Geneva, "
                "@ 28288fd4). CHURRO-DS dev/test strictly excluded; exclude CHURRO-3B from scoring."
            ),
            "countries": "FR,CH",
            "lat": 48.8566,
            "lon": 2.3522,
            "place": "Paris / Lerné (Touraine) / Geneva",
            "precision": "regional_anchor",
            "basis": "Multi-repository 16c French holdings: BnF/CREMMA (Paris), Château de Chavigny inquest (Lerné, Touraine), and Bibliothèque de Genève (Geneva).",
            "coverage_assignment": {
                "tier": "1.a",
                "language_id": "fr",
                "language_name": "French",
                "primary_slot": PRIMARY_SLOT,
                "secondary_slots": [],
                "modality": "handwriting",
                "script": "Latn",
                "notes": (
                    "20 pp. across CREMMA-MSS-16 (7), ENC HN2021-ChateauChavigny (4), "
                    "and HTR-Jean-Calvin (9). Fills French 10/10 in Tier 1.a."
                ),
            },
        },
    }
    meta_path = stage_dir / "freeze-meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description="Stage L98 16c French Renaissance archival cursive stratum.")
    ap.add_argument("--repos-root", type=Path, required=True)
    ap.add_argument("--stage", type=Path, required=True)
    ap.add_argument("--audit-out", type=Path, required=True)
    args = ap.parse_args()
    rows = stage_l98(args.repos_root, args.stage, args.audit_out)
    total_lines = sum(r["truth_lines"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {STRATUM}: {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {args.stage}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
