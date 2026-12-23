#!/usr/bin/env python3
"""Stage complete folio sides from the pinned 2023 edition of Statuti 19."""

import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
from html import unescape
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import extension_manifest as ext
from it_bellini_letters import read_input

EDITION = "https://flore.unifi.it/handle/2158/1299505"
PDF = "Statuti_1355_stampato_compressed.pdf"
PDF_SHA256 = "dc912d628a66ba1350171f9d5459d6fa4a0c40ded84c116d003e424983d5a200"
INVENTORY_SHA256 = "3be395f9f42a471cc8a5506c360f821f7b7724be514befbef3698e0603fccf23"
BUNDLE_SHA256 = "0bfa784ec3b12ba5e7cc0db96863447fc61f8ac1fb0bd796f4e083a063249e73"
SIDES = (
    "27r", "34r", "34v", "35v", "36v", "73r", "77r", "77v",
    "81v", "112r", "128v", "152r", "265v",
)
FOLIO = re.compile(r"\|\s*(\d+[rv])\s*\|")
SOURCE_CITATION = re.compile(
    r"\[\s*(?:Pod\. 1325|Cap\. 1322-1325|Capitano|Biado|Podestà|Capitoli 11|"
    r"Capitoli 14|Cancelleria 544|Ufficio del Fuoco)[^\[\]\n]*\]"
)
DZI = "{http://schemas.microsoft.com/deepzoom/2008}"
NOTE_MARKER = "\ue000"


def extract_volume(pdf_path):
    """Select the publisher's letterpress body using fonts and page coordinates."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "volume.xml"
        subprocess.run([
            "pdftohtml", "-q", "-xml", "-fontfullname", "-i", "-f", "674", "-l", "1324",
            str(pdf_path), str(path),
        ], check=True)
        volume = ET.parse(path).getroot()

    fonts = {font.get("id"): (int(font.get("size")), font.get("family").split("+")[-1])
             for font in volume.iter("fontspec")}
    body = []
    for page in volume.findall("page"):
        if not 677 <= int(page.get("number")) <= 1313:
            continue
        if (page.get("width"), page.get("height")) != ("722", "1020"):
            raise ValueError("Unexpected critical-edition layout")
        lines = []
        last_top = -100
        for fragment in page.findall("text"):
            top, left = (int(fragment.get(key)) for key in ("top", "left"))
            if not 72 <= top <= 895 or left > 648:
                continue
            value = "".join(fragment.itertext())
            size, family = fonts[fragment.get("font")]
            # Roman numerals use a small-cap font, including their raised ordinals.
            if size >= 17 or family == "DanteMTPro-Medium-SC700":
                if abs(top - last_top) <= 9:
                    lines[-1] += value
                else:
                    lines.append(value)
                    last_top = top
            elif abs(top - last_top) <= 9 and value.strip():
                # Smaller inline glyphs include editorial signs and reference markers.
                lines[-1] += NOTE_MARKER
        body.extend(lines)
    return "\n".join(body)


def extract_folios(body, sides):
    boundaries = list(FOLIO.finditer(body))
    counts = Counter(boundary[1] for boundary in boundaries)
    texts = {}
    for start, end in zip(boundaries, boundaries[1:]):
        side = start[1]
        if side not in sides:
            continue
        number = int(side[:-1])
        next_side = f"{number}v" if side.endswith("r") else f"{number + 1}r"
        if counts[side] != 1 or counts[next_side] != 1 or end[1] != next_side:
            raise ValueError(f"Missing or ambiguous folio boundary for {side}")
        text = SOURCE_CITATION.sub("", body[start.end():end.start()])
        if re.search(r"[\[\]⟨⟩()\ufffd\ue000-\uf8ff\x00-\x08]", text):
            raise ValueError(f"Unresolved editorial markup on {side}")
        text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text)
        text = unicodedata.normalize("NFC", " ".join(text.split()))
        if len(text) < 850:
            raise ValueError(f"Truncated critical-edition body for {side}")
        texts[side] = text
    if set(texts) != set(sides):
        raise ValueError("Missing selected folio")
    return texts


def archive_records(inventory):
    records = {}
    for url, number, face in re.findall(
        r'href="(https://[^"]+/riproduzione/\?id=\d+&(?:amp;)?ua=283)">c\. (\d+) ([RV])',
        inventory,
    ):
        label = (int(number), face.lower())
        if label in records:
            raise ValueError(f"Duplicate archive label {label}")
        records[label] = unescape(url)
    return records


def assemble(root, side, bundle):
    descriptor = read_input(root, Path(f"{side}.dzi"), bundle)
    definition = ET.fromstring(descriptor)
    if definition.tag != DZI + "Image" or definition.get("Overlap") != "0" or definition.get("Format") != "jpg":
        raise ValueError(f"Unexpected Florence tile format for {side}")
    size = definition.find(DZI + "Size")
    width, height = (int(size.get(key)) for key in ("Width", "Height"))
    tile_size = int(definition.get("TileSize"))
    level = (max(width, height) - 1).bit_length()
    while max(width, height) > 1800:
        # IIPImage floors odd dimensions at the lower pyramid level.
        width, height = width // 2, height // 2
        level -= 1

    folio = Image.new("RGB", (width, height))
    for row, top in enumerate(range(0, height, tile_size)):
        for col, left in enumerate(range(0, width, tile_size)):
            tile_path = Path(side) / str(level) / f"{col}_{row}.jpg"
            tile_data = read_input(root, tile_path, bundle)
            with Image.open(BytesIO(tile_data)) as tile:
                expected = (min(tile_size, width - left), min(tile_size, height - top))
                if tile.format != "JPEG" or tile.size != expected:
                    raise ValueError(f"Unexpected tile geometry or format for {tile_path}")
                folio.paste(tile, (left, top))
    # Remove the color bars and the neighboring leaf visible past the gutter.
    x0, x1 = (round(width * 0.13), width) if side.endswith("r") else (0, round(width * 0.88))
    crop = (x0, round(height * 0.12), x1, round(height * 0.90))
    output = BytesIO()
    folio.crop(crop).save(output, "PNG")
    return output.getvalue(), sha256(descriptor).hexdigest(), level, crop


def stage(source_dir, stage_dir, stratum):
    bundle = sha256()
    pdf = read_input(source_dir, Path(PDF), bundle)
    inventory = read_input(source_dir, Path("unita-archivistica"), bundle)
    if sha256(pdf).hexdigest() != PDF_SHA256 or sha256(inventory).hexdigest() != INVENTORY_SHA256:
        raise ValueError("PDF or archive inventory changed")
    records = archive_records(inventory.decode("utf-8"))
    texts = extract_folios(extract_volume(source_dir / PDF), SIDES)
    pages = []
    for side in SIDES:
        n, face = int(side[:-1]), side[-1]
        # The edition inserts 42 and omits the old gap at 257.
        old_number = n - 1 if 43 <= n <= 257 else n
        viewer = read_input(source_dir, Path("viewers") / f"{side}.html", bundle).decode("utf-8")
        settings = json.loads(re.search(r"var bj_viewer_settings = (\{[^\n]+\});", viewer)[1])
        descriptor, = settings["tileSources"]
        if not descriptor.endswith(f" C {old_number:03} {face.upper()}.ptif.dzi"):
            raise ValueError(f"Archive viewer does not identify the expected side for {side}")
        image, descriptor_sha, level, crop = assemble(source_dir, side, bundle)
        pages.append(ext.StagedPage(f"statuti-19-{side}", image, texts[side], {
            "item_url": records[old_number, face],
            "reference_url": EDITION,
            "reference_source_sha256": PDF_SHA256,
            "reference_page_id": side,
            "source_scan_id": f"{old_number}{face}",
            "source_shelfmark": "ASFi, Statuti del Comune di Firenze, 19",
            "facsimile_id": f"{descriptor} level {level}",
            "facsimile_descriptor_sha256": descriptor_sha,
            "scan_crop_xyxy": list(crop),
        }, suffix=".png"))
    if bundle.hexdigest() != BUNDLE_SHA256:
        raise ValueError(f"Original source bundle SHA-256: {bundle.hexdigest()}")

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "asfi-statuti-del-podesta",
        "collection": "ASFi, Statuti del Comune di Firenze, 19",
        "work_id": "firenze-statuti-del-podesta-1355-volgare",
        "edition_id": "bambi-salvestrini-tanzini-2023-statuti-vol-ii",
        "edition_url": EDITION,
        "language": "Italian",
        "script": "Latn",
        "era": "1355–1356",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Vernacular municipal statutes in fourteenth-century Florentine documentary cursive",
        "licence": "Open-access scholarly edition with publisher copyright. ASFi facsimiles publicly "
                   "viewable. Keep the edition, scans and references in private research storage.",
        "convention": "The edition's diplomatic-interpretative original-script body, preserving its "
                      "spellings, expanded abbreviations and documented typographic conventions. "
                      "Whitespace normalized and printed line-wrap hyphens joined. Editorial "
                      "apparatus, source cross-references and foliation markers excluded.",
        "contamination": "Open edition and independently searchable excerpts. Opaque model "
                         "training is unknown. Exclude readers trained on Statuti 19.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "PNG", "min_side": 850})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    rows = stage(args.source, args.stage, args.stratum)
    print(json.dumps({"stratum": args.stratum, "pages": len(rows)}))


if __name__ == "__main__":
    main()
