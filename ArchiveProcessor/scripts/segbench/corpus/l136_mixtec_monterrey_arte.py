#!/usr/bin/env python3
"""Stage L136: colonial Mixtec grammar, Monterrey manuscript (16th century).

Truth: Michael Dürr's 2025 edition (Biblioteca Antropológica Americana 2, ch. IV),
native PDF text via `pdftohtml -xml` (poppler). Scans: the Biblioteca Cervantina
facsimile's embedded JPEGs; folio f recto is PDF page 2f+1, verso 2f+2.
"""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

STRATUM = "L136"
SOURCE = "durr-2025-mixtec-monterrey"
EDITION_SHA = "7b9d8861eee30a67aeaebfffc54532454dae940803b458ee9a604926de0ae0d7"
SCAN_SHA = "0ee0f56c79b730b84f1c394e1ec02fbd97cd2a14845de25a10d3425d43e5629b"
EDITION_URL = "https://doi.org/10.57727/110"
SCAN_URL = "https://commons.wikimedia.org/wiki/File:Arte_leng_mixteca_y_confess.pdf"
PAGES = 40
CONVENTION = (
    "One manuscript side per facsimile JPEG, extracted losslessly. Reference: edition body text "
    "between consecutive folio-side markers; footnotes, footnote numbers and running heads dropped "
    "by font; manuscript line ends (|) become newlines and typeset wrapping is removed; square "
    "brackets are removed and the editor's expansions inside them kept; NFC. Spanish and Mixtec "
    "word division is the editor's modernized one. Sides with braces (restored, illegible or struck "
    "text), vacat, an ambiguous typeset-end hyphen, or under 300 characters are ineligible; 40 are "
    "taken evenly spaced through the eligible sides of ff. 1-132."
)
CONTAMINATION = (
    "Edition published open access in 2025; facsimile on Wikimedia Commons. No known OCR/HTR "
    "training release contains either; proprietary model exposure is unknown."
)
LICENCE = (
    "Edition © 2025 Ibero-Amerikanisches Institut (open-access digital version, print rights "
    "reserved); facsimile from Biblioteca Cervantina, Tecnológico de Monterrey. Private "
    "evaluation only (publish_image=false)."
)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def body_text(edition: Path, work: Path) -> str:
    xml = work / "ch4.xml"
    subprocess.run(["pdftohtml", "-xml", "-i", "-q", "-f", "221", "-l", "310",
                    str(edition), str(xml)], check=True)
    root = ET.parse(xml).getroot()
    fonts = {f.get("id"): (int(f.get("size")), f.get("family").split("+")[-1])
             for f in root.iter("fontspec")}
    out = []
    for page in root.iter("page"):
        spans = []
        for t in page.findall("text"):
            size, family = fonts[t.get("font")]
            if size >= 15 and not (family == "SegoeUI" and size == 14):
                spans.append((int(t.get("top")), int(t.get("left")), "".join(t.itertext())))
        lines = []
        for top, left, s in sorted(spans):
            if lines and top - lines[-1][0] <= 8:
                lines[-1][1].append((left, s))
            else:
                lines.append((top, [(left, s)]))
        out += ["".join(s for _, s in sorted(parts)) for _, parts in lines]
    return "\n".join(out)


def sides(text: str) -> dict[str, str]:
    marks = list(re.finditer(r"\[(\d{1,3}[rv])\]", text))
    expected = [f"{f}{s}" for f in range(1, 133) for s in "rv"]
    if [m[1] for m in marks] != expected:
        raise ValueError("folio markers are not exactly 1r..132v in order")
    ends = [m.start() for m in marks[1:]] + [len(text)]
    return {m[1]: text[m.end():end] for m, end in zip(marks, ends)}


def truth_of(raw: str) -> str | None:
    if re.search(r"[{}]|vacat|-[ \t]*\n(?![ \t]*\|)", raw):
        return None
    flat = " ".join(raw.split("\n")).replace("[", "").replace("]", "")
    lines = [" ".join(part.split()) for part in flat.split("|")]
    text = unicodedata.normalize("NFC", "\n".join(line for line in lines if line)) + "\n"
    return text if len(text) >= 300 else None


def stage(src: Path, out: Path) -> None:
    edition, scan = src / "BAA2_web.pdf", src / "Arte_leng_mixteca_y_confess.pdf"
    if digest(edition) != EDITION_SHA or digest(scan) != SCAN_SHA:
        raise ValueError("source PDF SHA-256 mismatch")
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(suffix="_NoBackup") as tmp:
        work = Path(tmp)
        eligible = [(s, t) for s, raw in sides(body_text(edition, work)).items()
                    if (t := truth_of(raw))]
        chosen = [eligible[(2 * i + 1) * len(eligible) // (2 * PAGES)] for i in range(PAGES)]
        for side, truth in chosen:
            pdf_page = 2 * int(side[:-1]) + (1 if side[-1] == "r" else 2)
            subprocess.run(["pdfimages", "-j", "-f", str(pdf_page), "-l", str(pdf_page),
                            str(scan), str(work / side)], check=True)
            found = list(work.glob(f"{side}-*"))
            if len(found) != 1 or found[0].suffix != ".jpg":
                raise ValueError(f"{side}: expected one JPEG, got {found}")
            page_id = f"mixmty_f{int(side[:-1]):03d}{side[-1]}"
            stem = f"{SOURCE}__{page_id}"
            image = pages_dir / f"{stem}.jpg"
            image.write_bytes(found[0].read_bytes())
            data = truth.encode()
            (pages_dir / f"{stem}.txt").write_bytes(data)
            with Image.open(image) as picture:
                width, height = picture.size
            row = {
                "archive": "Biblioteca Cervantina, Tecnológico de Monterrey",
                "collection": "Arte de la lengua misteca (anonymous manuscript), ed. Dürr 2025",
                "contamination": CONTAMINATION, "convention": CONVENTION,
                "date": "16th century", "doc_id": "monterrey-arte-misteca",
                "edition_url": EDITION_URL, "era": "1500-1600", "height": height,
                "image_sha256": digest(image), "item_url": SCAN_URL,
                "kind": "Handwritten grammar (manuscript)", "language": "Mixtec and Spanish",
                "licence": LICENCE, "page_id": page_id, "publication_city": "",
                "publication_country": "Mexico", "publish_image": False,
                "reference_url": EDITION_URL, "script": "Latn", "source": SOURCE,
                "source_page": pdf_page, "source_pdf_sha256": SCAN_SHA, "stratum": STRATUM,
                "track": "breadth", "truth_chars": len(truth.strip()),
                "truth_sha256": sha256(data).hexdigest(), "width": width,
            }
            rows.append(row)
    # freeze_stratum.py appends these rows to the manifest as they stand.
    (out / "source-pairs.jsonl").write_text("".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows))
    print(f"eligible {len(eligible)}/264; staged {len(rows)} sides, "
          f"{sum(r['truth_chars'] for r in rows):,} chars, "
          f"min {min(r['truth_chars'] for r in rows)}")


if __name__ == "__main__":
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("--source-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()
    stage(args.source_dir, args.out_dir)
