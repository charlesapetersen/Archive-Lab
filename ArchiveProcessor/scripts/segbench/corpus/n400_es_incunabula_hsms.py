#!/usr/bin/env python3
"""Stage N400: Spanish Gothic Incunabula (HSMS, 1472-1500, 12 openings).

Closes Tier 1.a Spanish slot ``es-type-incunabula-15c-16c`` (15c-early 16c
Iberian gothic/rotunda Spanish incunabula & early print) with 12 clean
two-page openings (verso + recto) drawn from 12 distinct 15th-century Spanish
Gothic incunabula printed across Seville, Zaragoza, Burgos, Toledo, and
Pamplona.

Sources:
- Images & PAGE-XML ground truth: ``HTR Model Spanish Gothic Incunabula
  (HSMS)``, Validation set (``Spanish_Gothic_Incunabula_HSMS_Validation_v1.zip``,
  MD5 ``c017fc8954d360608ad280f172be1330``, 48.84 MB, CC-BY-NC-4.0), directed
  by José Manuel Fradejas Rueda (Universidad de Valladolid / 7PartidasDigital),
  Zenodo DOI ``10.5281/zenodo.14171448``.
- Original JPEG archival bytes preserved untouched; ``publish_image=False``.
- Selected 12 high-resolution (2880-5039 px wide), manually verified
  ``status="GT"`` openings spanning 1-column and 2-column Iberian gothic
  and rotunda layouts with woodcut initials, chapter headings, and pilcrows.
- Excluded ``Estilo_1498_11`` (low-res 1500x1026), ``BMP_Oviedo 026`` (lower-res
  2142x1569), ``IOC-UNAM_417r`` (oversized 10212x7606), ``Rabbi_Isaac_0012``
  (lower-res 2347x1654), and kept ``APOLON_10``, ``GENERACION_00010``,
  ``SENECA_00014``, ``VTS_10`` as unused reserves.

GT policy (Tier 2 reference, external-human-unreviewed):
- All ``TextRegion`` elements strictly in PAGE ``ReadingOrder`` order,
  preserving line breaks within regions and separating regions with blank
  lines.
- NFC-normalized 15c Spanish orthography preserving original spelling
  (``ç``, ``ñ``, ``ss``, ``fazer``, ``non``, ``avn``, ``vna``), punctuation,
  pilcrows (``¶``), and HSMS-encoded Tironian et (``&``).
- Deterministic HSMS markup cleanup: strips abbreviation-expansion angle
  brackets ``<`` / ``>`` (retaining the unambiguous expanded letters, e.g.
  ``q<ua>ndo`` -> ``quando``, ``ha<n>`` -> ``han``, ``p<ar>a`` -> ``para``)
  and superscript markers `` ` `` (e.g. ``manos` `` -> ``manos``). Note the
  one stray closing bracket in ``DECAMERON_011`` (``q<u>a`>les`` -> ``quales``).
- Exclude HSMS/Transkribus ``Spanish Gothic Incunabula`` (PyLaia model_id 45941)
  and any model trained on Zenodo 14171448 from headline model scores.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

STRATUM = "N400"
SOURCE = "es-gothic-incunabula-hsms-1472-1500"
ZENODO_ID = "14171448"
ZENODO_DOI = "https://doi.org/10.5281/zenodo.14171448"
SOURCE_ZIP_NAME = "Spanish_Gothic_Incunabula_HSMS_Validation_v1.zip"
SOURCE_ZIP_MD5 = "c017fc8954d360608ad280f172be1330"
LICENCE = (
    "Spanish Gothic Incunabula (HSMS) Validation v1 (Zenodo 10.5281/zenodo.14171448, "
    "CC-BY-NC-4.0, José Manuel Fradejas Rueda / Universidad de Valladolid / "
    "7PartidasDigital; public-domain 15c prints; publish_image=false)."
)
PAGE_NS = {"p": "http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"}

# (stem, topic)
PAGES = [
    ("ALBEITARIA_0000000010", "Libro de albeitería (2-col gothic veterinary treatise, fol. XXVII, BNE)"),
    ("ARNALTE_LUCENDA_49", "Diego de San Pedro, Arnalte y Lucenda (1-col large gothic epistolary prose)"),
    ("AUG_11", "Contemplaciones (2-col gothic devotional prose, BNE)"),
    ("AXP_11", "Anticristo, Capítulo VIII (1-col gothic with woodcut initial, BNE)"),
    ("CAR_10", "Diego de San Pedro, Cárcel de amor (1-col gothic romance prose)"),
    ("CURA_10", "Parte segunda de las señales y pronósticos (2-col gothic medical treatise, fol. IX)"),
    ("DECAMERON_011", "Boccaccio, Decamerón (2-col gothic, fol. VII, woodcut initial)"),
    ("DOCTRINAL-1487-0014", "Alonso de Cartagena, Doctrinal de los caballeros (Burgos, 1487; 1-col rotunda/gothic, fol. 11)"),
    ("Espejo_10", "Espejo / Libro primero (2-col gothic mirror of princes)"),
    ("Gil_Roma_011", "Egidio Romano, Regimiento de los príncipes (2-col gothic, UVA BHSC IyR_078)"),
    ("JOSEFO_00010", "Flavio Josefo, Libro primero (2-col gothic chronicle)"),
    ("MUJERES_94", "Boccaccio, Mujeres ilustres (2-col gothic, fol. 50, BNE)"),
]

DEFAULT_EXTRACTED_DIR = pathlib.Path(
    "/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/es_incunab_hsms/extracted/"
    "5218703/Copy_of_HTR_Validation_Set_'Spanish_Gothic_Incunabula_(HSMS)'"
)


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_hsms_line(raw: str) -> str:
    s = unicodedata.normalize("NFC", raw)
    # Strip HSMS abbreviation-expansion angle brackets (keep expanded letters)
    # and superscript markers (`).
    s = s.replace("<", "").replace(">", "").replace("`", "")
    # Collapse accidental runs of spaces left inside a line without altering wording.
    s = re.sub(r"[ \t]+", " ", s).strip()
    return s


def extract_page_text(xml_path: pathlib.Path) -> tuple[str, dict]:
    root = ET.parse(xml_path).getroot()
    tm = root.find(".//p:TranskribusMetadata", PAGE_NS)
    status = tm.attrib.get("status", "") if tm is not None else ""
    if status != "GT":
        raise ValueError(f"{xml_path.name}: expected status=GT, got {status!r}")

    page_el = root.find("p:Page", PAGE_NS)
    if page_el is None:
        raise ValueError(f"{xml_path.name}: missing <Page>")

    trs = {tr.attrib["id"]: tr for tr in root.findall(".//p:TextRegion", PAGE_NS)}
    ro_refs = [
        r.attrib["regionRef"]
        for r in root.findall(".//p:ReadingOrder/p:OrderedGroup/p:RegionRefIndexed", PAGE_NS)
    ]
    if not ro_refs:
        raise ValueError(f"{xml_path.name}: missing ReadingOrder")

    blocks: list[str] = []
    line_count = 0
    raw_angle_lt = 0
    raw_backticks = 0
    for rid in ro_refs:
        tr = trs.get(rid)
        if tr is None:
            continue
        lines: list[str] = []
        for tl in tr.findall("p:TextLine", PAGE_NS):
            te = tl.find("p:TextEquiv/p:Unicode", PAGE_NS)
            if te is None or not te.text:
                continue
            raw_angle_lt += te.text.count("<")
            raw_backticks += te.text.count("`")
            cleaned = clean_hsms_line(te.text)
            if cleaned:
                lines.append(cleaned)
        if lines:
            blocks.append("\n".join(lines))
            line_count += len(lines)

    text = unicodedata.normalize("NFC", "\n\n".join(blocks))
    stats = {
        "regions": len(blocks),
        "lines": line_count,
        "chars": len(text),
        "hsms_expansions_unwrapped": raw_angle_lt,
        "hsms_superscript_markers_stripped": raw_backticks,
        "transkribus_status": status,
        "image_width": int(page_el.attrib["imageWidth"]),
        "image_height": int(page_el.attrib["imageHeight"]),
    }
    return text, stats


def stage(extracted_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pairs_path = out_dir / "source-pairs.jsonl"
    script_sha = sha256_file(pathlib.Path(__file__))

    total_lines = 0
    total_chars = 0
    total_exp = 0
    total_sup = 0
    pairs: list[dict] = []

    for idx, (stem, topic) in enumerate(PAGES, start=1):
        xml_path = extracted_dir / "page" / f"{stem}.xml"
        img_src = extracted_dir / f"{stem}.jpg"
        if not xml_path.exists():
            raise FileNotFoundError(f"Missing XML: {xml_path}")
        if not img_src.exists():
            raise FileNotFoundError(f"Missing JPG: {img_src}")

        text, stats = extract_page_text(xml_path)
        page_id = f"{STRATUM}-{idx:02d}"
        img_name = f"{SOURCE}__{page_id}.jpg"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_dst = pages_dir / img_name
        txt_dst = pages_dir / txt_name

        shutil.copy2(img_src, img_dst)
        gt_text = text + "\n"
        txt_dst.write_text(gt_text, encoding="utf-8")

        with Image.open(img_dst) as im:
            w, h = im.size
        if (w, h) != (stats["image_width"], stats["image_height"]):
            raise ValueError(f"{stem}: image dims {(w, h)} != XML {(stats['image_width'], stats['image_height'])}")

        img_sha = sha256_file(img_dst)
        txt_sha = sha256_file(txt_dst)

        total_lines += stats["lines"]
        total_chars += stats["chars"]
        total_exp += stats["hsms_expansions_unwrapped"]
        total_sup += stats["hsms_superscript_markers_stripped"]

        pairs.append({
            "collection": (
                "Spanish Gothic Incunabula (HSMS) Validation v1 "
                f"(Zenodo {ZENODO_ID}, {ZENODO_DOI}, CC-BY-NC-4.0; "
                "José Manuel Fradejas Rueda / Universidad de Valladolid / 7PartidasDigital)."
            ),
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit "
                "(metadata, passage, exact image SHA-256, held-out perceptual). "
                "Exclude HSMS/Transkribus Spanish Gothic Incunabula PyLaia model_id 45941 "
                "and any model trained on Zenodo 14171448."
            ),
            "convention": (
                "Line-by-line 15c Spanish transcription from Transkribus PAGE-XML (status=GT) "
                "in ReadingOrder order, NFC-normalized, preserving original spelling "
                "(ç, ñ, ss, fazer, non, avn, vna), punctuation, pilcrows (¶), and HSMS-encoded "
                "Tironian et (&). Deterministically strips HSMS abbreviation-expansion angle "
                "brackets (<>) keeping the unambiguous expanded letters and strips superscript "
                "markers (`)."
            ),
            "doc_type": "print",
            "document_date": "1472-1500",
            "edition_url": f"https://zenodo.org/records/{ZENODO_ID}",
            "era": "15c Spanish gothic/rotunda incunabula (1472-1500, Seville/Zaragoza/Burgos/Toledo/Pamplona)",
            "extraction_script_sha256": script_sha,
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "hsms_expansions_unwrapped": stats["hsms_expansions_unwrapped"],
            "hsms_superscript_markers_stripped": stats["hsms_superscript_markers_stripped"],
            "image": f"pages/{img_name}",
            "image_sha256": img_sha,
            "image_url": f"https://zenodo.org/api/records/{ZENODO_ID}/files/{SOURCE_ZIP_NAME}/content",
            "item_url": f"https://zenodo.org/records/{ZENODO_ID}",
            "kind": f"15c Spanish gothic/rotunda incunabula opening (verso+recto) — {topic}",
            "language": "Spanish",
            "licence": LICENCE,
            "licence_permits_images": False,
            "page_id": page_id,
            "publication_country": "Spain",
            "publish_image": False,
            "reference_url": f"https://zenodo.org/records/{ZENODO_ID}",
            "regions": stats["regions"],
            "script": "Latn",
            "source": SOURCE,
            "source_filename": img_name,
            "source_page": f"{stem} ({SOURCE_ZIP_NAME} -> {stem}.jpg / page/{stem}.xml)",
            "source_stem": stem,
            "source_work": f"Spanish Gothic Incunabula (HSMS) — {topic}",
            "source_zip": SOURCE_ZIP_NAME,
            "source_zip_md5": SOURCE_ZIP_MD5,
            "stratum": STRATUM,
            "truth": f"pages/{txt_name}",
            "truth_chars": len(gt_text),
            "truth_lines": stats["lines"],
            "truth_sha256": txt_sha,
            "width": w,
        })
        print(
            f"  {page_id} {stem:24s} {w}x{h} regions={stats['regions']} "
            f"lines={stats['lines']:3d} chars={stats['chars']:4d} "
            f"exp={stats['hsms_expansions_unwrapped']:3d} sup={stats['hsms_superscript_markers_stripped']:2d}"
        )

    with pairs_path.open("w", encoding="utf-8") as f:
        for row in pairs:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(
        f"Staged {len(pairs)} openings to {out_dir} "
        f"(lines={total_lines}, chars={total_chars}, "
        f"expansions_unwrapped={total_exp}, superscript_markers_stripped={total_sup})"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--extracted-dir", type=pathlib.Path, default=DEFAULT_EXTRACTED_DIR)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    args = ap.parse_args()
    stage(args.extracted_dir, args.out)


if __name__ == "__main__":
    main()
