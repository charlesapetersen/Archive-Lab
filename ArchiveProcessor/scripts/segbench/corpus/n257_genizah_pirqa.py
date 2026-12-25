#!/usr/bin/env python3
"""Stage N257: Genizah leaves of Pirqa de-Rabbenu ha-Qadosh from Busa, The Art of Compilation (Brill, 2026).

Images are the embedded manuscript plates; truth is the born-digital "Manuscript
Transcriptions" appendix, cut by its per-side headings. Nothing is hand-edited.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image

LEAD = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/hebrew-genizah-pirqa-72531"
PDF = LEAD / "hebrew-genizah-pirqa-72531.pdf"
STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-genizah-pirqa_NoBackup/staged"
APPENDIX = (173, 241)
URL = "https://doi.org/10.1163/9789004734364"
SOURCE = "brill-busa-pirqa"

# (page_id, shelfmark, PDF page of the plate, transcription headings in reading order)
PAGES = [
    ("tsc1-46-f4v", "CUL T-S C 1.46 f.4v", 42,
     ["cul T-S C 1.46, f. 4v right side", "cul T-S C 1.46, f. 4v left side"]),
    ("bodl-d47-f33r", "Bodl. Heb. d.47/13 f.33r", 47, ["Bodl. Heb. d. 47/13, f. 33r"]),
    ("ena1795-1v", "JTS ENA 1795.1v", 51, ["jts ena 1795.1v"]),
    ("tsh7-21r", "CUL T-S H 7.21r", 54, ["cul T-S H 7.21r"]),
    ("or1080-4-57v", "CUL Or.1080.4.57v", 60, ["cul Or. 1080.4.57v"]),
    ("bodl-e77-f53r", "Bodl. Heb. e.77/24 f.53r", 63, ["Bodl. Heb. e. 77/24, f. 53r"]),
    ("tsk21-84r", "CUL T-S K 21.84r", 66,
     ["cul T-S K 21.84r right side", "cul T-S K 21.84r middle part", "cul T-S K 21.84r left side"]),
    ("bodl-c18-f28br", "Bodl. Heb. c.18/11 f.28bis r", 69, ["Bodl. Heb. c. 18/11, f. 28bisr"]),
    ("tsns162-12v", "CUL T-S NS 162.12v", 81,
     ["cul T-S ns 162.12v right side", "cul T-S ns 162.12v left side"]),
    ("mos6-197-1v", "CUL Mosseri VI 197.1v", 84, ["cul Mos. vi 197.1v"]),
    ("or1080-1-49-f1v", "CUL Or.1080.1.49 f.1v", 91, ["cul Or. 1080.1.49, f. 1v"]),
    ("tsc2-39v", "CUL T-S C 2.39v", 94, ["cul T-S C 2.39v"]),
    ("mos6-152-2r", "CUL Mosseri VI 152.2r", 97, ["cul Mos. vi 152.2r"]),
    ("ts8c1-f1r", "CUL T-S 8 C 1 f.1r", 100, ["cul T-S 8 C 1, f. 1r"]),
]

BIDI = re.compile(r"[‎‏‪-‮⁦-⁩]")
SECTION = re.compile(r"^\(([a-z])\)\s+(.*)$")
CHAPTER = re.compile(r"^\d{1,2}\s{3,}\S")
LATIN = re.compile(r"[A-Za-z]{2,}")
HEBREW = re.compile(r"[֐-׿]")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sections() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    current = None
    for page in range(APPENDIX[0], APPENDIX[1] + 1):
        text = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(PDF), "-"],
            check=True, capture_output=True, text=True,
        ).stdout
        for raw in text.splitlines():
            # pdftotext leaves " ." style LTR runs in visual order; restore logical order.
            line = re.sub("\u202a ([.:,])\u202c", r"\1 ", raw)
            line = BIDI.sub("", line).strip()
            head = SECTION.match(line)
            if head:
                current = " ".join(head.group(2).split())
                if current in out:
                    raise ValueError(f"duplicate heading: {current}")
                out[current] = []
            elif CHAPTER.match(line) and LATIN.search(line):
                current = None
            elif current and line and not LATIN.search(line):
                out[current].append(line)
    return out


def clean(line: str) -> str:
    line = unicodedata.normalize("NFC", line)
    line = re.sub(r"\d+|\?|<<|///", "", line)
    line = re.sub(r"…|(?:\.[ \t]*){2,}", " ", line)
    line = re.sub(r"[\[\]{}()<>⟨⟩/\\|]", "", line)
    tokens = [t for t in line.split() if HEBREW.search(t)]
    return " ".join(tokens)


def main() -> int:
    found = sections()
    pages = STAGE / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    rows = []
    for page_id, shelfmark, plate, headings in PAGES:
        lines = [c for h in headings for c in map(clean, found[h]) if c]
        truth = "\n".join(lines) + "\n"
        txt = pages / f"{SOURCE}__{page_id}.txt"
        txt.write_text(truth, encoding="utf-8")
        png = pages / f"{SOURCE}__{page_id}.png"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                ["pdfimages", "-png", "-f", str(plate), "-l", str(plate), str(PDF), f"{tmp}/p"], check=True
            )
            (only,) = sorted(Path(tmp).glob("p-*.png"))
            png.write_bytes(only.read_bytes())
        with Image.open(png) as im:
            width, height = im.size
        rows.append({
            "stratum": "N257",
            "source": SOURCE,
            "page_id": page_id,
            "collection": "Cairo Genizah leaves of Pirqa de-Rabbenu ha-Qadosh (Busa, The Art of Compilation, Brill 2026)",
            "contamination": "Not a CHURRO-DS source; see the N257 pre-freeze audit record.",
            "convention": (
                "One embedded manuscript plate per page, paired with the editor's diplomatic transcription of "
                "that folio side (two or three columns concatenated right to left). Hebrew Unicode, NFC; bidi "
                "controls, line numbers, lacuna dots, unread-trace question marks, line fillers and editorial "
                "brackets removed; letters the editor reconstructed or corrected inside brackets are kept."
            ),
            "era": "c. 10th–13th century CE",
            "era_bucket": "1000_1500",
            "findspot": "Cairo Genizah (Ben Ezra Synagogue, Fustat)",
            "gt_tier": "external-human-verified",
            "height": height,
            "width": width,
            "host": "brill",
            "image_sha256": sha256(png),
            "image_url": URL,
            "item_url": URL,
            "reference_url": URL,
            "kind": "Handwritten midrash leaf (Cairo Genizah)",
            "language": "Hebrew",
            "lat": 30.01,
            "lon": 31.23,
            "licence": (
                "Book open access CC BY-NC 4.0 (Anna Busa, 2026); the manuscript photographs belong to the holding "
                "libraries and may need their permission for reuse. Research evaluation only."
            ),
            "licence_permits_images": False,
            "material": "paper or parchment",
            "publication_city": "Leiden",
            "publication_country": "Egypt",
            "publish_image": False,
            "script": "Hebr",
            "shelfmark": shelfmark,
            "truth_chars": len(HEBREW.findall(truth)),
            "truth_lines": len(lines),
            "truth_sha256": sha256(txt),
        })
        odd = sorted({c for c in truth if not (HEBREW.match(c) or c in " \n.,:;'\"-")})
        print(f"{page_id:18s} {width}x{height} lines={len(lines):3d} chars={rows[-1]['truth_chars']:5d} other={odd}")
    (STAGE / "source-pairs.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
