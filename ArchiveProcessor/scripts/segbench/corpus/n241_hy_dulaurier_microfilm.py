#!/usr/bin/env python3
"""Stage N241: BnF Fonds Dulaurier 19th-century Armenian cursive historiography microfilm.

Sources:
  - PageXML ground truth (Apache-2.0): https://github.com/calfa-co/datalab-dulaurier
    commit 789aa52ea705fb58c14f0c4623e7f97a6761a846
  - Microfilm images (BnF/Gallica non-commercial research terms, publish_image: false):
    30 lower-abbreviation-rate Gallica IIIF pages across 7 BnF manuscripts
    (P202, P208, P211, P217, P218, P220, P236), downloaded via owner click-through
    (hy-dulaurier-gallica-microfilm).

Disclosure:
  - Calfa Vision transcriptions expand manuscript abbreviations in square brackets
    (e.g. ք[րիստոս]ի, [աշխարհ]ն). Brackets are preserved verbatim from the Apache-2.0
    PageXML release.
  - Exclude any Calfa / GREgORI models trained on Fonds Dulaurier when scoring N241.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

STRATUM = "N241"
SOURCE = "calfa-dulaurier"
REPO_COMMIT = "789aa52ea705fb58c14f0c4623e7f97a6761a846"

CACHE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/hy-dulaurier-gallica-microfilm"
LIST_TSV = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-2-dulaurier/datalab-dulaurier/list-images.tsv"
STAGE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-n241-stage"
META_PATH = STAGE_DIR / "n241-meta.json"

CONVENTION = (
    "Full scanned microfilm image (single page or two-page spread) of 19th-century Armenian "
    "cursive/notrgir-adjacent copies (Edouard Dulaurier and his students' hands, 1840s-1870s) "
    "of medieval Classical Armenian historiography chronicles from BnF Fonds Dulaurier. "
    "Transcribe all Calfa-annotated regions (Title, MainText, Marginalia, and transcribed "
    "Marginalia_Catchword / Marginalia_PageNumber; blank/untranscribed marginal page numbers "
    "and catchwords are omitted in the source XML) in reading order (left page top-to-bottom, "
    "then right page top-to-bottom on spreads), preserving original orthography, Armenian "
    "punctuation, and Calfa's square-bracket editorial abbreviation expansions (e.g. "
    "ք[րիստոս]ի) in NFC Unicode."
)

LICENCE = (
    "PageXML ground truth: Apache-2.0 (calfa-co/datalab-dulaurier, commit "
    f"{REPO_COMMIT}). "
    "Images: BnF/Gallica non-commercial research terms (Source gallica.bnf.fr / "
    "Bibliothèque nationale de France; private/non-redistributed, publish_image: false)."
)

CONTAMINATION = (
    "Exclude any Calfa / GREgORI models trained on BnF Fonds Dulaurier "
    "(calfa-co/datalab-dulaurier) from scoring on N241."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_points(points_str: str) -> list[tuple[int, int]]:
    pts: list[tuple[int, int]] = []
    for tok in points_str.split():
        if "," not in tok:
            continue
        x_s, y_s = tok.split(",", 1)
        pts.append((int(float(x_s)), int(float(y_s))))
    return pts


def extract_pagexml_text(xml_path: Path) -> tuple[str, int, int, int]:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    ns = {"p": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
    page_el = root.find("p:Page", ns)
    xml_w = int(page_el.attrib.get("imageWidth", 0)) if page_el is not None else 0
    xml_h = int(page_el.attrib.get("imageHeight", 0)) if page_el is not None else 0
    is_spread = xml_w > xml_h
    mid_x = xml_w / 2.0

    regions: list[tuple[tuple[int, float], list[str]]] = []
    for tr in root.findall(".//p:TextRegion", ns):
        line_items: list[tuple[float, str]] = []
        for tl in tr.findall("p:TextLine", ns):
            te = tl.find("p:TextEquiv/p:Unicode", ns)
            if te is None or not te.text:
                continue
            txt = unicodedata.normalize("NFC", te.text.strip())
            if not txt:
                continue
            bl = tl.find("p:Baseline", ns)
            coords = tl.find("p:Coords", ns)
            pts = parse_points(bl.attrib["points"]) if bl is not None and bl.attrib.get("points") else (
                parse_points(coords.attrib["points"]) if coords is not None and coords.attrib.get("points") else []
            )
            ly = (sum(p[1] for p in pts) / len(pts)) if pts else 0.0
            line_items.append((ly, txt))
        if not line_items:
            continue
        line_items.sort(key=lambda pair: pair[0])
        lines = [t for _, t in line_items]

        rcoords = tr.find("p:Coords", ns)
        rpts = parse_points(rcoords.attrib["points"]) if rcoords is not None and rcoords.attrib.get("points") else []
        if rpts:
            cx = sum(p[0] for p in rpts) / len(rpts)
            min_y = float(min(p[1] for p in rpts))
        else:
            cx = 0.0
            min_y = line_items[0][0]
        side = (1 if cx >= mid_x else 0) if is_spread else 0
        regions.append(((side, min_y), lines))

    regions.sort(key=lambda item: item[0])
    all_lines = [line for _, lines in regions for line in lines]
    text = unicodedata.normalize("NFC", "\n".join(all_lines))
    return text, len(all_lines), xml_w, xml_h


def load_tsv_meta(path: Path) -> dict[str, dict[str, str]]:
    meta: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            stem = Path(row["FileName"]).stem
            meta[stem] = row
    return meta


def main() -> None:
    if not CACHE_DIR.is_dir():
        raise SystemExit(f"Missing cache dir: {CACHE_DIR}")
    if not LIST_TSV.is_file():
        raise SystemExit(f"Missing list-images.tsv: {LIST_TSV}")

    tsv_meta = load_tsv_meta(LIST_TSV)
    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    imgs = sorted((CACHE_DIR / "images").glob("*.jpg"))
    if not imgs:
        raise SystemExit(f"No JPG images found in {CACHE_DIR / 'images'}")

    rows: list[dict[str, object]] = []
    for idx, img_path in enumerate(imgs):
        stem = img_path.stem
        xml_path = CACHE_DIR / "page" / f"{stem}.xml"
        if not xml_path.is_file():
            raise SystemExit(f"Missing PageXML for {img_path.name}")
        row_meta = tsv_meta.get(stem)
        if not row_meta:
            raise SystemExit(f"Missing list-images.tsv row for {stem}")

        text, n_lines, xml_w, xml_h = extract_pagexml_text(xml_path)
        if not text:
            raise SystemExit(f"Empty extracted text for {stem}")

        with Image.open(img_path) as im:
            w, h = im.size

        dest_img_name = f"{SOURCE}__{stem}.jpg"
        dest_txt_name = f"{SOURCE}__{stem}.txt"
        dest_img = pages_dir / dest_img_name
        dest_txt = pages_dir / dest_txt_name

        shutil.copy2(img_path, dest_img)
        dest_txt.write_text(text + "\n", encoding="utf-8")

        ark_id = row_meta["IIIF document ID"].strip()
        img_id = row_meta["IIIF image ID / image ID"].strip()
        ms_code = row_meta["Manuscript"].strip()
        bib_url = row_meta["Bibliographical record"].strip()
        iiif_url = f"https://gallica.bnf.fr/iiif/ark:/12148/{ark_id}/f{img_id}/full/2000,/0/default.jpg"

        img_sha = sha256_file(dest_img)
        txt_sha = sha256_file(dest_txt)

        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": stem,
                "source_page_id": f"{ms_code}/{stem}",
                "source_page": int(img_id),
                "source_page_index": idx,
                "image": f"pages/{dest_img_name}",
                "truth_file": f"pages/{dest_txt_name}",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "width": w,
                "height": h,
                "truth_chars": len(text),
                "truth_lines": n_lines,
                "language": "Classical Armenian",
                "iso_639_3": "xcl",
                "script": "Armn",
                "era": "1840s-1870s (19th c. cursive microfilm copies of medieval historiography)",
                "document_date": "1840s-1870s",
                "kind": "Handwritten 19th-century Armenian cursive historiography manuscript (microfilm)",
                "collection": f"BnF Fonds Dulaurier — Arménien {ms_code} (calfa-co/datalab-dulaurier)",
                "manuscript": ms_code,
                "shelfmark": f"Paris, Bibliothèque nationale de France, Arménien {ms_code}, f{img_id}",
                "publication_city": "Paris",
                "publication_country": "France",
                "image_credit": "Source gallica.bnf.fr / Bibliothèque nationale de France",
                "item_url": bib_url,
                "image_url": iiif_url,
                "reference_url": f"https://github.com/calfa-co/datalab-dulaurier/blob/{REPO_COMMIT}/page/{stem}.xml",
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "contamination": CONTAMINATION,
                "convention": CONVENTION,
                "source_xml_width": xml_w,
                "source_xml_height": xml_h,
            }
        )

    pairs_path = STAGE_DIR / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    meta = {
        "stratum": STRATUM,
        "source_url": "https://github.com/calfa-co/datalab-dulaurier",
        "identifiers": r"dulaurier|btv1b100871250|btv1b100873427|btv1b10087343p|btv1b10088541w|btv1b10088542b|btv1b100885788|btv1b10088586s|btv1b100885877|calfa-co/datalab-dulaurier",
        "script_regex": r"[\u0530-\u058f\ufb13-\ufb17]",
        "register": {
            "region": "mena",
            "era": "1750_1900",
            "medium": "handwriting",
            "period_detail": "1840s–1870s (19c cursive microfilm copies of medieval chronicles)",
            "script": "Armenian (cursive / notrgir-adjacent)",
            "languages": "Classical Armenian",
            "kind": "19th-century Armenian cursive historiography manuscripts (scanned microfilm)",
            "corpus": "extension",
            "place": "Paris, France (BnF Fonds Dulaurier; copies of Armenian historiography)",
            "countries": ["FR", "AM"],
            "lat": 48.8336,
            "lon": 2.3758,
            "precision": "provenance",
            "basis": (
                "Thirty scanned microfilm pages across 7 BnF Fonds Dulaurier manuscripts "
                "(P202, P208, P211, P217, P218, P220, P236) copied by Edouard Dulaurier and his "
                "students in 19th-century Paris (calfa-co/datalab-dulaurier, Apache-2.0 PageXML GT; "
                "Gallica IIIF images, non-commercial research terms)."
            ),
            "note": (
                "30 lower-abbreviation-rate Gallica IIIF microfilm pages (927 lines, 40,882 chars) "
                "from calfa-co/datalab-dulaurier. Fills hy-hw-notrgir-17c-19c (19c cursive / "
                "notrgir-adjacent hand on degraded microfilm). Editorial [...] abbreviation expansions "
                "preserved verbatim from source XML. Exclude Calfa / GREgORI models trained on Fonds Dulaurier."
            ),
            "coverage_assignment": {
                "language_id": "hy",
                "language_name": "Armenian",
                "tier": "1.b",
                "slot_id": "hy-hw-notrgir-17c-19c",
            },
        },
        "gt_review": {
            "script": "n241_hy_dulaurier_microfilm.py",
            "gt_origin": "external-human-verified",
            "host": "github.com",
            "publisher": "Calfa / BnF Datalab / GREgORI (UCLouvain) — calfa-co/datalab-dulaurier (Apache-2.0 PageXML)",
            "review_evidence": (
                "30 lower-abbreviation-rate Gallica IIIF microfilm pages across 7 BnF Fonds "
                "Dulaurier manuscripts (P202, P208, P211, P217, P218, P220, P236; 927 lines, "
                "40,882 chars) from calfa-co/datalab-dulaurier commit "
                f"{REPO_COMMIT}. PageXML GT is Apache-2.0; images are BnF/Gallica non-commercial "
                "research terms (publish_image=false, licence_permits_images=false). "
                "Visual check on BnF-btv10087125_T0000008.jpg and BnF-btv10088541_T0000016.jpg "
                "confirmed crisp Armenian cursive microfilm matching PageXML lines. "
                "Editorial [...] abbreviation expansions preserved verbatim and disclosed in "
                "convention. Exclude Calfa / GREgORI models trained on Fonds Dulaurier from scoring."
            ),
            "url_field": "reference_url",
        },
    }
    META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total_chars = sum(int(r["truth_chars"]) for r in rows)
    total_lines = sum(int(r["truth_lines"]) for r in rows)
    print(f"Staged {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {STAGE_DIR}")
    print(f"Meta written -> {META_PATH}")


if __name__ == "__main__":
    main()
