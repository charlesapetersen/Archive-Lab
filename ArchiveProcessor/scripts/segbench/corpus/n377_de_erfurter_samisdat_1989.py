#!/usr/bin/env python3
"""Stage N377: Das Erfurter Filterpapier (1989), 12 pages of GDR ecological samizdat typescript.

Closes Tier 1.a slot ``de-type-20c-mimeo-samizdat`` (Postwar German / GDR
mimeographed, carbon-copy & underground typescripts) with 12 clean, single-column
mimeographed/photocopied samizdat pages (pp. 3–9, 11–15; 35,064 chars) from
*Das Erfurter Filterpapier. Organ des 2. Ökumenischen Luftseminars in Erfurt,
22.–24. September 1989* (Umweltbibliothek Berlin / Arche Network, Sept. 1989).

Sources:
- Images: Sächsische Landesbibliothek – Staats- und Universitätsbibliothek
  Dresden (SLUB), Record ``id1893926095`` (Kitodo ``DasErFi_1893926095``,
  ``oai:de:slub-dresden:db:id-1893926095``; ``tif/jpegs/00000004.tif.original.jpg``
  through ``00000016.tif.original.jpg``, native ~2432×3480 px grayscale,
  resized to max-edge 2048 px RGB JPEG q90). No watermark bar on ``original.jpg``.
  Access status: Open Access, rights ``InC/1.0/`` + local terms
  ``https://nutzungshinweis.slub-dresden.de/po-st-dr/1.0/`` (Politischer Samisdat
  DDR 1.0) — private local eval only (``publish_image=False``,
  ``licence_permits_images=False``).
- Transcriptions: SLUB Dresden / TU Dresden Kitodo ``FULLTEXT`` ALTO-wrapped
  full-page transcripts (``FULLTEXT/FULLTEXT_f00000003.xml``–``f00000015.xml``;
  ``<TextBlock ID="transcript-region">``), curated for the DWDS / Text+
  *Politischer Samisdat der DDR (1969–1990)* corpus.

Alignment note (verified visually against scans):
- ``FULLTEXT_f{k:08d}.xml`` corresponds 1:1 to ``{k+1:08d}.tif.original.jpg``
  (printed page ``k``; scan 00000002 is the blank inside cover).
- Printed page numbers (bottom center) are omitted as non-body chrome.
- Selected range: pp. 3–9 (*Sind nur unsere Wälder krank?*) and pp. 11–15
  (*Zum Stand der Rauchgasentschwefelung in der DDR*); skipped p. 10 (table/refs).

GT policy (Tier 2 reference, external-human-unreviewed):
- Preserves original 1989 East German orthography (``daß``, ``muß``, ``Naßwäsche``,
  ``Schadstoffausstoß``), typewriter/samizdat typos (``Haupaufnahmeort``,
  ``Schwermetallle``, ``Vetscshauer``), and ASCII subscript/superscript
  conventions (``SO2``, ``CO2``, ``NOx``, ``m3``, ``m2``).
- One pixel-verified typo fix applied on p. 15 (``img 00000016``):
  ``eo daß das Verfahren`` -> ``so daß das Verfahren``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

STRATUM = "N377"
SOURCE = "de-erfurter-filterpapier-1989"
ITEM_URL = "https://digital.slub-dresden.de/id1893926095/1"
OAI_URL = (
    "https://digital.slub-dresden.de/oai/"
    "?verb=GetRecord&metadataPrefix=mets&identifier=oai:de:slub-dresden:db:id-1893926095"
)
BASE_URL = "https://digital.slub-dresden.de/data/kitodo/DasErFi_1893926095"
LICENCE = (
    "Images & Transcription: SLUB Dresden / TU Dresden Kitodo DasErFi_1893926095 "
    "(InC/1.0 + Politischer Samisdat DDR 1.0, "
    "https://nutzungshinweis.slub-dresden.de/po-st-dr/1.0/; "
    "private local eval only, publish_image=false, licence_permits_images=false)."
)
ALTO_NS = {"alto": "http://www.loc.gov/standards/alto/ns-v2#"}

# (ft_idx / printed_page, scan_img_num, topic)
PAGES = [
    (3, 4, "Sind nur unsere Wälder krank? 1. Das Problem & 2. Die Hauptschadstoffe"),
    (4, 5, "3. Übersicht über die Hauptschadstoffe & 3.1. Staubförmige Luftverunreinigungen"),
    (5, 6, "3.1. end & 3.2. Gasförmige Luftverunreinigungen"),
    (6, 7, "3.2. Gasförmige Luftverunreinigungen (cont.)"),
    (7, 8, "3.2. cont. & 4. Wirkung auf Kinder und Jugendliche"),
    (8, 9, "4. cont. & 5. Zur Geheimhaltung von Umweltdaten"),
    (9, 10, "5. end, Forderungen 1–6 & Literatur (1–6)"),
    (11, 12, "Zum Stand der Rauchgasentschwefelung in der DDR: 1.1–1.3"),
    (12, 13, "1.3 end & 2. Maßnahmen zur Emissionsminderung"),
    (13, 14, "2. cont. & 3. Verfahren der Rauchgasentschwefelung"),
    (14, 15, "3.1–3.2.1. Kalkstein-Additiv-Verfahren (KAV)"),
    (15, 16, "3.2.1. cont. & 3.2.2. Vetschauer Sprühabsorptionsverfahren"),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_fulltext(xml_path: pathlib.Path, printed_page: int) -> str:
    root = ET.parse(xml_path).getroot()
    strings = [s.attrib.get("CONTENT", "") for s in root.findall(".//alto:String", ALTO_NS)]
    raw = "\n".join(strings)
    raw = unicodedata.normalize("NFC", raw)
    # Collapse excess leading/trailing whitespace while preserving paragraph breaks.
    lines = [" ".join(line.split()) for line in raw.splitlines()]
    text = "\n".join(line for line in lines if line).strip()

    if printed_page == 15:
        if "eo daß das Verfahren" not in text:
            raise ValueError("Expected OCR typo 'eo daß das Verfahren' not found on p. 15")
        text = text.replace("eo daß das Verfahren", "so daß das Verfahren", 1)

    return text + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/tmp-slub-samisdat"),
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-stage/N377"),
    )
    ap.add_argument("--max-edge", type=int, default=2048)
    args = ap.parse_args()

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for pp, img_num, topic in PAGES:
        src_img = args.cache / f"img_{img_num:02d}.jpg"
        src_xml = args.cache / f"fulltext_{pp:02d}.xml"
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing {src_img}")
        if not src_xml.is_file():
            raise FileNotFoundError(f"Missing {src_xml}")

        gt_text = extract_fulltext(src_xml, pp)
        page_id = f"p{pp:03d}"
        img_name = f"{SOURCE}__{page_id}.jpg"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        with Image.open(src_img) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            if max(w, h) > args.max_edge:
                scale = args.max_edge / max(w, h)
                rgb = rgb.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
            rgb.save(img_out, format="JPEG", quality=90, optimize=True)
            width, height = rgb.size

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text.strip())
        line_count = len([l for l in gt_text.splitlines() if l.strip()])
        total_chars += chars

        img_url = f"{BASE_URL}/DasErFi_1893926095_tif/jpegs/{img_num:08d}.tif.original.jpg"
        ref_url = f"{BASE_URL}/FULLTEXT/FULLTEXT_f{pp:08d}.xml"

        rows.append(
            {
                "collection": (
                    "SLUB Dresden / TU Dresden — Politischer Samisdat der DDR "
                    "(Kitodo DasErFi_1893926095; oai:de:slub-dresden:db:id-1893926095)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Diplomatic full-page transcription from SLUB Dresden / TU Dresden "
                    "Kitodo FULLTEXT ALTO XML (transcript-region, DWDS/Text+ Politischer "
                    "Samisdat der DDR corpus). Original 1989 East German orthography, "
                    "punctuation, typewriter/samizdat typos (Haupaufnahmeort, Schwermetallle, "
                    "Vetscshauer), and ASCII formulas (SO2, CO2, NOx, m3, m2) preserved. "
                    "Printed bottom-center page numbers omitted as non-body chrome. "
                    "Pixel-verified fix on p. 15: 'eo daß das Verfahren' -> 'so daß das Verfahren'."
                ),
                "doc_type": "typescript",
                "document_date": "1989-09",
                "edition_url": ITEM_URL,
                "era": "Postwar GDR underground samizdat typescript/mimeograph (Sept. 1989, Erfurt/Berlin)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": ITEM_URL,
                "kind": f"GDR underground samizdat mimeographed typescript — Das Erfurter Filterpapier (1989), p. {pp} ({topic})",
                "language": "German",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Erfurt / Berlin",
                "publication_country": "German Democratic Republic",
                "publish_image": False,
                "reference_url": ref_url,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"p. {pp} (SLUB DasErFi_1893926095 img {img_num:08d}, FULLTEXT_f{pp:08d}.xml)",
                "source_work": "Das Erfurter Filterpapier. Organ des 2. Ökumenischen Luftseminars in Erfurt, 22.–24. September 1989 (Arche / Umweltbibliothek Berlin, 1989)",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": line_count,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:6s} | {width}x{height} | {chars:4d} chars | {line_count} paras | {gt_text.splitlines()[0][:50]}")

    pairs_path = args.out / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
