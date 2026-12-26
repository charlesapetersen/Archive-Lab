#!/usr/bin/env python3
"""Stage N413: Calamba Hacienda Report, 1888 (Hispanic Society HC411/602).

Closes Tier 1.a Spanish slot ``es-hw-philippines-pacific-colonial`` (17c-19c
Spanish Philippines colonial archival & missionary correspondence) with 12
visually inspected, spotless, single-page Spanish colonial archival cursive
leaves written on stamped revenue paper (``papel sellado``, ``SELLO 12º Aº
1888 Y 89 · 5 C. DE PESO · N. 1.677.497..500, 493..494``).

Sources:
- Images: Internet Archive ``calamba_reldnic_calamba_1888``
  (Hispanic Society Museum & Library, New York, Hiersemann red portfolio
  ``HC411/602``; PDF ``calamba_reldnic_calamba_1888.pdf``, 25,634,442 bytes,
  SHA-256 ``645c166bf89fff99f43fe9298fa4217ea610290644effb09f6c2e9735f60910d``).
  Native 300 DPI embedded JPEG spreads (4838x3652) were extracted with
  ``pdfimages -j`` and split at the vertical center fold crease into single
  leaves, resized to max 2400 px long edge (JPEG q=90).
- Ground truth: Published human-typeset Spanish edition in *Escritos de Marcelo
  H. del Pilar, Tomo I*, Apéndice B (*Del pueblo de Calamba*, pp. 305-311;
  Manila: Publicaciones de La Biblioteca Nacional, 1970; Internet Archive
  ``del-pilar-la-soberania-monacal-y-cartas``, ``_djvu.txt``), originally
  published as an appendix to *La Soberanía Monacal en Filipinas* (1888).

GT policy (Tier 2 reference, external-human-unreviewed):
- This script reads the downloaded ``soberania_monacal_djvu.txt`` directly,
  strips printed running headers/page numbers/footnotes, rejoins line-break
  hyphens, applies documented DjVu OCR fixes and 6 brief in-line witness
  cross-references physically present on the MS, slices strictly by visual
  page-start anchors matching ``page_01``..``page_12``, and NFC-normalizes.
- Revenue stamp masthead (``SELLO 12º Aº 1888 Y 89 · 5 C. DE PESO · N. ...``)
  is excluded consistently from body GT on every stamped recto page.
- Conservative rights: ``publish_image=false``, ``licence_permits_images=false``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata
from PIL import Image

STRATUM = "N413"
SOURCE = "es-calamba-hacienda-1888"
WORK_URL = "https://archive.org/details/calamba_reldnic_calamba_1888"
REF_URL = "https://archive.org/details/del-pilar-la-soberania-monacal-y-cartas"
LICENCE = (
    "Images: Hispanic Society Museum & Library HC411/602 archival MS (1888) "
    "mirrored on Internet Archive (calamba_reldnic_calamba_1888; "
    "publish_image=false conservatively). GT: Public-domain 1888 report edited "
    "in Escritos de Marcelo H. del Pilar, Tomo I, Apéndice B, pp. 305-311 "
    "(Manila: La Biblioteca Nacional, 1970; IA del-pilar-la-soberania-monacal-y-cartas)."
)
CONVENTION = (
    "External human-typeset Spanish edition (Escritos de Marcelo H. del Pilar, "
    "Tomo I, Apéndice B, pp. 305-311, 1970; IA del-pilar-la-soberania-monacal-y-cartas) "
    "sliced directly by visual page-start anchors across 12 split single leaves "
    "of Hispanic Society HC411/602 (1888). DjVu OCR glitches corrected against "
    "print/pixels; line-break hyphens rejoined; running headers, printed footnotes, "
    "and pre-printed papel sellado revenue stamps excluded; 6 brief in-line witness "
    "cross-references present on the MS retained; NFC normalized."
)

# Minimal DjVu OCR fixes + MS-visible in-line witness cross-references
TEXT_PATCHES: list[tuple[str, str]] = [
    # Remove printed footnote block on p. 305 and page headers 306..310
    ("1 Publicado en el Apéndice del libro titulado La Soberanía Monacal clel Marcelo H. del Pilar* y mencionado en artículos de la Solidaridad Tomo I, primera serie. 2 Según dos oficiales de la Hacienda, los terrenos labrados ascienden á 1,200 quiñones.", ""),
    ("cuando menos.1 2", "cuando menos. (1)"),
    (" 306 APÉNDICE B ", " "),
    (" 307 ESCRITOS DE MARCELO H. DEL PILAR ", " "),
    (" 308 APÉNDICE B ", " "),
    (" 309 ESCRITOS DE MARCELO H. DEL PILAR ", " "),
    (" 310 APÉNDICE B ", " "),
    # Documented DjVu OCR fixes verified against print/pixels
    ("l.°", "1.º"),
    ("1. °", "1.º"),
    ("2. °", "2.º"),
    ("3. °", "3.º"),
    ("4. °", "4.º"),
    ("5. °", "5.º"),
    ("1.a ", "1.ª "),
    ("2. a ", "2.ª "),
    ("3. a ", "3.ª "),
    ("4. a ", "4.ª "),
    ("5. a ", "5.ª "),
    ("6. a ", "6.ª "),
    ("invistiendo", "invirtiendo"),
    ("se cuidan y se tasan", "se miden y se tasan"),
    ("pagai'", "pagar"),
    ("transí je", "transige"),
    ("perder; todo terreno", "perder todo terreno"),
    ("particelas", "partidas"),
    ("exhorbitantemente", "exorbitantemente"),
    ("a ún precio", "á un precio"),
    ("arastraría", "arrastraría"),
    ("pretenciones", "pretensiones"),
    ("consideracciones", "consideraciones"),
    ("del' que", "del que"),
    ("que no han de ser más válidos ante un tribunal", "que no han de ser más válidos ante el tribunal"),
    # 6 brief MS-visible in-line witness refs omitted in the 1970 print
    ("adjunta relación. Semejante", "adjunta relación. (Vease al final) Semejante"),
    ("anual forzosa. 2.º", "anual forzosa. (Vease la relacion Don Francisco Elepaño) 2.º"),
    ("han sido talados. En los que", "han sido talados. (Vease la relación D. Rosalio Alcala); los en que"),
    ("pero si muy venal. Sin esta", "pero sí muy venal. (V. la rel Dn Laureano Banatin) Sin esta"),
    ("gastos de la destrucción. La falta", "gastos de la destrucción. (V. la rel Dn Lucas Quintero). La falta"),
    ("inferior al de entonces. 4.º", "inferior al de entonces. (V. la rel Dn Francisco Rizal y Dn Mariano Herbosa) 4.º"),
]

# (page_id, src_img_name, source_page_label, kind_note, start_anchor, end_anchor_exclusive)
PAGES: list[tuple[str, str, str, str, str, str]] = [
    ("p01_s497r", "page_01.jpg", "PDF p. 3 (papel sellado N. 1.677.497 recto)",
     "Opening provincial order of 30 Dec 1887 & beginning of Calamba report",
     "En 30 de diciembre", "los linderos levantados"),
    ("p02_s497v", "page_02.jpg", "PDF p. 4L (papel sellado N. 1.677.497 verso)",
     "Hacienda boundaries (Calamba, Biga, Maquiling) & increase of products",
     "los linderos levantados", "grandes capitales, á medida"),
    ("p03_s498r", "page_03.jpg", "PDF p. 4R (papel sellado N. 1.677.498 recto)",
     "Arbitrary rent increases, double taxation on rice/cane fields & town lots",
     "grandes capitales, á medida", "todo, no es perito"),
    ("p04_s498v", "page_04.jpg", "PDF p. 5L (papel sellado N. 1.677.498 verso)",
     "Town lot measurements, cockpit rent increase & seed-measure assessments",
     "todo, no es perito", "de pesos invertidos"),
    ("p05_s499r", "page_05.jpg", "PDF p. 5R (papel sellado N. 1.677.499 recto)",
     "Faulty dam expenses & tenant discouragement from arbitrary dispossession",
     "de pesos invertidos", "los terrenos se miden"),
    ("p06_s499v", "page_06.jpg", "PDF p. 6L (papel sellado N. 1.677.499 verso)",
     "Simulated land surveys, opaque receipts & locust/sugar crisis rebate",
     "los terrenos se miden", "con muchos no"),
    ("p07_s500r", "page_07.jpg", "PDF p. 6R (papel sellado N. 1.677.500 recto)",
     "Rizal/Herbosa citation, indigent-lot liability & capital exhaustion",
     "con muchos no", "ello los bosques"),
    ("p08_s500v", "page_08.jpg", "PDF p. 7L (papel sellado N. 1.677.500 verso)",
     "Economic decline of Calamba, decline in students & plea for formal contract",
     "ello los bosques", "las pretensiones y títulos"),
    ("p09_s493r", "page_09.jpg", "PDF p. 7R (papel sellado N. 1.677.493 recto)",
     "Closing of 8 Jan 1888 report & beginning of post-report memoria on threats",
     "las pretensiones y títulos", "en lo más mínimo"),
    ("p10_s493v", "page_10.jpg", "PDF p. 8L (papel sellado N. 1.677.493 verso)",
     "Ten-thousand-peso threat, syndic's letter & forcible eviction attempts",
     "en lo más mínimo", "pronta y directa"),
    ("p11_s494r", "page_11.jpg", "PDF p. 8R (papel sellado N. 1.677.494 recto)",
     "Petition for direct intervention, separation of interests & consideration 1a",
     "pronta y directa", "en su moralidad"),
    ("p12_s494v", "page_12.jpg", "PDF p. 9L (papel sellado N. 1.677.494 verso)",
     "Considerations 1a-4a: morality, coffee/abaca insecurity, town lots & tithes",
     "en su moralidad", "sólo éstos constituyen"),
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_normalized_apendice_b(raw_txt_path: pathlib.Path) -> str:
    raw = raw_txt_path.read_text(encoding="utf-8", errors="replace")
    start = raw.index("En 30 de diciembre")
    end = raw.index("Suscriben más de 70 firmantes.") + len("Suscriben más de 70 firmantes.")
    s = raw[start:end]
    # Remove soft-hyphen line breaks produced by IA DjVu OCR
    s = re.sub(r"\u00ad\s*\n\s*", "", s)
    s = re.sub(r"-\s*\n\s*", "", s)
    s = re.sub(r"\s+", " ", s)
    for old, new in TEXT_PATCHES:
        s = s.replace(old, new)
    s = re.sub(r"\s+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def slice_page(full_text: str, start_anchor: str, end_anchor: str) -> str:
    lo = full_text.lower()
    i = lo.find(start_anchor.lower())
    if i < 0:
        raise ValueError(f"start anchor not found: {start_anchor!r}")
    j = lo.find(end_anchor.lower(), i + len(start_anchor))
    if j < 0:
        raise ValueError(f"end anchor not found: {end_anchor!r} (after {start_anchor!r})")
    return unicodedata.normalize("NFC", full_text[i:j].strip())


def stage(out_dir: pathlib.Path, img_dir: pathlib.Path, raw_txt_path: pathlib.Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    full_text = load_normalized_apendice_b(raw_txt_path)

    rows = []
    for pid, src_name, src_page, kind_note, start_a, end_a in PAGES:
        src_path = img_dir / src_name
        if not src_path.exists():
            raise FileNotFoundError(f"missing split image: {src_path}")
        txt = slice_page(full_text, start_a, end_a) + "\n"
        stem = f"{SOURCE}__{pid}"
        out_img = pages_dir / f"{stem}.jpg"
        out_txt = pages_dir / f"{stem}.txt"

        raw_img = src_path.read_bytes()
        out_img.write_bytes(raw_img)
        with Image.open(out_img) as im:
            w, h = im.size
        out_txt.write_text(txt, encoding="utf-8")
        txt_bytes = out_txt.read_bytes()

        rows.append(
            {
                "collection": (
                    "Hispanic Society Museum & Library (HC411/602, Hiersemann red portfolio) "
                    "via Internet Archive calamba_reldnic_calamba_1888; GT from Escritos de "
                    "Marcelo H. del Pilar, Tomo I, Apéndice B (1970)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit (metadata, passage, exact "
                    "image SHA-256, held-out perceptual)."
                ),
                "convention": CONVENTION,
                "doc_type": "handwriting",
                "document_date": "1888",
                "edition_url": WORK_URL,
                "era": "19c Spanish Philippines colonial archival petition / report (1888, Calamba, Laguna)",
                "gt_origin": "external-human-unreviewed",
                "height": h,
                "image": f"pages/{stem}.jpg",
                "image_sha256": sha256_bytes(raw_img),
                "image_url": WORK_URL,
                "item_url": WORK_URL,
                "kind": f"19c Spanish Philippines archival cursive — Calamba Hacienda Report ({kind_note})",
                "language": "Spanish",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": pid,
                "publication_city": "Calamba",
                "publication_country": "Philippines",
                "publish_image": False,
                "reference_url": REF_URL,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": f"{stem}.jpg",
                "source_page": src_page,
                "source_work": (
                    "Relación de Nicolás Llamas, gobernadorcillo, sobre la hacienda de los PP. "
                    "Domínicos en el pueblo de Calamba (1888; drafted by José Rizal)"
                ),
                "stratum": STRATUM,
                "truth": f"pages/{stem}.txt",
                "truth_chars": len(txt.rstrip("\n")),
                "truth_lines": len(txt.rstrip("\n").splitlines()),
                "truth_sha256": sha256_bytes(txt_bytes),
                "width": w,
            }
        )

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages -> {pairs_path}")
    print(f"Total chars: {sum(r['truth_chars'] for r in rows)}")
    print(f"source-pairs.jsonl sha256: {sha256_bytes(pairs_path.read_bytes())}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=pathlib.Path, required=True)
    default_root = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/es-hw-philippines-calamba-1888"
    ap.add_argument("--images", type=pathlib.Path, default=default_root / "split_12")
    ap.add_argument("--raw-txt", type=pathlib.Path, default=default_root / "soberania_monacal_djvu.txt")
    args = ap.parse_args()
    stage(args.out, args.images, args.raw_txt)


if __name__ == "__main__":
    main()
