#!/usr/bin/env python3
"""Stage L155: 40 pages of sixteenth-century Aljamiado (Old Spanish in Arabic
script) from the IRHAS v1.0.0 dataset (doi 10.5281/zenodo.21824878).

Truth is the dataset's ALTO transcription (human transcriber and a second human
reviewer), extracted by the fixed rules below; nothing is authored, checked or
corrected by an LLM or against the scans.

Selection, from two manuscripts transcribed from scratch: pages with no
struck-through or masked correction ({}), no digit, no marginal addition, none
of the formulaic Arabic in ARABIC and at least 10 lines. All such BNE MSS/5313
openings, filled to 40 with evenly spaced pages of FDHCA L528.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import common as corpus

STRATUM = "L155"
SOURCE = "es-aljamiado-irhas"
PAGES = 40
DOI = "https://doi.org/10.5281/zenodo.21824878"
INPUT_SHA256 = "ec044741b508d6def363e6e57b3dd96aa2b83539e7a503f829b646600bb36d34"
NS = "{http://www.loc.gov/standards/alto/ns-v4#}"
BNE = "madrid-bne-mss-5313"
L528 = "zaragoza-fdhca-l528-1r-v-2v-47v"
ARABIC = ["الرحمن", "الرحيم", "قل هو", "لا اله", "سبحان", "ربنا", "اعوذ", "الحمد"]

MANUSCRIPTS = {
    BNE: {
        "collection": "Madrid, Biblioteca Nacional de España, MSS/5313, ff. 182r-195v (IRHAS)",
        "kind": "Aljamiado manuscript narrative (hadith of Salman), two-page opening",
        "item_url": "http://bnedigital.bne.es/bd/es/card?id=4a2d42f9-3b7b-41e9-8e14-b61be80d2084",
        "images": "Manuscript images: Biblioteca Nacional de España, CC BY.",
        "city": "Madrid",
    },
    L528: {
        "collection": "Zaragoza, Fundación de las Cortes de Aragón, L528, Libro de las lunas (IRHAS)",
        "kind": "Aljamiado manuscript calendar treatise, one page",
        "item_url": "https://www.cortesaragon.es/fondoHistorico/es/consulta/registro.do?id=235",
        "images": "Manuscript images: Fundación de las Cortes de Aragón, CC BY-NC-ND.",
        "city": "Zaragoza",
    },
}

LICENCE = (
    "Transcription: IRHAS v1.0.0 (O. Brisville-Fertin, annotator R. Bensalah), "
    "CC BY-SA 4.0 per the deposit's README. {images} Sealed extension holdout "
    "(publish_image: false)."
)

CONVENTION = (
    "Aljamiado: Old Spanish in Maghribi-style vocalised Arabic script, transcribed "
    "in Arabic script, graphemically and with all vowel marks. Manuscript lines in "
    "reading order, right page before left in an opening; a heading set apart on "
    "one visual line may be its own line. Maghribi fa and qaf as U+06A2 and "
    "U+06A7; only the three-dot punctuation mark is kept. Folio numbers, "
    "catchwords and ornaments are not transcribed. NFC."
)

CONTAMINATION = (
    "The dataset is public (2026). No CHURRO-DS overlap found in the pre-check. "
    "The hadith of Salman survives in several manuscripts and has printed "
    "editions, so model exposure to the text cannot be excluded. The dataset's "
    "own recognition model (restricted, Zenodo 23805789) trained on these pages "
    "and must not be scored on them."
)


def page_number(path: Path) -> int:
    return int(re.search(r"_(\d+)\.chocomufin\.xml$", path.name).group(1))


def read_alto(path: Path) -> tuple[str, bool]:
    """Body text in the file's reading order, and whether there is a marginal addition."""
    root = ET.parse(path).getroot()
    labels = {t.get("ID"): t.get("LABEL") for t in root.iter(f"{NS}OtherTag")}
    lines, margin = [], False
    for block in root.iter(f"{NS}TextBlock"):
        zone = labels.get(block.get("TAGREFS"))
        texts = [
            " ".join(s.get("CONTENT") for s in line.findall(f"{NS}String")).strip()
            for line in block.iter(f"{NS}TextLine")
        ]
        if zone == "MarginTextZone" and any(texts):
            margin = True
        elif zone in ("MainZone", None):
            lines += [" ".join(t.split()) for t in texts if t]
    return unicodedata.normalize("NFC", "\n".join(lines)), margin


def eligible(text: str, margin: bool) -> bool:
    bare = re.sub("[ً-ٰٕ]", "", text)
    return not (
        margin
        or re.search(r"[{}\d]", text)
        or any(phrase in bare for phrase in ARABIC)
        or len(text.splitlines()) < 10
    )


def select(data: Path) -> list[tuple[str, Path, str]]:
    pools = {}
    for name, pattern in ((BNE, "*.chocomufin.xml"), (L528, "El_Libro_de_las_Lunas.pdf_page_*.chocomufin.xml")):
        pool = []
        for path in sorted((data / name).glob(pattern), key=page_number):
            text, margin = read_alto(path)
            if eligible(text, margin):
                pool.append((name, path, text))
        pools[name] = pool
    want = PAGES - len(pools[BNE])
    step = len(pools[L528]) / want
    if step < 1:
        raise ValueError("not enough eligible pages")
    return pools[BNE] + [pools[L528][int((i + 0.5) * step)] for i in range(want)]


def stage(data: Path, out_dir: Path) -> None:
    chosen = select(data)
    digest = hashlib.sha256()
    for _, xml, _ in chosen:
        image = xml.with_name(xml.name.removesuffix(".chocomufin.xml") + ".png")
        digest.update((corpus.sha256(xml) + corpus.sha256(image)).encode("ascii"))
    if digest.hexdigest() != INPUT_SHA256:
        raise ValueError(f"input files changed: {digest.hexdigest()}")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, xml, truth in chosen:
        meta = MANUSCRIPTS[name]
        number = page_number(xml)
        pid = f"{'bne5313' if name == BNE else 'l528'}-p{number:03d}"
        source_png = xml.with_name(xml.name.removesuffix(".chocomufin.xml") + ".png")
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        with Image.open(source_png) as im:
            rgba = im.convert("RGBA")
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.getchannel("A"))
        flat.save(image, "JPEG", quality=95)
        text.write_bytes((truth + "\n").encode("utf-8"))
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": number,
            "source_reference": f"IRHAS v1.0.0 data/{name}/{xml.name}",
            "source_metadata_sha256": corpus.sha256(xml),
            "collection": meta["collection"],
            "language": "Old Spanish",
            "script": "Arab",
            "era": "16th century (dataset dates the manuscript 1500-1599)",
            "document_date": "1500/1599",
            "document_type": "handwriting",
            "publication_city": meta["city"],
            "publication_country": "Spain",
            "kind": meta["kind"],
            "item_url": meta["item_url"],
            "image_url": DOI,
            "reference_url": DOI,
            "licence": LICENCE.format(images=meta["images"]),
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": flat.width,
            "height": flat.height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows):,} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir", type=Path, help="the extracted deposit's data/ directory")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.data_dir, args.out_dir)


if __name__ == "__main__":
    main()
