#!/usr/bin/env python3
"""Stage Arabic documentary sides from Hathaway's Ottoman-era Genizah edition."""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess

from bs4 import BeautifulSoup
from PIL import Image
from pypdf import PdfReader

import common
import extension_manifest as ext

DOI = "https://doi.org/10.11647/OBP.0502"
FACSIMILE = "https://www.aqiri.org/assets/library/ottoman-cairo-documents.pdf"
PDF_SHA256 = "7345261fc6e20ee60c548061fa2b6b095399c773d6c4740450e08f79ebd9380d"
REVISION = "8b1dcededcd4e4ec1aea964187685b2d9d7e31c3"
RAW = f"https://raw.githubusercontent.com/princetongenizalab/pgp-text/{REVISION}"
CUDL = "http://cudl.lib.cam.ac.uk/iiif"
FIGGY = "https://figgy.princeton.edu/concern/scanned_resources"
NLI = "https://iiif.nli.org.il/IIIFv21"
ARABIC_LETTER = re.compile(r"[\u0620-\u064a]")
READING = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff0-9 .:\-]+")

# PGP identifier, PDF page (one-based), plate, caption shelfmark, side, pinned PGP canvas, HTML SHA-256.
DRAW = (
    (19642, 105, "I", "CAJS Halper 359", "recto",
     "https://geniza.princeton.edu/documents/19642/iiif/textblock/10494/canvas/1/",
     "ca0ec86c5b12f0a912da3996e42736acbe2a28162dc96cbd5c90eb6787e5a255"),
    (32488, 145, "VI", "CAJS Halper 222", "verso",
     "https://digitalrepository.library.upenn.edu/iiif/2/assets/c8736d61-41ca-45cf-8bf5-bb775a296dec/canvas",
     "206e94e79b4c87ad338489293345ce544b163b16ce67926bbd1e8303483d367a"),
    (11247, 195, "XIV", "ENA 3941.4", "recto",
     f"{FIGGY}/3a0ea5e2-569d-4d1a-aee6-6ee64ac0cb9e/manifest/canvas/fd6904bd-6e69-4c56-a884-2c6bc442dc0f",
     "644256d879413ca38607f08438d5b8da0ea03f087bd89c12953b5b57a1193ee2"),
    (20894, 206, "XV", "T-S Ar. 39.341", "recto",
     f"{CUDL}/MS-TS-AR-00039-00341/canvas/1",
     "f4405f70541c156f0810ebf211b09114907ebb485f0b2a259311b87ec39a4b95"),
    (20911, 221, "XVIII", "T-S Ar. 39.370", "recto",
     f"{CUDL}/MS-TS-AR-00039-00370/canvas/1",
     "da09ef26cecb34b3f2f5f48507f691c190c0ac5109b66d86c29cb75c3db8d23c"),
    (31084, 260, "XX", "AIU XII.173", "recto",
     f"{NLI}/FL162715175",
     "f08a5f27e69b6a2d07e90ee4b6d3b32deff4a300111c2f05adb30d0e4693fbc2"),
    (30997, 273, "XXII", "AIU XII.86", "recto",
     f"{NLI}/FL166105784",
     "b29462263ad8cdae6ee2ce66eb3442a64fd6fbf5e6a29feebf355d39779703ef"),
    (30998, 282, "XXIV", "AIU XII.87", "recto",
     f"{NLI}/FL166105774",
     "cbcf91df5f16aedce1e027ab1a0d68689722b6a35733c14480f31b2d0924dea3"),
    (34278, 348, "XXXI", "ENA 3958.10", "recto",
     f"{FIGGY}/cb359997-c55c-496e-99c8-674b2e77174e/manifest/canvas/cb923fb6-958b-4f77-bfa2-7d9279605807",
     "75d142dc2adfce85d1984287fa6322b9abef830f14dc5cbf796907e3222149d1"),
    (40136, 362, "XXXII", "Manchester G 63", "recto",
     "https://luna.manchester.ac.uk/luna/servlet/iiif/m/ManchesterDev~95~2~136794~119644/canvas/c1",
     "866cee5ff679a8f5f2e32fe4d924698548c7d345d455754d9d0331d126d692b9"),
)


def edition_filename(pgpid: int) -> str:
    return f"PGPID{pgpid}_s1230_hathaway_transcription.html"


def source_line(text: str, pgpid: int) -> str:
    # Hathaway §5.2 defines square brackets as supplied or missing text and ellipses as illegible text.
    while re.search(r"\[[^\[\]]*\]", text):
        text = re.sub(r"\[[^\[\]]*\]", "", text)
    text = re.sub(r"\.{2,}|…", " ", text).replace("//", "")
    line = " ".join(text.split())
    if line and not READING.fullmatch(line):
        raise ValueError(f"PGPID {pgpid}: unrecognized character or editorial markup in the selected side")
    return line if any(char.isalnum() for char in line) else ""


def edition_text(raw: bytes, pgpid: int, side: str, canvas: str, expected: str) -> str:
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"PGPID {pgpid}: changed edition snapshot")
    soup = BeautifulSoup(raw, "html.parser", from_encoding="utf-8")
    blocks = soup.find_all("div", attrs={"data-canvas": canvas})
    if len(blocks) != 1:
        raise ValueError(f"PGPID {pgpid}: expected one exact canvas")
    lines = []
    label = ""
    for section in blocks[0].find_all(["h3", "ol", "p"], recursive=False):
        if section.name == "h3":
            heading = re.match(r"^(recto|verso)\b", section.get_text(strip=True), re.IGNORECASE)
            if heading:
                label = heading[1].lower()
            continue
        if label != side:
            continue
        elements = section.find_all("li", recursive=False) if section.name == "ol" else [section]
        for element in elements:
            line = source_line(element.get_text(), pgpid)
            if line:
                lines.append(line)
    if len(lines) < 4 or sum(len(ARABIC_LETTER.findall(line)) for line in lines) < 100:
        raise ValueError(f"PGPID {pgpid}: insufficient text on the named side")
    return "\n".join(lines)


def plate_image(pdf: Path, edition: PdfReader, page_number: int, label: str) -> bytes:
    captions = subprocess.run(
        ["pdftotext", "-f", str(page_number), "-l", str(page_number), "-layout", str(pdf), "-"],
        check=True, capture_output=True, text=True,
    ).stdout
    if not any(line.strip().startswith(label) for line in captions.splitlines()):
        raise ValueError(f"PDF page {page_number}: missing plate caption {label}")
    page = edition.pages[page_number - 1]
    ops = page.get_contents().operations
    transforms = [
        ops[i - 1][0]
        for i, (args, op) in enumerate(ops)
        if i and op == b"Do" and args == ["/Im0"] and ops[i - 1][1] == b"cm"
    ]
    if page.rotation or len(transforms) != 1:
        raise ValueError(f"PDF page {page_number}: ambiguous plate transform")
    a, b, c, d, _, _ = transforms[0]
    resource = page["/Resources"]["/XObject"]["/Im0"]
    if resource["/Subtype"] != "/Image" or resource["/Filter"] != "/DCTDecode":
        raise ValueError(f"PDF page {page_number}: expected a single embedded JPEG photograph")
    with Image.open(BytesIO(resource.get_data())) as photo:
        if a == 0 and d == 0 and b < 0 and c > 0:
            photo = photo.transpose(Image.Transpose.ROTATE_270)
        elif not (a > 0 and d > 0 and b == 0 and c == 0):
            raise ValueError(f"PDF page {page_number}: unsupported plate transform")
        output = BytesIO()
        photo.convert("RGB").save(output, format="PNG")
        return output.getvalue()


def stage(pdf: Path, editions: Path, output: Path, stratum: str) -> list[dict]:
    if common.sha256(pdf) != PDF_SHA256:
        raise ValueError("Unexpected Hathaway facsimile bytes")
    volume = PdfReader(pdf)
    pages = []
    for pgpid, number, plate, shelfmark, side, canvas, expected in DRAW:
        filename = edition_filename(pgpid)
        body = edition_text((editions / filename).read_bytes(), pgpid, side, canvas, expected)
        caption = f"Plate {plate}: {shelfmark}, {side}"
        image = plate_image(pdf, volume, number, caption)
        pages.append(ext.StagedPage(f"pgpid{pgpid}-{side}", image, body, {
            "source_page": number,
            "item_url": f"{FACSIMILE}#page={number}",
            "reference_url": f"{RAW}/{pgpid // 1000 * 1000:05d}/{pgpid}/{filename}",
            "edition_sha256": expected,
            "pgpid": pgpid,
            "shelfmark": shelfmark,
            "canvas": canvas,
            "truth_lines": len(body.splitlines()),
        }, suffix=".png"))
    return ext.stage_stratum(output, pages, fields={
        "stratum": stratum,
        "source": "hathaway-ottoman-genizah",
        "collection": "Ottoman-Era Documents from the Cairo Genizah, Jane Hathaway (2026)",
        "track": "breadth",
        "language": "Arabic",
        "script": "Arab",
        "era": "16th–early 19th century CE",
        "era_bucket": "1500_1750",
        "kind": "Ottoman Egyptian court records and correspondence on paper",
        "edition_url": DOI,
        "source_pdf_sha256": PDF_SHA256,
        "licence": "Volume and Princeton Geniza Project text CC BY-NC 4.0. "
                   "Photographs retain the rights credited in the edition. Sealed evaluation.",
        "convention": "One photographed side per document, oriented as in the published plate. "
                      "Preserve the edition's original-script readings and manuscript line order. "
                      "Omit editorial headings, bracketed material and illegibility marks.",
        "contamination": "The scholarly edition and Princeton Geniza Project mirrors are public. "
                         "Exposure in undisclosed pretraining is unknown. Exclude readers trained on "
                         "these witnesses and withhold Genizah specialists without a source-disjoint inventory.",
    }, image_checks={"fmt": "PNG", "min_side": 300})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("editions", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum")
    args = parser.parse_args()
    stage(args.pdf, args.editions, args.output, args.stratum)


if __name__ == "__main__":
    main()
