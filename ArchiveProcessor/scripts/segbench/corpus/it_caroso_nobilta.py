#!/usr/bin/env python3
"""Stage twenty pages of Caroso's 1600 Nobiltà di Dame from its published edition."""

import argparse
import html.entities
import re
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image

import extension_manifest as ext

EDITION = "https://www.pbm.com/~lindahl/caroso2/"
REFERENCE = EDITION + "transcription/all.in"
REFERENCE_SHA256 = "bfd9f7c75e10ae4ce2399dffecfcaefa169d3b87fb68d69333ec10101937c561"
FACSIMILE_SHA256 = "5c943395c4781f7a3358b1c6250e925446f10e61a4fe97db26fac63e6274a162"
SCANS = range(37, 57)


def decode_entity(match):
    name = match[1]
    codepoint = html.entities.name2codepoint.get(name)
    if codepoint is None and name.isupper():
        codepoint = html.entities.name2codepoint[name.capitalize()]
    if codepoint is None:
        raise ValueError(f"Unsupported edition entity: {name}")
    return chr(codepoint)


def page_references(source):
    lines = source.splitlines()
    first_anchor = lines.index(f"%PAGE {SCANS.start:04d}.gif")
    next_anchor = lines.index(f"%PAGE {SCANS.stop:04d}.gif")
    # The printed page heading can precede the section’s scan anchor.
    first = max(index for index in range(first_anchor) if lines[index] == "%PAGEBREAK") + 1
    end = max(index for index in range(next_anchor) if lines[index] == "%PAGEBREAK") + 1
    number = SCANS.start
    content = []
    for line in lines[first:end]:
        if line.startswith("%PAGE "):
            if line != f"%PAGE {number:04d}.gif":
                raise ValueError(f"Scan anchor disagrees with page breaks on scan {number}")
        elif line == "%PAGEBREAK":
            if len(content) < 20 or not content[0].startswith("%PAGENO "):
                raise ValueError(f"Missing printed page heading or prose on scan {number}")
            header = content[0].removeprefix("%PAGENO ")
            if re.findall(r"\b\d+\b", header) != [str(number - 22)]:
                raise ValueError(f"Unexpected printed page number on scan {number}")
            yield number, "\n".join(" ".join(text.split()) for text in [header, *content[1:]])
            number += 1
            content = []
        elif line.startswith("%PAGENO "):
            if content:
                raise ValueError(f"Unexpected position for printed page heading on scan {number}")
            content.append(line)
        elif (line.startswith("%SECTION ") or
              line in {"%CENTER", "%ENDCENTER", "%VERBATIM", "%ENDVERBATIM", "%PAGEGLUE"}):
            continue
        elif line.strip():
            printed = line
            if printed.endswith(r"#-#\#hyphen|"):
                printed = printed.removesuffix(r"#-#\#hyphen|") + "-"
            printed = printed.removesuffix(r"##\#missing hyphen?|")
            if re.search(r"[%#\\|\[\]<>]", printed):
                raise ValueError(f"Unsupported edition markup on scan {number}")
            content.append(re.sub(r"&([A-Za-z]+);", decode_entity, printed))
    if number != SCANS.stop or content:
        raise ValueError("Page breaks do not cover the requested scan range")


def stage(source_dir, stage_dir, stratum):
    source = (source_dir / "all.in").read_bytes()
    if sha256(source).hexdigest() != REFERENCE_SHA256:
        raise ValueError("Source does not match the pinned edition transcription")

    bundle = sha256()
    pages = []
    for number, reference in page_references(source.decode("ascii")):
        name = f"{number:04d}.gif"
        image_bytes = (source_dir / name).read_bytes()
        image_hash = sha256(image_bytes)
        bundle.update(name.encode("ascii") + b"\0" + image_hash.digest())
        output = BytesIO()
        with Image.open(BytesIO(image_bytes)) as image:
            if image.format != "GIF" or image.n_frames != 1:
                raise ValueError(f"Expected one GIF image in {name}")
            image.convert("RGB").save(output, "PNG")
        pages.append(ext.StagedPage(f"p{number - 22:03d}", output.getvalue(), reference, {
            "item_url": EDITION + f"facsimile/{number:04d}.html",
            "reference_page_id": name,
            "facsimile_id": name,
            "facsimile_sha256": image_hash.hexdigest(),
        }, suffix=".png"))

    if bundle.hexdigest() != FACSIMILE_SHA256:
        raise ValueError("Scans do not match the pinned edition facsimile bundle")

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "lindahl-caroso-nobilta",
        "collection": "Fabritio Caroso, Nobiltà di Dame, Venice, Presso il Muschio, 1600",
        "work_id": "caroso-nobilta-di-dame",
        "edition_id": "caroso-nobilta-venice-il-muschio-1600-loc",
        "edition_url": EDITION,
        "reference_url": REFERENCE,
        "reference_source_sha256": REFERENCE_SHA256,
        "language": "Italian",
        "script": "Latn",
        "era": "Early Modern",
        "acquisition_medium": "direct_scan",
        "modality": "print",
        "kind": "Venetian printed dance rules and etiquette",
        "licence": "Historical imprint in the public domain. Library of Congress scans via Lindahl. "
                   "No explicit licence located for the modern transcription. Inputs kept private.",
        "convention": "Publisher's raw diplomatic transcription with printed page headers, preserved "
                      "line breaks and printed line-end hyphens. Decodes entities and layout markup. "
                      "Catchwords and signature marks follow edition coverage.",
        "contamination": "Public specialist transcription. Unknown exposure in opaque pretraining. "
                         "Exclude any reader known to have trained on this work or edition.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "PNG", "min_side": 1000})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source_dir, args.stage, args.stratum)
