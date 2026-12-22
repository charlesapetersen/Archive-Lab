#!/usr/bin/env python3
"""Stage a private candidate draw from Boud'hors's 2017 edition of Gurna letters."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET

import common as corpus
import extension_manifest as ext

URL = (
    "https://cejsh.icm.edu.pl/cejsh/element/bwmeta1.element.desklight-"
    "f58bdf5d-1944-4ace-83ac-a6ae799a2f86/c/Boud_hors_JJP_47.pdf"
)
PDF_SHA256 = "aa01c44baa2733781031d68100311db4075bad3cdae30acf5f274f28e663a1bf"
SOURCE = "boudhors-gurna-gorecki-letters-2017"
INVENTORY = re.compile(r"Inv\. no\.\s*C\.[oO]\.\s*(\d+[a-z]?(?:\s*[+/–-]\s*\d+[a-z]?)*)")
HEADING = re.compile(r"^\s*(\d+)\.")
COPTIC = re.compile(r"[\u2c80-\u2ce4\u2ce8\u2ce9\u03e2-\u03ef]")
DELIMITERS = dict(zip("[({<⟨〈⟦⸌", "])}>⟩〉⟧⸍"))
EDITORIAL = str.maketrans("", "", "\u0323?†-–—")
TEXT_SIGNS = frozenset(" \n.:·•\u0304\u0308\ufe24\ufe25\ufe26")
EDITOR_NOTES = frozenset({"traces", "traces?", "vac."})
FONTS = {
    "0": ("HCYGUC+HoeflerText", "17"),
    "17": ("HUGMRM+HoeflerText", "17"),
    "18": ("ADDZSF+Antinoou", "17"),
    "20": ("TTLNEJ+HoeflerText", "15"),
}
CONVENTION = (
    "Extract the pinned PDF's large Antinoou edition runs using Poppler XML coordinates. "
    "Join one pottery inventory, one embedded photograph and one numbered run on the same PDF page as the photograph. "
    "Omit the separate printed line numbers and explicitly named editorial trace/blank notes; "
    "remove balanced Leiden spans, lacuna dashes and editorial doubt marks. "
    "Keep remaining Coptic characters and combining marks, normalize NFC, collapse horizontal whitespace, "
    "and omit lines without surviving Coptic. Skip ambiguous blocks, alternate glyph fonts and unbalanced spans."
)


@dataclass
class Letter:
    number: int
    inventory: str
    pottery: bool
    photos: list[tuple[int, Path]] = field(default_factory=list)
    rows: dict[tuple[int, int], list[tuple[int, int, str]]] = field(default_factory=lambda: defaultdict(list))
    line_numbers: dict[tuple[int, int], int] = field(default_factory=dict)
    other_rows: set[tuple[int, int]] = field(default_factory=set)
    ambiguous_photo: bool = False


def letters_from_layout(xml_path: Path) -> list[Letter]:
    doc = ET.parse(xml_path).getroot()
    fonts = {node.get("id"): (node.get("family"), node.get("size")) for node in doc.iter("fontspec")}
    if any(fonts.get(key) != spec for key, spec in FONTS.items()):
        raise ValueError("unexpected Poppler font definitions in the pinned Gurna edition")
    headings = []
    photos = []
    letters = {}
    current = None
    number = None
    for page in doc.findall("page"):
        page_no = int(page.get("number"))
        if page_no < 12:
            continue
        rows = sorted(
            (int(node.get("top")), int(node.get("left")), int(node.get("width")),
             node.get("font"), "".join(node.itertext()))
            for node in page.findall("text")
        )
        for top, left, width, font, value in rows:
            if font == "17" and (heading := HEADING.match(value)):
                number = int(heading[1])
                headings.append(((page_no, top), number))
                current = None
            if number is not None and (match := INVENTORY.search(value)):
                if not 12 <= number <= 68:
                    continue
                if number in letters:
                    raise ValueError(f"duplicate Gurna heading {number}")
                pottery = any(abs(y - top) <= 2 and "Pottery" in text for y, _, _, _, text in rows)
                current = Letter(number, match[1], pottery)
                letters[number] = current
                number = None
            elif current is not None and value.strip():
                if font == "18":
                    current.rows[(page_no, top)].append((left, width, value))
                elif font == "20" and value.strip().isascii() and value.strip().isdigit():
                    current.line_numbers[(page_no, top - 3)] = int(value)
                elif font != "0" or value.strip() not in EDITOR_NOTES:
                    current.other_rows.add((page_no, top))
        for node in page.findall("image"):
            top = int(node.get("top"))
            photos.append((page_no, top, top + int(node.get("height")), Path(node.get("src")).name))

    boundaries = [key for key, _ in headings]
    for page_no, top, bottom, filename in photos:
        begin = bisect_right(boundaries, (page_no, top)) - 1
        end = bisect_right(boundaries, (page_no, bottom)) - 1
        if begin != end:
            for _, number in headings[max(0, begin):end + 1]:
                if number in letters:
                    letters[number].ambiguous_photo = True
        elif begin >= 0 and (letter := letters.get(headings[begin][1])) is not None:
            letter.photos.append((page_no, xml_path.parent / filename))
    return list(letters.values())


def diplomatic_text(text: str) -> str | None:
    expected = []
    retained = []
    for char in text:
        if char in DELIMITERS:
            expected.append(DELIMITERS[char])
        elif char in DELIMITERS.values():
            if not expected or expected.pop() != char:
                return None
        elif not expected or char == "\n":
            retained.append(char)
    if expected:
        return None
    normalized = unicodedata.normalize("NFC", "".join(retained).translate(EDITORIAL))
    lines = [" ".join(raw.split()) for raw in normalized.splitlines()]
    if any(not (COPTIC.fullmatch(ch) or ch in TEXT_SIGNS) for line in lines for ch in line):
        return None
    return "\n".join(line for line in lines if COPTIC.search(line))


def extract(letter: Letter) -> str | None:
    runs = []
    for page_no, top in sorted(letter.rows):
        if not runs or runs[-1][-1][0] != page_no or not 20 <= top - runs[-1][-1][1] <= 22:
            runs.append([])
        runs[-1].append((page_no, top))
    blocks = [run for run in runs if len(run) >= 4]
    if len(blocks) != 1:
        return None
    block = blocks[0]
    photo_page, _ = letter.photos[0]
    first_page, start = block[0]
    _, end = block[-1]
    if first_page != photo_page or any(
        page == photo_page and start - 4 <= top <= end + 4 for page, top in letter.other_rows
    ):
        return None
    if any(
        run is not block and (len(run) >= 2 or (
            any(not any(page == other_page and abs(top - other_top) <= 4
                        for other_page, other_top in letter.other_rows)
                for page, top in run)
        )) for run in runs
    ):
        return None
    # A one-row offset is the printed lacuna above line one. Requiring
    # line numbers to agree rejects footnotes and some split blocks.
    offsets = {
        index - number
        for index, row in enumerate(block, 1)
        for (page, top), number in letter.line_numbers.items()
        if page == row[0] and abs(top - row[1]) <= 1
    }
    if offsets not in ({0}, {1}):
        return None
    lines = []
    for row in block:
        last_right = None
        parts = []
        for left, width, value in sorted(letter.rows[row]):
            if last_right is not None and left < last_right - 2:
                return None
            if last_right is not None and left > last_right + 3:
                parts.append(" ")
            parts.append(value)
            last_right = left + width
        lines.append("".join(parts))
    raw = "\n".join(lines)
    if any(unicodedata.category(ch) in {"Co", "Cn"} or ch == "\ufffd" for ch in raw):
        return None
    text = diplomatic_text(raw)
    if text is None:
        return None
    if len(COPTIC.findall(text)) < 20 or len(text.splitlines()) < 3:
        return None
    return text


def stage(pdf: Path, out: Path, stratum: str) -> list[dict]:
    if corpus.sha256(pdf) != PDF_SHA256:
        raise ValueError(f"unexpected Gurna edition SHA-256: {pdf}")
    if out.exists():
        raise FileExistsError(f"candidate output already exists: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".gurna-", dir=out.parent) as temporary:
        xml = Path(temporary) / "layout.xml"
        subprocess.run(["pdftohtml", "-xml", "-q", "-f", "8", "-l", "63", str(pdf), str(xml)], check=True)
        pages = []
        for letter in letters_from_layout(xml):
            if (not letter.pottery or not re.fullmatch(r"\d{3}", letter.inventory)
                    or len(letter.photos) != 1 or letter.ambiguous_photo):
                continue
            text = extract(letter)
            if text is None:
                continue
            photo_page, photo = letter.photos[0]
            pages.append(ext.StagedPage(
                f"co-{letter.inventory}", photo.read_bytes(), text,
                {"artifact_number": letter.number, "source_page": photo_page, "truth_lines": len(text.splitlines())},
                suffix=photo.suffix,
            ))
        staged = Path(temporary) / "stage"
        staged.mkdir(mode=0o700)
        rows = ext.stage_stratum(
            staged, pages,
            fields={
                "stratum": stratum, "source": SOURCE, "track": "breadth",
                "collection": "O. Gurna Górecki 12–68 (MMA 1152)",
                "language": "Coptic", "script": "Copt", "era": "7th–8th centuries CE",
                "era_bucket": "0_1000", "kind": "Handwritten documentary letters on pottery",
                "item_url": URL, "reference_url": URL, "source_pdf_sha256": PDF_SHA256,
                "publication_city": "Sheikh Abd el-Gurna, Western Thebes", "publication_country": "Egypt",
                "licence": "Journal edition; Dariusz Dąbkowski photographs published courtesy of the PCMA Archive. Private research use; no redistribution.",
                "convention": CONVENTION,
                "contamination": "Candidate stage pending passage, image and training-source audits.",
            },
            image_checks={"fmt": "PNG", "min_side": 150},
        )
        staged.rename(out)
        return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", default="N109")
    args = parser.parse_args()
    stage(args.pdf.resolve(), args.out, args.stratum)
