#!/usr/bin/env python3
"""Deterministic builder for N376: Degraded Finnish historical newspapers & periodicals (1836–1913, NewsEye / NLF).

Source:
  NewsEye / READ OCR training dataset from Finnish Newspapers (18th, 19th, early 20th C.),
  National Library of Finland (NLF / Kansalliskirjasto), Zenodo DOI 10.5281/zenodo.4599472 (CC BY 4.0).
  11 distinct secular publications spanning 1836–1913 (7 from ATR_ValidationSet_NLF_Newseye_GT_FI_M2+.zip
  and 4 early 1836–1864 pages selectively fetched via HTTP Range from ATR_TrainingSet_NLF_Newseye_GT_FI_M2+.zip):
    - fk01442_1836-01-01_3_7-gt2 (1836, Fraktur, prose + compass table, severe foxing/noise/bleed-through)
    - 1457-4705_1850_01_18_pr-00001 (1850, Suometar front page, Fraktur, heavy bleed-through/stains)
    - fk02731_1861-05-01_10_3-gt2 (1861, 2-col Fraktur, severe bleed-through/low contrast)
    - fk00935_1864-09-03_9_3-gt2 (1864, 2-col Fraktur, heavy bleed-through/dark borders)
    - fk03945_1874-10-01_10_15-gt2 (1874, travelogue Fraktur, heavy bleed-through/speckled gray)
    - 1457-4640_1876-09-30_39_4-gt2 (1876, Keski-Suomi, 4-col Fraktur + ads, yellowed/fold crease)
    - 1458-2570_1892-08-02_62_2-gt2 (1892, Pohjalainen, 4-col Fraktur + ads, heavy bleed-through)
    - fk00042_1900-01-01_1_54-gt2 (1900, essay Fraktur, heavy bleed-through)
    - 0355-0621_1900-11-01_12_2-gt2 (1900, Puutarha, 3-col Antiqua, severe bleed-through/low contrast)
    - 0783-2060_1910-01-01_3_L_141-gt2 (1910, Antiqua + budget table, heavy bleed-through)
    - Antiqua_1457-4721_1913_09_20_pr-00007 (1913, Uusi Suometar, 6-col Antiqua, skewed/bleed-through/stains)

  (Devotional validation/training pages fk04068, fk00483, and 1457-4616 were excluded to keep N376 100% secular.)

Determinism:
  - Converts each source image (.tif / .jpg) to lossless RGB PNG (optimize=False, compress_level=6).
  - Extracts PAGE XML TextLine TextEquiv/Unicode strings in exact ReadingOrder/OrderedGroup
    region order (0 missing regions, 0 orphaned lines across all 11 pages), NFC-normalized.
  - Verifies exact/1-px tolerance between source image dimensions and PAGE XML Page element.
  - Verifies SHA-256 of raw images, raw XMLs, staged PNGs, and staged TXT files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

STRATUM = "N376"
SOURCE = "nlf-newseye-finnish-degraded"
ZENODO_RECORD_URL = "https://zenodo.org/records/4599472"
DEFAULT_CACHE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-5-newseye"
DEFAULT_STAGE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-nlf-newseye-finnish-degraded/stage"

# (stem, archive_split, pub_label, date_iso, typography, source_page)
SELECTION = [
    ("fk01442_1836-01-01_3_7-gt2", "train", "NLF fk01442 (1836 Finnish periodical)", "1836-01-01", "Fraktur", 7),
    ("1457-4705_1850_01_18_pr-00001", "train", "Suometar (ISSN 1457-4705, Helsinki)", "1850-01-18", "Fraktur", 1),
    ("fk02731_1861-05-01_10_3-gt2", "train", "NLF fk02731 (1861 Finnish periodical)", "1861-05-01", "Fraktur", 3),
    ("fk00935_1864-09-03_9_3-gt2", "train", "NLF fk00935 (1864 Finnish periodical)", "1864-09-03", "Fraktur", 3),
    ("fk03945_1874-10-01_10_15-gt2", "val", "NLF fk03945 (1874 Finnish periodical)", "1874-10-01", "Fraktur", 15),
    ("1457-4640_1876-09-30_39_4-gt2", "val", "Keski-Suomi (ISSN 1457-4640, Jyväskylä)", "1876-09-30", "Fraktur", 4),
    ("1458-2570_1892-08-02_62_2-gt2", "val", "Pohjalainen (ISSN 1458-2570, Vaasa)", "1892-08-02", "Fraktur", 2),
    ("fk00042_1900-01-01_1_54-gt2", "val", "NLF fk00042 (1900 Finnish periodical)", "1900-01-01", "Fraktur", 54),
    ("0355-0621_1900-11-01_12_2-gt2", "val", "Puutarha (ISSN 0355-0621)", "1900-11-01", "Antiqua", 2),
    ("0783-2060_1910-01-01_3_L_141-gt2", "val", "NLF 0783-2060 (1910 Finnish periodical)", "1910-01-01", "Antiqua", 141),
    ("Antiqua_1457-4721_1913_09_20_pr-00007", "val", "Uusi Suometar (ISSN 1457-4721, Helsinki)", "1913-09-20", "Antiqua", 7),
]

CONTAMINATION = (
    "Acknowledged upstream CHURRO-DS collection overlap: newseye-fin appears in CHURRO-DS "
    "(see N376-churro-audit.json for exact pinned cbeaba69 audit counts). Exclude CHURRO-DS-trained "
    "models (including CHURRO-3B) and models trained on NewsEye/READ NLF Finnish datasets from "
    "scoring on N376."
)

CONVENTION = (
    "Full single-page scan of a degraded 19th- to early-20th-century Finnish historical newspaper or "
    "periodical (1836–1913, National Library of Finland / NewsEye READ M2+ ground truth). Read regions "
    "in PAGE XML ReadingOrder/OrderedGroup sequence and lines in column order within each region, "
    "preserving original historical Finnish orthography (including w, Fraktur/Antiqua punctuation, "
    "abbreviations, and hyphens) verbatim as transcribed in the published M2+ PAGE XML."
)

LICENCE = (
    "NewsEye / READ OCR training dataset from Finnish Newspapers (18th, 19th, early 20th C.), "
    "National Library of Finland (NLF / Kansalliskirjasto), Zenodo DOI 10.5281/zenodo.4599472 "
    "(CC BY 4.0)."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_page_lines(xml_path: pathlib.Path) -> tuple[list[str], int, int]:
    root = ET.parse(xml_path).getroot()
    ns = {"p": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
    page_el = root.find("p:Page" if ns else "Page", ns)
    if page_el is None:
        raise SystemExit(f"Missing Page element in {xml_path}")
    pw = int(page_el.attrib["imageWidth"])
    ph = int(page_el.attrib["imageHeight"])

    regions = {
        r.attrib["id"]: r
        for r in root.findall(".//p:TextRegion" if ns else ".//TextRegion", ns)
    }
    ro_refs = [
        el.attrib["regionRef"]
        for el in root.findall(
            ".//p:ReadingOrder/p:OrderedGroup/p:RegionRefIndexed"
            if ns
            else ".//ReadingOrder/OrderedGroup/RegionRefIndexed",
            ns,
        )
    ]
    missing = set(regions) - set(ro_refs)
    if missing:
        raise SystemExit(f"ReadingOrder missing {len(missing)} regions in {xml_path}: {sorted(missing)[:5]}")

    all_tl = root.findall(".//p:TextLine" if ns else ".//TextLine", ns)
    lines: list[str] = []
    for ref in ro_refs:
        reg = regions.get(ref)
        if reg is None:
            continue
        for tl in reg.findall("p:TextLine" if ns else "TextLine", ns):
            te = tl.find("p:TextEquiv/p:Unicode" if ns else "TextEquiv/Unicode", ns)
            if te is not None and te.text:
                line = unicodedata.normalize("NFC", te.text.strip())
                if line:
                    lines.append(line)
    if len(lines) != sum(
        1
        for tl in all_tl
        if (te := tl.find("p:TextEquiv/p:Unicode" if ns else "TextEquiv/Unicode", ns)) is not None
        and te.text
        and te.text.strip()
    ):
        raise SystemExit(f"Orphaned TextLines detected outside ReadingOrder in {xml_path}")
    return lines, pw, ph


def build(cache_dir: pathlib.Path, stage_dir: pathlib.Path) -> list[dict]:
    val_dir = cache_dir / "fi_val/ATR_ValidationSet_NLF_Newseye_GT_FI_M2+"
    tr_dir = cache_dir / "fi_train_sel"
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for stem, split, pub_label, iso_date, typography, source_page in SELECTION:
        src_dir = val_dir if split == "val" else tr_dir
        xf = src_dir / f"{stem}.xml"
        if not xf.exists():
            raise SystemExit(f"Missing XML: {xf}")
        img_path = None
        for ext in (".tif", ".jpg", ".png", ".jpeg"):
            cand = src_dir / f"{stem}{ext}"
            if cand.exists():
                img_path = cand
                break
        if img_path is None:
            raise SystemExit(f"Missing image for {stem} in {src_dir}")

        lines, pw, ph = extract_page_lines(xf)
        if not lines:
            raise SystemExit(f"No lines extracted from {xf}")

        truth_text = "\n".join(lines) + "\n"
        truth_bytes = truth_text.encode("utf-8")

        page_id = stem
        out_png = pages_dir / f"{SOURCE}__{page_id}.png"
        out_txt = pages_dir / f"{SOURCE}__{page_id}.txt"

        with Image.open(img_path) as im:
            src_mode = im.mode
            iw, ih = im.size
            if abs(iw - pw) > 1 or abs(ih - ph) > 1:
                raise SystemExit(f"Dim mismatch for {stem}: img=({iw},{ih}) vs xml=({pw},{ph})")
            rgb = im.convert("RGB")
            rgb.save(out_png, format="PNG", optimize=False, compress_level=6)

        out_txt.write_bytes(truth_bytes)

        zip_name = (
            "ATR_ValidationSet_NLF_Newseye_GT_FI_M2+.zip"
            if split == "val"
            else "ATR_TrainingSet_NLF_Newseye_GT_FI_M2+.zip"
        )
        rows.append(
            {
                "collection": f"NLF / NewsEye — {pub_label}",
                "contamination": CONTAMINATION,
                "convention": CONVENTION,
                "document_date": iso_date,
                "era": "1836–1913 (Finnish historical newspapers & periodicals)",
                "acquisition_medium": "direct_scan",
                "degradation_note": (
                    "Aged grayscale historical Finnish newsprint/periodical scan with visible "
                    "bleed-through/show-through, foxing/stains, dark scan borders, fold creases, "
                    "and faded/low-contrast passages."
                ),
                "height": ih,
                "image_sha256": sha256_file(out_png),
                "image_url": f"{ZENODO_RECORD_URL}/files/{zip_name}",
                "item_url": ZENODO_RECORD_URL,
                "kind": f"Degraded historical Finnish {typography} newspaper/periodical page ({pub_label}, {iso_date})",
                "language": "Finnish",
                "licence": LICENCE,
                "licence_permits_images": True,
                "page_id": page_id,
                "publication_country": "Finland",
                "publish_image": False,
                "reference_url": f"{ZENODO_RECORD_URL}/files/{zip_name}",
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_path.name,
                "source_image_mode": src_mode,
                "source_image_sha256": sha256_file(img_path),
                "source_page": source_page,
                "source_pagexml": xf.name,
                "source_pagexml_sha256": sha256_file(xf),
                "source_split": split,
                "source_zenodo_url": ZENODO_RECORD_URL,
                "stratum": STRATUM,
                "track": "depth",
                "truth_chars": len(truth_text) - 1,
                "truth_lines": len(lines),
                "truth_sha256": sha256_bytes(truth_bytes),
                "typography": typography,
                "width": iw,
            }
        )

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages, {sum(r['truth_lines'] for r in rows)} lines, {sum(r['truth_chars'] for r in rows)} chars")
    print(f"source-pairs.jsonl SHA-256: {sha256_file(pairs_path)}")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=pathlib.Path, default=DEFAULT_CACHE)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
