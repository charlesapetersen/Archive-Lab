#!/usr/bin/env python3
"""Deterministic extractor for N397: BBAW ENHG water-damaged formulary (1480s).

Reads 12 visually inspected water-damaged 15th-century Early New High German
(Bavarian chancery) manuscript folio pages from:
  Henriette Flohr & Jan Kunzek (2026), "Diplomatic HTR ground truth dataset for
  water damaged text lines (ENHG, 15th century)", BBAW / Regesta Imperii
  (Bayerisches Hauptstaatsarchiv, Auswärtige Staaten, Literalien, Österreich 463),
  Zenodo 10.5281/zenodo.21438740 (CC BY 4.0, published 2026-07-19).

Each selected page has 12–18 explicitly annotated `damaged` (water-damaged,
stained, faded-ink) lines and 0–4 unreadable `#` markers (<0.1% of text).
Lines are sorted top-to-bottom by baseline mean Y coordinate (Coords fallback),
NFC-normalized, preserving simplified allographetic diplomatic conventions
(long-s `ſ`, r-rotunda `ꝛ`, ezh `ʒ`/`Ʒ`, combining overline nasal shortening,
`đ`, `'`, `*`, virgula `/`, punctus elevatus `‧`, and `#`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

Image.MAX_IMAGE_PIXELS = None

STRATUM = "N397"
SOURCE = "bbaw-enhg-water-damaged-21438740"
ITEM_URL = "https://doi.org/10.5281/zenodo.21438740"
TRANSCRIPTIONS_ZIP_SHA256 = "658542464af8193fc2eea900d3fbfe915f120c31f45f722a7f615f127e92c623"
IMAGES_ZIP_SHA256 = "5c20972b398a59b509a7e693bfbe04e318effad1ebb029c82319c5a99f53743c"
DEFAULT_SRC_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/scratch/bbaw-enhg-water-damaged-21438740"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/n397-bbaw-enhg-water-damaged"
MAX_HEIGHT = 3000
JPEG_QUALITY = 88

# 12 visually inspected folio pages with 12–18 explicitly tagged water-damaged
# lines and the fewest unreadable `#` markers (0–4 per page).
CHOSEN_PAGES = [
    ("BayHStA_AS_Lit_Oe_463_209r", "fol. 209r"),
    ("BayHStA_AS_Lit_Oe_463_200r", "fol. 200r"),
    ("BayHStA_AS_Lit_Oe_463_205v", "fol. 205v"),
    ("BayHStA_AS_Lit_Oe_463_203r", "fol. 203r"),
    ("BayHStA_AS_Lit_Oe_463_199r", "fol. 199r"),
    ("BayHStA_AS_Lit_Oe_463_206r", "fol. 206r"),
    ("BayHStA_AS_Lit_Oe_463_204v", "fol. 204v"),
    ("BayHStA_AS_Lit_Oe_463_210r", "fol. 210r"),
    ("BayHStA_AS_Lit_Oe_463_208r", "fol. 208r"),
    ("BayHStA_AS_Lit_Oe_463_209v", "fol. 209v"),
    ("BayHStA_AS_Lit_Oe_463_211r", "fol. 211r"),
    ("BayHStA_AS_Lit_Oe_463_204r", "fol. 204r"),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def line_y_key(ln: ET.Element, ns: dict[str, str]) -> tuple[float, float]:
    bl = ln.find("p:Baseline", ns) if ns else ln.find("Baseline")
    pts_str = bl.attrib.get("points", "") if bl is not None else ""
    if not pts_str:
        co = ln.find("p:Coords", ns) if ns else ln.find("Coords")
        pts_str = co.attrib.get("points", "") if co is not None else ""
    pts = []
    for tok in pts_str.split():
        if "," in tok:
            x, y = tok.split(",", 1)
            pts.append((float(x), float(y)))
    if not pts:
        return (1e9, 1e9)
    return (sum(y for _, y in pts) / len(pts), min(x for x, _ in pts))


def extract_page_text(xml_path: pathlib.Path) -> tuple[str, int, int, int]:
    root = ET.parse(xml_path).getroot()
    ns = {"p": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
    lines_el = root.findall(".//p:TextLine", ns) if ns else root.findall(".//TextLine")
    extracted = []
    damaged_lines = 0
    for ln in lines_el:
        te = ln.find("p:TextEquiv", ns) if ns else ln.find("TextEquiv")
        u = (te.find("p:Unicode", ns) if ns else te.find("Unicode")) if te is not None else None
        if u is None or not u.text:
            continue
        txt = unicodedata.normalize("NFC", " ".join(u.text.split()))
        if not txt:
            continue
        cust = ln.attrib.get("custom", "")
        is_dmg = "damaged" in cust
        if is_dmg:
            damaged_lines += 1
        extracted.append((line_y_key(ln, ns), txt))
    extracted.sort(key=lambda item: item[0])
    out_lines = [txt for _, txt in extracted]
    joined = "\n".join(out_lines) + "\n"
    n_hash = joined.count("#")
    return joined, len(out_lines), damaged_lines, n_hash


def build_stage(src_dir: pathlib.Path, stage_dir: pathlib.Path) -> dict:
    xml_map = {
        p.stem: p
        for p in (src_dir / "transcriptions").rglob("*.xml")
        if "__MACOSX" not in p.parts and not p.name.startswith("._")
    }
    img_map = {
        p.stem: p
        for p in (src_dir / "images").rglob("*")
        if p.suffix.lower() in (".jpg", ".jpeg", ".png")
        and "__MACOSX" not in p.parts
        and not p.name.startswith("._")
    }

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs = []
    manifest_rows = []
    total_chars = 0
    total_lines = 0
    total_damaged = 0
    total_hash = 0

    for stem, folio_label in CHOSEN_PAGES:
        xp = xml_map[stem]
        ip = img_map[stem]
        text, n_lines, n_dmg, n_hash = extract_page_text(xp)

        page_id = stem.replace("BayHStA_AS_Lit_Oe_463_", "Oe463_")
        img_rel = f"pages/{SOURCE}__{page_id}.jpg"
        txt_rel = f"pages/{SOURCE}__{page_id}.txt"
        img_out = stage_dir / img_rel
        txt_out = stage_dir / txt_rel

        im = Image.open(ip).convert("RGB")
        if im.height > MAX_HEIGHT:
            new_w = round(im.width * MAX_HEIGHT / im.height)
            im = im.resize((new_w, MAX_HEIGHT), Image.Resampling.LANCZOS)
        im.save(img_out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        txt_out.write_text(text, encoding="utf-8")

        img_sha = sha256_file(img_out)
        txt_sha = sha256_file(txt_out)
        n_chars = len(text.rstrip("\n"))

        total_chars += n_chars
        total_lines += n_lines
        total_damaged += n_dmg
        total_hash += n_hash

        source_pairs.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "image_file": img_rel,
            "truth_file": txt_rel,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": im.width,
            "height": im.height,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "damaged_lines": n_dmg,
            "unreadable_hash_count": n_hash,
            "folio": folio_label,
        })

        manifest_rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "image_file": img_rel,
            "truth_file": txt_rel,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": im.width,
            "height": im.height,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "image_url": f"https://zenodo.org/records/21438740#images.zip/{stem}.jpg",
            "item_url": ITEM_URL,
            "reference_url": f"https://zenodo.org/records/21438740#transcriptions.zip/{stem}.xml",
            "language": "German",
            "script": "Latn",
            "document_date": "1480s",
            "era": "1480s (Early New High German / Bavarian chancery formulary)",
            "era_bucket": "1000_1750",
            "kind": "Water-damaged 15th-century German chancery formulary manuscript (stained, faded/washed-out ink)",
            "document_type": "Water-damaged medieval chancery formulary codex (BayHStA, AS, Lit. Österreich 463)",
            "publication_city": "Munich (preserved); Austria (origin)",
            "publication_country": "Austria",
            "collection": "Bayerisches Hauptstaatsarchiv, Auswärtige Staaten, Literalien, Österreich 463 (via BBAW / Regesta Imperii, Zenodo 21438740)",
            "contamination": "Clean against CHURRO-DS cbeaba69 (published 2026-07-19, post-CHURRO-DS). See N397-churro-audit.json.",
            "licence": "CC BY 4.0 (Henriette Flohr & Jan Kunzek, BBAW / Regesta Imperii, Zenodo 21438740)",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": "Institutional simplified allographetic diplomatic PAGE-XML transcription (BBAW / Regesta Imperii) sorted top-to-bottom by baseline Y coordinate, NFC-normalized; preserves long-s (ſ), r-rotunda (ꝛ), ezh (ʒ/Ʒ), nasal overline, đ, ', *, virgula (/), punctus elevatus (‧), and rare unreadable '#' markers.",
            "data_source": f"Zenodo 10.5281/zenodo.21438740 ({stem}; transcriptions.zip sha256={TRANSCRIPTIONS_ZIP_SHA256[:12]}…, images.zip sha256={IMAGES_ZIP_SHA256[:12]}…).",
        })

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )
    mrows_path = stage_dir / "manifest_rows.jsonl"
    mrows_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )

    draw_sha = hashlib.sha256(
        "\n".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in source_pairs).encode("utf-8")
    ).hexdigest()
    summary = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "total_damaged_lines": total_damaged,
        "total_unreadable_hash": total_hash,
        "draw_sha256": draw_sha,
        "source_pairs_sha256": sha256_file(pairs_path),
        "transcriptions_zip_sha256": TRANSCRIPTIONS_ZIP_SHA256,
        "images_zip_sha256": IMAGES_ZIP_SHA256,
    }
    (stage_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-dir", type=pathlib.Path, default=DEFAULT_SRC_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    summary = build_stage(args.src_dir, args.stage_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
