#!/usr/bin/env python3
"""Stage one photographed sandstone face per object from Ochała's Ghazali edition."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata


PDF_SHA256 = "e79fd78001fb235e34fd7ebe43d210957f0efccd7742544ab3f7f7fd76224caa"
EDITION = "https://www.brepols.net/products/IS-9782503600642-1"
SOURCE = "ochala-ghazali-coptic-sandstone"
COLLECTION = "Life and Death at a Nubian Monastery (Grzegorz Ochała, Brepols, 2022)"
CONVENTION = (
    "One native grayscale photograph of a sandstone inscription. Original-script Coptic letters and "
    "letter marks in edition order, with edition line breaks. Excludes supplied, expanded, and "
    "unreadable text, line numbers, editorial punctuation, and decorative symbols."
)

# Catalogue number -> pdfimages index, published text spans (PDF page, inclusive
# pdftotext -raw lines), DBMNT number where present in the edition.
OBJECTS = {
    17: (148, [(128, 64, 67), (129, 2, 14)], 4209),
    18: (149, [(130, 2, 17)], 681),
    # The photo supports the first five lines. The edition also uses a drawing.
    21: (152, [(134, 7, 11)], 1417),
    46: (182, [(158, 7, 17)], 3124),
    70: (208, [(176, 4, 17)], 4207),
    73: (213, [(183, 63, 74)], 4206),
    # Compare only the lower lines preserved in the photographed state.
    102: (245, [(209, 11, 16)], 4204),
    103: (246, [(209, 58, 64)], 4205),
    106: (250, [(211, 30, 36)], 4237),
    128: (272, [(225, 54, 61)], 4210),
    129: (273, [(226, 31, 34)], 4249),
}

EDITORIAL = re.compile(r"\[[^\[\]]*\]|\([^()]*\)|<[^<>]*>")
LAYOUT_NOTES = re.compile(r"\b(?:vac\.|traces\b)")
NON_LETTERS = re.compile(r"[^\u2c80-\u2ce4\u03e2-\u03ef\u0304\u0307\u0308\u0305\ufe24-\ufe26\s]")


def edition_line(raw: str) -> str:
    line = re.sub(r"^\s*\d+\s+", "", raw)
    previous = None
    while line != previous:
        previous = line
        line = EDITORIAL.sub("", line)
    line = LAYOUT_NOTES.sub("", line)
    # The only ASCII letter remaining in the selected spans is the publisher's
    # Latin-looking omicron in no. 18, line 15. Preserve its omicron value.
    line = re.sub(r"(?<=ⲉϥⲉϣ)o(?=ⲡⲉ)", "ⲟ", line)
    line = line.replace("\u0323", "").replace("⸌", "").replace("⸍", "")
    if re.search(r"[\[\]()<>\d]|[A-Za-z]", line):
        raise ValueError("unexpected editorial notation or alphabet in an edition line")
    if any(unicodedata.category(c).startswith("L") and NON_LETTERS.fullmatch(c) for c in line):
        raise ValueError("unexpected script in an edition line")
    line = NON_LETTERS.sub("", line)
    return unicodedata.normalize("NFC", " ".join(line.split()))


def stage(pdf: Path, output: Path, stratum: str) -> None:
    if sha256(pdf.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError("PDF differs from the source used to verify the plate and line offsets")
    raw = subprocess.run(["pdftotext", "-raw", str(pdf), "-"], check=True,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode("utf-8")
    pages = [page.splitlines() for page in raw.split("\f")]
    if len(pages) != 341:
        raise ValueError("expected 340 PDF pages")

    with tempfile.TemporaryDirectory(prefix="ghazali-plates-") as extraction:
        prefix = Path(extraction) / "photo"
        subprocess.run(["pdfimages", "-all", str(pdf), str(prefix)], check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        entries = []
        files = {}
        for number, (image_index, spans, dbmnt) in OBJECTS.items():
            page_id = f"ghazali-{number:03d}"
            image = prefix.with_name(f"photo-{image_index:03d}.jpg").read_bytes()
            lines = [edition_line(raw_line) for page, first, last in spans
                     for raw_line in pages[page - 1][first - 1:last]]
            truth = "\n".join(line for line in lines if line) + "\n"
            if len(truth.strip()) < 25 or len(truth.splitlines()) < 4:
                raise ValueError(f"{page_id}: too little aligned text, check the PDF extractor")
            image_path = f"pages/{SOURCE}__{page_id}.jpg"
            truth_path = f"pages/{SOURCE}__{page_id}.txt"
            files[image_path] = image
            files[truth_path] = truth.encode("utf-8")
            entries.append({
                "stratum": stratum,
                "source": SOURCE,
                "page_id": page_id,
                "image_path": image_path,
                "truth_path": truth_path,
                "image_sha256": sha256(files[image_path]).hexdigest(),
                "truth_sha256": sha256(files[truth_path]).hexdigest(),
                "source_sha256": PDF_SHA256,
                "truth_chars": len(truth.strip()),
                "language": "Coptic",
                "script": "Copt",
                "era": "Late 7th–10th century CE (editorial dating)",
                "kind": "Coptic funerary epigraphy on sandstone",
                "collection": COLLECTION,
                "convention": CONVENTION,
                "licence": "Copyrighted scholarly edition and photographs. Private research copy.",
                "licence_permits_images": False,
                "publish_image": False,
                "over_cap": False,
                "publication_city": "Ghazali",
                "publication_country": "SD",
                "item_url": f"https://www.dbmnt.uw.edu.pl/texts/{dbmnt}/" if dbmnt else EDITION,
                "work_url": EDITION,
                "reference_url": EDITION,
                "source_artifact_id": f"Ochała 2022, catalogue {number}",
                "contamination": (
                    "Non-scriptural local funerary monuments. Some catalogue entries also have DBMNT records. "
                    "See the companion overlap audit and slice record."
                ),
            })

    output.mkdir()
    (output / "pages").mkdir()
    for name, data in files.items():
        (output / name).write_bytes(data)
    with (output / "source-pairs.jsonl").open("w", encoding="utf-8") as manifest:
        for entry in entries:
            manifest.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition_pdf", type=Path)
    parser.add_argument("stage_dir", type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.edition_pdf, args.stage_dir, args.stratum)


if __name__ == "__main__":
    main()
