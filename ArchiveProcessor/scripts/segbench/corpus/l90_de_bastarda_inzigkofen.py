#!/usr/bin/env python3
"""Stage 20 held-out 15c German Bastarda codex pages from SBB Ms. germ. fol. 1045.

Source: Transcriptions from medieval manuscripts related to the Augustinian canonesses
in Inzigkofen (Eichenberger, Nicole; Staatsbibliothek zu Berlin, 2025-12-18;
DOI: 10.5281/zenodo.17978574, CC BY 4.0).

All 20 selected pages are consecutive single-region Bastarda folios (fol. 2v–12r,
SBB digital images 8–27, 0-indexed ZIP stems 7..26) written by Jos von Pfullendorf
(town clerk of Rottweil, d. ca. 1430) containing *Das Buch mit den farbigen
Tuchblättern der Beatrix von Inzigkofen* — a non-scriptural didactic vernacular
German dialogue composed for his daughter Beatrix in the Inzigkofen convent.
Image 7 (0-indexed 6, fol. 2r) is excluded because it carries a modern red library
stamp and handwritten shelfmark/number headers.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

STRATUM = "L90"
SOURCE = "sbb-inzigkofen-de-bastarda"
ZENODO_RECORD_ID = "17978574"
DOI_URL = f"https://doi.org/10.5281/zenodo.{ZENODO_RECORD_ID}"
RECORD_URL = f"https://zenodo.org/records/{ZENODO_RECORD_ID}"
ZIP_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}/files/Ms_germ_fol_1045.zip/content"
ZIP_MD5 = "af7dc987870f057127f5b90b191300dc"
SBB_RESOLVER = "https://resolver.staatsbibliothek-berlin.de/SBB0000B5C500000000"

# 20 consecutive single-region Bastarda folios: 0-indexed 7..26 (SBB images 8..27, fol. 2v..12r)
SELECTED_INDICES: tuple[int, ...] = tuple(range(7, 27))

PAGE_NS = {"p": "http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"}

FIELDS = {
    "stratum": STRATUM,
    "source": SOURCE,
    "collection": (
        "Staatsbibliothek zu Berlin, Ms. germ. fol. 1045 (Inzigkofen convent, Swabia); "
        "Nicole Eichenberger (2025-12-18), Zenodo 17978574 (DOI 10.5281/zenodo.17978574)."
    ),
    "language": "German",
    "script": "Latn",
    "era": "c. 1420–1430 (15th-century Early New High German Bastarda)",
    "kind": "15th-century German vernacular didactic codex (Bastarda, Jos von Pfullendorf)",
    "licence": "CC BY 4.0 (DOI 10.5281/zenodo.17978574)",
    "edition_url": RECORD_URL,
    "paper_url": DOI_URL,
    "publication_city": "Rottweil / Inzigkofen (Swabia)",
    "publication_country": "Germany",
    "publish_image": False,
    "licence_permits_images": True,
    "doc_type": "handwriting",
    "gt_origin": "external-human-verified",
    "primary_slot": "de-hw-late-medieval-bastarda",
    "convention": (
        "20 consecutive single-region Bastarda folios (fol. 2v–12r, SBB images 8–27, 0-indexed 7–26) "
        "from Staatsbibliothek zu Berlin Ms. germ. fol. 1045 (*Das Buch mit den farbigen Tuchblättern "
        "der Beatrix von Inzigkofen*, written by Jos von Pfullendorf, d. ca. 1430). Graphematic "
        "PAGE-XML transcriptions from eScriptorium with intellectual quality control by Nicole "
        "Eichenberger (SBB, 2025-12-18, CC BY 4.0). Preserves long-s (ſ, ẜ), round s, i/j, u/v, "
        "combining superscript letters (ͤ ͦ) and diacritics, middle dots, pilcrows, and medieval "
        "abbreviations (ꝯ, combining macron). NFC-normalized; zero PUA codepoints; zero bracketed gaps. "
        "Image 7 (fol. 2r) excluded due to modern library stamp and shelfmark header."
    ),
    "contamination": (
        "Published 2025-12-18 on Zenodo (DOI 10.5281/zenodo.17978574), after CHURRO-DS. Audited against "
        "pinned CHURRO-DS cbeaba69 via churro_audit_stream.py (see l90-de-bastarda-inzigkofen-churro-audit.json). "
        "Exclude any model trained or fine-tuned on Zenodo 17978574 / 17979054 (Inzigkofen HTR models) "
        "or SBB Ms. germ. fol. 1045 from scoring on L90."
    ),
}


def folio_label(idx: int) -> str:
    """Map 0-indexed ZIP page index (6=fol. 2r, 7=fol. 2v, ...) to folio label."""
    offset = idx - 6
    fol_num = 2 + (offset // 2)
    side = "r" if (offset % 2 == 0) else "v"
    return f"fol. {fol_num}{side}"


def parse_page_xml(xml_bytes: bytes) -> tuple[list[str], int, int, str]:
    root = ET.fromstring(xml_bytes)
    lines: list[str] = []
    for tl in root.findall(".//p:TextLine", PAGE_NS):
        u = tl.find("./p:TextEquiv/p:Unicode", PAGE_NS)
        if u is not None and u.text is not None:
            cleaned = unicodedata.normalize("NFC", u.text.strip())
            if cleaned:
                lines.append(cleaned)
    page = root.find(".//p:Page", PAGE_NS)
    w = int(page.attrib.get("imageWidth", 0)) if page is not None else 0
    h = int(page.attrib.get("imageHeight", 0)) if page is not None else 0
    meta = root.find(".//p:Metadata", PAGE_NS)
    ext_ref = meta.attrib.get("externalRef", "") if meta is not None else ""
    return lines, w, h, ext_ref


def stage(cache_dir: Path, stage_dir: Path) -> dict:
    zip_path = cache_dir / "Ms_germ_fol_1045.zip"
    if not zip_path.exists():
        raise FileNotFoundError(f"Missing {zip_path}; download from {ZIP_URL}")

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    pair_digest_parts: list[str] = []
    truth_digest_parts: list[str] = []
    total_lines = 0
    total_chars = 0

    with zipfile.ZipFile(zip_path) as zf:
        by_idx: dict[int, dict[str, str]] = {}
        for name in zf.namelist():
            if name == "METS.xml" or name.endswith("/"):
                continue
            p = Path(name)
            if p.suffix.lower() not in (".jpg", ".xml"):
                continue
            idx = int(p.stem.split("_")[0])
            by_idx.setdefault(idx, {})[p.suffix.lower()] = name

        for idx in SELECTED_INDICES:
            if idx not in by_idx or ".jpg" not in by_idx[idx] or ".xml" not in by_idx[idx]:
                raise KeyError(f"Missing .jpg/.xml pair for index {idx}")
            jpg_name = by_idx[idx][".jpg"]
            xml_name = by_idx[idx][".xml"]
            img_bytes = zf.read(jpg_name)
            xml_bytes = zf.read(xml_name)

            lines, xml_w, xml_h, ext_ref = parse_page_xml(xml_bytes)
            text = "\n".join(lines)
            text_bytes = text.encode("utf-8")

            # Assert zero PUA codepoints
            pua = [ch for ch in text if unicodedata.category(ch) == "Co"]
            if pua:
                raise ValueError(f"PUA codepoints found on idx={idx}: {pua[:10]}")

            fol = folio_label(idx)
            fol_slug = fol.replace("fol. ", "f")
            page_id = f"ms-germ-fol-1045-{fol_slug}"

            dst_img = pages_dir / f"{SOURCE}__{page_id}.jpg"
            dst_txt = pages_dir / f"{SOURCE}__{page_id}.txt"
            dst_img.write_bytes(img_bytes)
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
                    "source_page": f"Ms. germ. fol. 1045, {fol} (img {idx + 1})",
                    "source_work": (
                        "Jos von Pfullendorf, Das Buch mit den farbigen Tuchblättern "
                        "der Beatrix von Inzigkofen (SBB Ms. germ. fol. 1045)"
                    ),
                    "source_filename": jpg_name,
                    "source_xml": xml_name,
                    "source_xml_sha256": xml_sha,
                    "document_date": "c. 1420–1430",
                    "item_url": f"{SBB_RESOLVER}#img={idx + 1}",
                    "image_url": ext_ref or f"{ZIP_URL}#{jpg_name}",
                    "reference_url": f"{ZIP_URL}#{xml_name}",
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
    (stage_dir / "stage-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/w52-de-bastarda-inzigkofen"),
    )
    parser.add_argument(
        "--stage-dir",
        type=Path,
        default=Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/w52-de-bastarda-inzigkofen/stage-v1"),
    )
    args = parser.parse_args()
    summary = stage(args.cache_dir, args.stage_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
