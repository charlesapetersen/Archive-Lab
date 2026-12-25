#!/usr/bin/env python3
"""Stage N361 — Swiss Federal Census Forms, Canton of Valais (1870, 12 pages, Cat 7).

Source: Archives de l'État du Valais / Valais Time Machine (`PonteIneptique/valais-recensement`,
CC0 1.0 Universal, `https://github.com/PonteIneptique/valais-recensement`).

Selected 12 cohesive French-language pre-printed 1870 Swiss federal census forms filled in
by hand (`data/fr/1870/`) spanning 7 districts and 11 communes across the Canton of Valais:
  Conthey, Bourg-St-Pierre, Orsières (2), Sembrancher, Vollèges, St-Martin (Hérens),
  Isérables, Saxon, Val-d'Illiez, Savièse, Collonges.

Ground truth combines:
  1. Verbatim pre-printed 1870 Swiss federal census boilerplate (Form A title, boxes,
     column headings, footer certification line) verified directly from the scans.
  2. Human-transcribed handwritten field entries extracted from the companion ALTO XML
     files (ordered top-to-bottom by row cluster, left-to-right by column coordinate),
     with 3 visually verified fixes for `<>` / typo markers (`1<>` -> `12`, `<>` -> `2`,
     `Genoud Pierre Français` -> `Genoud Pierre François`).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

STRATUM = "N361"
SOURCE = "valais-census-forms-1870"
REPO_URL = "https://github.com/PonteIneptique/valais-recensement"
LICENCE = (
    "CC0 1.0 Universal (PonteIneptique/valais-recensement / "
    "Archives de l'État du Valais; publish_image=false)"
)
MAX_LONG_EDGE = 2048
JPEG_QUALITY = 88

CONVENTION = (
    "Original-script 19th-century French Unicode NFC. Combines the verbatim pre-printed "
    "1870 Swiss federal census Form A template (title, header labels, column headings, footer "
    "certification) with human-verified handwritten entries extracted from the companion "
    "ALTO XML files in row-then-column reading order. Historical spellings, abbreviations, "
    "and ditto marks (\" / id. / idem) retained verbatim."
)
CONTAMINATION = (
    "IN CHURRO-DS train split (release cbeaba69, shards train-00056/57/64/65: 8 of 12 pages "
    "in train, 0 in dev/test; 4 pages absent from CHURRO-DS: Conthey_273, Iserables_117, "
    "Saviese_164, Collonges_048). Exclude CHURRO-3B and any CHURRO-DS-trained model from "
    "scoring on N361. Audited via pinned churro_audit_stream.py."
)

# (stem, commune_label, district_label)
SELECTION = [
    ("AEV_3090_1870_Conthey_Conthey_273", "Conthey", "Conthey"),
    ("AEV_3090_1870_Entremont_Bourg-St-Pierre_055", "Bourg-Saint-Pierre", "Entremont"),
    ("AEV_3090_1870_Entremont_Orsieres_001", "Orsières (La Douay)", "Entremont"),
    ("AEV_3090_1870_Entremont_Orsieres_186", "Orsières (Somlaproz)", "Entremont"),
    ("AEV_3090_1870_Entremont_Sembrancher_054", "Sembrancher", "Entremont"),
    ("AEV_3090_1870_Entremont_Volleges_070", "Vollèges (Chemin)", "Entremont"),
    ("AEV_3090_1870_Herens_St-Martin_067", "Saint-Martin (Eison)", "Hérens"),
    ("AEV_3090_1870_Martigny_Iserables_117", "Isérables", "Martigny"),
    ("AEV_3090_1870_Martigny_Saxon_018", "Saxon (Gottefrey)", "Martigny"),
    ("AEV_3090_1870_Monthey_Val_Illiez_128", "Val-d'Illiez", "Monthey"),
    ("AEV_3090_1870_Sion_Saviese_164", "Savièse", "Sion"),
    ("AEV_3090_1870_St-Maurice_Collonges_048", "Collonges", "Saint-Maurice"),
]

# Visually verified fixes for ALTO `<>` placeholders / clear keying typos
TEXT_FIXES: dict[tuple[str, str], str] = {
    ("AEV_3090_1870_Conthey_Conthey_273", "1<>"): "12",
    ("AEV_3090_1870_Sion_Saviese_164", "<>"): "2",
    ("AEV_3090_1870_Entremont_Bourg-St-Pierre_055", "Genoud Pierre Français"): "Genoud Pierre François",
}

PRINTED_TITLE = [
    "Recensement fédéral de la population au 1er Décembre 1870.",
    "A. Etat des personnes présentes dans le domicile du ménage pendant la nuit du 30 Novembre au 1er Décembre 1870.",
    "Avant de remplir les colonnes ci-dessous, on doit lire avec soin les directions fournies au verso du présent bulletin et les titres des rubriques.",
    "On doit veiller à ce que toutes les indications concernant une même personne se trouvent sur la ligne où son nom est inscrit.",
]

PRINTED_TABLE_HEADER = (
    "Nom de famille. | Prénoms. | Position dans le ménage. | Sexe (Masculin / Féminin) | "
    "Jour, mois et année de la naissance. | Etat civil. | Commune d'origine. | "
    "Canton ou pays d'origine. | Séjour (Depuis quand? / En passage.) | Religion. | "
    "Profession ou condition des personnes au-dessus de 15 ans."
)

PRINTED_FOOTER_INFIRMITIES = (
    "Des personnes ci-dessus désignées sont: Aveugle, le N° Sourd-muet, le N° Atteint de maladie mentale, le N°"
)
PRINTED_CERT = (
    "Le soussigné certifie que les tableaux A et B sont conformes à l'état du ménage le matin du 1er Décembre 1870:"
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def encode_jpeg(src_bytes: bytes) -> tuple[bytes, int, int]:
    with Image.open(io.BytesIO(src_bytes)) as im:
        im = im.convert("RGB")
        w, h = im.size
        long_edge = max(w, h)
        if long_edge > MAX_LONG_EDGE:
            scale = MAX_LONG_EDGE / float(long_edge)
            w = max(1, int(round(w * scale)))
            h = max(1, int(round(h * scale)))
            im = im.resize((w, h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        return buf.getvalue(), w, h


def parse_alto(stem: str, xml_path: Path) -> tuple[list[tuple[int, int, str]], int, int]:
    root = ET.parse(xml_path).getroot()
    ns = {"a": root.tag.split("}")[0].strip("{")}
    page = root.find(".//a:Page", ns)
    assert page is not None, f"Missing Page element in {xml_path}"
    w, h = int(page.attrib["WIDTH"]), int(page.attrib["HEIGHT"])
    items: list[tuple[int, int, str]] = []
    for tb in root.findall(".//a:TextBlock", ns):
        for tl in tb.findall("a:TextLine", ns):
            txt = " ".join(
                s.attrib.get("CONTENT", "")
                for s in tl.findall("a:String", ns)
                if s.attrib.get("CONTENT")
            )
            txt = unicodedata.normalize("NFC", txt).strip()
            if not txt:
                continue
            txt = TEXT_FIXES.get((stem, txt), txt)
            x = int(float(tl.attrib.get("HPOS", 0)))
            y = int(float(tl.attrib.get("VPOS", 0)))
            items.append((y, x, txt))
    items.sort()
    return items, w, h


def estimate_slope(items: list[tuple[int, int, str]]) -> float:
    """Estimate tiny scan tilt (dy/dx) from table items sharing a physical row."""
    if len(items) < 6:
        return 0.0
    # Use the first anchor cell (leftmost, x < 600) vs distant cells (x > 2500)
    # to find the exact horizontal tilt across the form without matching column spacing.
    left = [y for y, x, _ in items if x < 500]
    right = [y for y, x, _ in items if x > 2800]
    if not left or not right:
        return 0.0
    best_slope = 0.0
    best_err = float("inf")
    for step in range(-30, 31):
        s = step * 0.001  # -0.030 .. +0.030
        err = 0.0
        for y, x, _ in items:
            if x > 1800:
                y_adj = y - s * x
                d = min(abs(y_adj - ly) for ly in left)
                err += min(d, 60.0)
        if err < best_err:
            best_err = err
            best_slope = s
    return best_slope


def cluster_rows(items: list[tuple[int, int, str]], y_tol: int = 45) -> list[list[tuple[int, int, str]]]:
    if not items:
        return []
    slope = estimate_slope(items)
    adj = sorted(((y - slope * x, y, x, t) for y, x, t in items), key=lambda r: r[0])
    rows: list[list[tuple[int, int, str]]] = []
    cur: list[tuple[float, int, int, str]] = [adj[0]]
    cur_y = adj[0][0]
    for it in adj[1:]:
        if abs(it[0] - cur_y) <= y_tol:
            cur.append(it)
            cur_y = sum(c[0] for c in cur) / len(cur)
        else:
            rows.append([(y, x, t) for _, y, x, t in sorted(cur, key=lambda r: r[2])])
            cur = [it]
            cur_y = it[0]
    rows.append([(y, x, t) for _, y, x, t in sorted(cur, key=lambda r: r[2])])
    return rows


def build_page_text(stem: str, xml_path: Path) -> str:
    items, w, h = parse_alto(stem, xml_path)
    top = [(y, x, t) for y, x, t in items if y < h * 0.25]
    mid = [(y, x, t) for y, x, t in items if h * 0.25 <= y <= h * 0.88]
    bot = [(y, x, t) for y, x, t in items if y > h * 0.88]

    out_lines: list[str] = list(PRINTED_TITLE)

    # Top header fields (left box & right box in ALTO order)
    if top:
        out_lines.append(" ".join(t for _, _, t in sorted(top, key=lambda r: (r[0], r[1]))))

    out_lines.append(PRINTED_TABLE_HEADER)

    # Table body rows clustered by deskewed vertical coordinate
    for row in cluster_rows(mid, y_tol=45):
        out_lines.append(" ".join(t for _, _, t in row))

    out_lines.append(PRINTED_FOOTER_INFIRMITIES)
    if bot:
        out_lines.append(f"{PRINTED_CERT} " + " ".join(t for _, _, t in sorted(bot, key=lambda r: (r[0], r[1]))))
    else:
        out_lines.append(PRINTED_CERT)

    text = unicodedata.normalize("NFC", "\n".join(out_lines)).strip()
    for ch in text:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF):
            raise ValueError(f"{stem}: forbidden codepoint U+{cp:04X}")
    return text


def stage(raw_dir: Path, out_dir: Path) -> list[dict]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for idx, (stem_src, commune, district) in enumerate(SELECTION, start=1):
        src_img = raw_dir / f"{stem_src}.jpg"
        src_xml = raw_dir / f"{stem_src}.xml"
        raw_img_bytes = src_img.read_bytes()
        jpg_bytes, w, h = encode_jpeg(raw_img_bytes)
        text = build_page_text(stem_src, src_xml)
        txt_bytes = (text + "\n").encode("utf-8")

        page_id = f"valais1870_{idx:02d}"
        stem = f"{SOURCE}__{page_id}"
        (pages_dir / f"{stem}.jpg").write_bytes(jpg_bytes)
        (pages_dir / f"{stem}.txt").write_bytes(txt_bytes)

        raw_url = f"https://raw.githubusercontent.com/PonteIneptique/valais-recensement/main/data/fr/1870/{stem_src}.jpg"
        rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "source_page": f"data/fr/1870/{stem_src}.jpg",
            "source_work": f"Recensement fédéral de la population 1870 — {commune} (district de {district}, Valais)",
            "collection": "Archives de l'État du Valais / Valais Time Machine (PonteIneptique/valais-recensement)",
            "era": "1800_1899",
            "document_date": "1870-12-01",
            "kind": "pre-printed 1870 Swiss federal census form filled in by hand",
            "doc_type": "mixed",
            "publication_city": "Sion",
            "publication_country": "Switzerland",
            "language": "French",
            "script": "Latn",
            "medium": "ledger_form",
            "image": f"pages/{stem}.jpg",
            "truth": f"pages/{stem}.txt",
            "image_sha256": sha256_bytes(jpg_bytes),
            "truth_sha256": sha256_bytes(txt_bytes),
            "source_raw_sha256": sha256_bytes(raw_img_bytes),
            "image_url": raw_url,
            "edition_url": REPO_URL,
            "item_url": raw_url,
            "reference_url": REPO_URL,
            "width": w,
            "height": h,
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
            "licence": LICENCE,
            "publish_image": False,
            "licence_permits_images": False,
            "gt_origin": "external-human-unreviewed",
            "has_mixed_print_hw": True,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
        })

    manifest_path = out_dir / "source-pairs.jsonl"
    manifest_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages -> {out_dir}")
    print(
        f"Total chars: {sum(r['truth_chars'] for r in rows)}, "
        f"lines: {sum(r['truth_lines'] for r in rows)}, "
        f"bytes: {sum((out_dir / r['image']).stat().st_size for r in rows):,}"
    )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging-valais-recensement-fr/raw",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging-valais-recensement-fr/stage-v1",
    )
    args = parser.parse_args()
    stage(args.raw, args.out)


if __name__ == "__main__":
    main()
