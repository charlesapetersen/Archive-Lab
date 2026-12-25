#!/usr/bin/env python3
"""Stage N281: Dagboek Ernest Clarysse (1914-1915) — 20c everyday Dutch cursive diary.

20 two-page notebook spreads (40 diary pages, Oct 1914 - Apr 1915) of Belgian citizen
Ernest Clarysse's World War I diary written in everyday Dutch cursive handwriting.

Sources:
  - Images: Europeana 1914-1918 contribution 18715 ("508 Dagboek Ernest Clarysse"),
    served via PSNC IIIF (`iiif.man.poznan.pl`).
    Licence: CC BY-SA 3.0 (`http://creativecommons.org/licenses/by-sa/3.0/`).
  - Ground truth: Zenodo record 13769222 ("Manually validated PageXML files for images
    in 'Dagboek Ernest Clarysse'", CrossLang Belgium / AI4Culture, 2024-09-16).
    Licence: CC0 (`cc-zero`).
    Creation method per Zenodo description: Transkribus "The Dutchess I" output
    automatically aligned/corrected against the flat-text manual transcription from
    Europeana Transcribathon story 138148, then manually validated.

Spread mapping (verified visually on p04 = Page0003.tif):
  IIIF `Page{N-1:04d}.tif` corresponds to PageXML `{N:02d}_corrected.xml`.
  All 20 selected spreads have exact pixel dimension match (1803x1474), exactly
  2 TextRegions (left page, right page) in ReadingOrder, and 0 empty TextLines.

Ground-truth tier: Tier 1 (`external-human-verified` — manually validated PageXML
against human flat-text transcription). Original spelling, punctuation, and line-end
hyphenation are preserved verbatim; NBSP is normalized to ASCII space; Unicode NFC.
"""
import argparse
import hashlib
import json
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

STRATUM = "N281"
SOURCE = "europeana-clarysse-diary-1914-1915"
PAGEXML_ZIP_URL = "https://zenodo.org/api/records/13769222/files/pagexml.zip/content"
ZENODO_URL = "https://zenodo.org/records/13769222"
EUROPEANA_ITEM_URL = "https://www.europeana.eu/item/2020601/https___1914_1918_europeana_eu_contributions_18715"
TRANSCRIBATHON_URL = "https://europeana.transcribathon.eu/documents/story/138148/"
IIIF_BASE = (
    "https://iiif.man.poznan.pl/fcgi-bin/iipsrv.fcgi?IIIF="
    "11/5//2020601/https___1914_1918_europeana_eu_contributions_18715/"
    "18715.218151.original_Page{iiif_n:04d}.tif/full/full/0/default.jpg"
)
PAGE_NS = {"p": "http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"}

# 20 clean prose spreads (0 empty lines, 2 regions each): 13 from Oct-Nov 1914 + 7 from Jan-Apr 1915
SPREADS = [4, 5, 6, 7, 8, 9, 10, 12, 13, 15, 16, 18, 20, 29, 30, 32, 33, 34, 35, 36]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_pagexml_text(xml_bytes: bytes) -> tuple[str, int, int]:
    """Extract reading-order text lines from a PageXML spread."""
    root = ET.fromstring(xml_bytes)
    pg = root.find("p:Page", PAGE_NS)
    if pg is None:
        raise ValueError("Missing <Page> element")
    width = int(pg.attrib["imageWidth"])
    height = int(pg.attrib["imageHeight"])

    regions = {tr.attrib["id"]: tr for tr in root.findall(".//p:TextRegion", PAGE_NS)}
    ro_refs = [
        (int(r.attrib.get("index", i)), r.attrib["regionRef"])
        for i, r in enumerate(root.findall(".//p:OrderedGroup/p:RegionRefIndexed", PAGE_NS))
    ]
    if ro_refs:
        ordered_ids = [ref for _, ref in sorted(ro_refs)]
    else:
        ordered_ids = list(regions.keys())

    blocks: list[str] = []
    for rid in ordered_ids:
        tr = regions.get(rid)
        if tr is None:
            continue
        lines: list[str] = []
        for tl in tr.findall("p:TextLine", PAGE_NS):
            u = tl.find("p:TextEquiv/p:Unicode", PAGE_NS)
            raw = u.text if (u is not None and u.text is not None) else ""
            cleaned = unicodedata.normalize("NFC", raw)
            cleaned = re.sub(r"[ \t\u00a0]+", " ", cleaned).strip()
            if not cleaned:
                raise ValueError(f"Unexpected empty TextLine in region {rid}")
            lines.append(cleaned)
        if lines:
            blocks.append("\n".join(lines))

    return "\n\n".join(blocks) + "\n", width, height


def stage(cache_dir: Path, out_dir: Path) -> None:
    zip_path = cache_dir / "pagexml.zip"
    img_dir = cache_dir / "images"
    if not zip_path.is_file():
        raise FileNotFoundError(f"Missing PageXML zip: {zip_path}")
    zip_sha = sha256_file(zip_path)

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    with zipfile.ZipFile(zip_path) as z:
        for n in SPREADS:
            xml_name = f"page xml_corrected/{n:02d}_corrected.xml"
            xml_bytes = z.read(xml_name)
            gt_text, expected_w, expected_h = extract_pagexml_text(xml_bytes)

            iiif_n = n - 1
            src_img = img_dir / f"p{n:02d}.jpg"
            if not src_img.is_file():
                raise FileNotFoundError(f"Missing spread image: {src_img}")

            page_id = f"p{n:02d}"
            dst_img = pages_dir / f"{SOURCE}__{page_id}.jpg"
            shutil.copy2(src_img, dst_img)

            # Verify JPEG dimensions match PageXML metadata
            from PIL import Image
            with Image.open(dst_img) as im:
                got_w, got_h = im.size
            if (got_w, got_h) != (expected_w, expected_h):
                raise ValueError(
                    f"Dimension mismatch on {page_id}: image {(got_w, got_h)} != xml {(expected_w, expected_h)}"
                )

            gt_out = pages_dir / f"{SOURCE}__{page_id}.txt"
            gt_out.write_text(gt_text, encoding="utf-8")

            era = "1914" if n < 29 else "1915"
            truth_bytes = gt_text.encode("utf-8")
            rows.append(
                {
                    "stratum": STRATUM,
                    "source": SOURCE,
                    "page_id": page_id,
                    "source_page": n,
                    "source_metadata_sha256": zip_sha,
                    "collection": (
                        "508 Dagboek Ernest Clarysse (WWI Belgian citizen diary in everyday Dutch cursive, "
                        f"Oct 1914 - Apr 1915); Europeana 1914-1918 contribution 18715 (spread {n}, "
                        f"IIIF Page{iiif_n:04d}.tif); manually validated PageXML from Zenodo 13769222 "
                        f"({xml_name})"
                    ),
                    "language": "Dutch",
                    "script": "Latn",
                    "era": era,
                    "kind": "20c everyday Dutch cursive handwritten diary notebook (two-page spread)",
                    "gt_origin": "external-human-verified",
                    "track": "breadth",
                    "item_url": EUROPEANA_ITEM_URL,
                    "image_url": IIIF_BASE.format(iiif_n=iiif_n),
                    "reference_url": ZENODO_URL,
                    "edition_url": TRANSCRIBATHON_URL,
                    "licence": (
                        "Images: CC BY-SA 3.0 (Europeana 1914-1918 contribution 18715); "
                        "PageXML ground truth: CC0 (Zenodo 13769222, CrossLang Belgium / AI4Culture)."
                    ),
                    "licence_permits_images": True,
                    "publish_image": False,
                    "convention": (
                        "20 clean two-page prose spreads (40 diary pages: 13 from Oct-Nov 1914, "
                        "7 from Jan-Apr 1915) selected from pages 04-36 (0 empty lines, 2 TextRegions "
                        "per spread). Left page followed by right page in PageXML ReadingOrder, "
                        "separated by a blank line. Printed page numbers in bottom margins are excluded "
                        "by the PageXML regions. Original spelling, punctuation, and line-end hyphenation "
                        "preserved verbatim; NBSP normalized to ASCII space; Unicode NFC normalized."
                    ),
                    "contamination": (
                        "CHURRO-DS OVERLAP (scoped exclusion per Charter check 2): all 33 Dagboek "
                        "Ernest Clarysse spreads (clarysse/03_corrected..36_corrected) appear in "
                        "CHURRO-DS cbeaba69 across dev-00000-of-00003, test-00000-of-00003, and "
                        "train-00051-of-00101 (6 held-out perceptual matches on this 20-spread draw: "
                        "p10, p12, p15, p16, p32, p36; see N281-churro-audit.json). Images and PageXML "
                        "were fetched directly from the original upstream deposits (Europeana "
                        "1914-1918 contribution 18715 and Zenodo 13769222, never CHURRO-DS). "
                        "Exclude every CHURRO-DS-trained model from scoring N281."
                    ),
                    "publication_country": "Belgium",
                    "width": got_w,
                    "height": got_h,
                    "image_sha256": sha256_file(dst_img),
                    "truth_sha256": hashlib.sha256(truth_bytes).hexdigest(),
                    "truth_chars": len(gt_text),
                    "truth_lines": sum(1 for ln in gt_text.splitlines() if ln.strip()),
                }
            )

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(f"Staged {len(rows)} spreads for {STRATUM} ({total_lines} lines, {total_chars} GT chars) -> {pairs_path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/nl-hw-20c-cursive/clarysse",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/nl-hw-20c-cursive/staged",
    )
    args = ap.parse_args()
    stage(args.cache_dir, args.out_dir)


if __name__ == "__main__":
    main()
