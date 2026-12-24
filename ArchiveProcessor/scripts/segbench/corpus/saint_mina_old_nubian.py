#!/usr/bin/env python3
"""Stage BL Or. 6805 fol. 1b-9b (Budge 1909 facsimiles) with the 2012 Old Nubian edition text."""
from __future__ import annotations

import argparse
import re
import subprocess
import tempfile
import unicodedata
from io import BytesIO
from pathlib import Path

from PIL import Image

import common
import extension_manifest as ext

FACSIMILE = "https://archive.org/details/textsrelatingtos00budg"
EDITION = "https://archive.org/details/oapen-20.500.12657-25413"
FACSIMILE_SHA256 = "2526e9603b08b6b1ea09cf38a1995ce44e5c07ff5270d2c0155bf8d5ebece674"
EDITION_SHA256 = "63f29e3ba1e671abb96a8810b7b5072bf5160f517e54a7f904052d31478beef8"
FOLIOS = [f"{leaf}{side}" for leaf in range(1, 10) for side in "ab"][1:]
# Removes the printed folio caption (top) and shelfmark (bottom) from each plate page.
CROP_TOP, CROP_BOTTOM = 0.09, 0.915
SUPRALINEAR = "ⲩ"
HALF_OVERLINES = str.maketrans({"︤": "̅", "︥": "̅", "︦": "̅"})


def _pdftotext(pdf: Path, page: int, *flags: str) -> str:
    command = ["pdftotext", "-f", str(page), "-l", str(page), *flags, str(pdf), "-"]
    return subprocess.run(command, check=True, capture_output=True, encoding="utf-8").stdout


def _edition_lines(layout: str) -> list[str]:
    """The Old Nubian block: everything above the apparatus and the English translation."""
    lines = []
    for raw in layout.splitlines():
        line = re.sub(r"\s{3,}\d+\s*$", "", raw).strip()
        if not line:
            continue
        if re.match(r"\d", line) or re.search("[A-Za-z]", line):
            break
        lines.append(line)
    return lines


def _words(bbox: str) -> list[tuple[float, float, float, str]]:
    pattern = r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="[\d.]+">([^<]*)<'
    return [(float(a), float(b), float(c), text) for a, b, c, text in re.findall(pattern, bbox)]


def _place_supralinear(word: str, left: float, right: float, centre: float) -> str:
    """Insert the raised upsilon after the omicron printed beneath it."""
    bases = [i for i, ch in enumerate(word) if not unicodedata.combining(ch)]
    omicrons = [(n, i) for n, i in enumerate(bases) if word[i] == "ⲟ"]
    if not omicrons:
        raise ValueError(f"No omicron under a raised upsilon: {word}")
    width = (right - left) / len(bases)
    _, index = min(omicrons, key=lambda o: abs(left + (o[0] + 0.5) * width - centre))
    return word[: index + 1] + SUPRALINEAR + word[index + 1 :]


def page_text(layout: str, bbox: str) -> str:
    words = _words(bbox)
    raised = sorted((w for w in words if w[3] == SUPRALINEAR), key=lambda w: w[1])
    lines, pending = [], []
    for line in _edition_lines(layout):
        if not any(ch.isalpha() for ch in line):
            continue
        if line == SUPRALINEAR or (len(line) == 1 and line.isupper()):
            pending.append(line)
            continue
        for mark in pending:
            if mark != SUPRALINEAR:
                line = mark + line
                continue
            left, top, right, _ = raised.pop(0)
            centre = (left + right) / 2
            below = [w for w in words if 3 < w[1] - top < 12 and w[0] <= centre <= w[2]]
            if len(below) != 1 or line.split().count(below[0][3]) != 1:
                raise ValueError(f"Ambiguous raised upsilon above: {line}")
            x0, _, x1, word = below[0]
            tokens = line.split()
            tokens[tokens.index(word)] = _place_supralinear(word, x0, x1, centre)
            line = " ".join(tokens)
        pending = []
        lines.append(line)
    if pending or raised:
        raise ValueError("Unplaced raised letter or initial")
    text = "\n".join(lines)
    text = re.sub(r"\[[^\]\n]*\]|⟦[^⟧\n]*⟧", "", text)
    text = text.replace("{", "").replace("}", "").replace("̣", "").translate(HALF_OVERLINES)
    if re.search(r"[\[\]⟦⟧]", text):
        raise ValueError("Editorial bracket crosses a line")
    return unicodedata.normalize("NFC", "\n".join(" ".join(l.split()) for l in text.splitlines()))


def stage(facsimile: Path, edition: Path, output: Path, stratum: str) -> list[dict]:
    for path, expected in ((facsimile, FACSIMILE_SHA256), (edition, EDITION_SHA256)):
        if common.sha256(path) != expected:
            raise ValueError(f"Unexpected bytes: {path.name}")
    pages = []
    with tempfile.TemporaryDirectory() as temporary:
        for number, folio in enumerate(FOLIOS, start=1):
            plate, printed = 91 + 2 * number, 20 + 2 * number
            stem = Path(temporary) / folio
            subprocess.run(["pdftoppm", "-f", str(plate), "-l", str(plate), "-r", "300",
                            "-singlefile", "-png", str(facsimile), str(stem)], check=True)
            buffer = BytesIO()
            with Image.open(stem.with_suffix(".png")) as image:
                width, height = image.size
                image.crop((0, round(height * CROP_TOP), width, round(height * CROP_BOTTOM))).save(
                    buffer, format="PNG")
            text = page_text(_pdftotext(edition, printed, "-layout"), _pdftotext(edition, printed, "-bbox"))
            pages.append(ext.StagedPage(f"f{folio}", buffer.getvalue(), text, {
                "source_page": plate,
                "item_url": FACSIMILE,
                "reference_url": EDITION,
                "reference_pdf_page": printed,
            }, suffix=".png"))

    return ext.stage_stratum(output, pages, fields={
        "stratum": stratum,
        "source": "bl-or-6805-miracle-of-saint-mina",
        "collection": "British Library Or. 6805, Miracle of Saint Mina",
        "track": "breadth",
        "language": "Old Nubian",
        "script": "Copt",
        "era": "c. 9th–10th century CE",
        "kind": "Manuscript codex (facsimile plates)",
        "edition_url": EDITION,
        "source_pdf_sha256": FACSIMILE_SHA256,
        "reference_pdf_sha256": EDITION_SHA256,
        "licence": (
            "Facsimile plates from E. A. W. Budge, Texts relating to Saint Mêna of Egypt (1909), "
            "public domain. Old Nubian text from El-Guzuuli and van Gerven Oei, The Miracle of "
            "Saint Mina (2012), CC BY-NC-ND 3.0. Private evaluation; publish_image=false."
        ),
        "convention": (
            "One manuscript page per plate page, rendered at 300 dpi with the modern folio caption "
            "and shelfmark cropped. The edition's line-for-line Old Nubian text, including page "
            "numbers and manuscript punctuation; raised upsilons placed after their omicron and "
            "enlarged initials joined to their line. Lacuna restorations, scribal deletions, "
            "underdots and letterless divider lines removed; braces dropped from editorially "
            "deleted letters that remain visible; half overlines mapped to U+0305; NFC. Word "
            "spacing is editorial."
        ),
        "contamination": (
            "Both books and several editions of this text are public online. Exposure in "
            "undisclosed model pretraining is unknown. Exclude any reader trained on these witnesses."
        ),
    }, image_checks={"fmt": "PNG", "min_side": 180})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("facsimile", type=Path)
    parser.add_argument("edition", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum", help="Extension stratum ID")
    args = parser.parse_args()
    stage(args.facsimile, args.edition, args.output, args.stratum)


if __name__ == "__main__":
    main()
