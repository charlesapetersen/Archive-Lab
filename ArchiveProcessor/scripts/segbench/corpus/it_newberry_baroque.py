#!/usr/bin/env python3
"""Stage Newberry Italian Paleography's published transcriptions and IIIF images."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from bs4 import BeautifulSoup

import extension_manifest as ext
from it_bellini_letters import read_input

PORTAL = "https://italian.newberry.t-pen.org"
BUNDLE_SHA256 = "64548dd6972e0c0354a09ee6f5616cab9baab7675b010cb313c8d503a96b7357"
# The IIIF service gives the canvases serial numbers. This crosswalk binds them
# to the master transcription headings and to the physical pages on the scans.
SOURCES = {
    "055": ("Case Wing MS Z 46735 .916", "1615–1616",
            (("001", "f. 23v:", "23v"), ("002", "f. 24r:", "24r"))),
    "057": ("VAULT folio Case MS 5226", "c. 1640",
            (("001", "f.327r:", "327r"), ("002", "f.327v:", "327v"))),
    "058": ("VAULT Case MS F 3923 .19", "1641",
            (("001", "f. 1r:", "1r"),)),
    "065": ("VAULT Case MS 3A 20 no. 1", "1665",
            (("001", "f. 1r:", "1r"),)),
    "072": ("VAULT Case MS 6A 34", "c. 1775",
            (("001", "Nota al lettore:", "reader-note"), ("002", "Title page:", "title-notice"),
             ("003", "p. 32:", "32"), ("004", "p. 33:", "33"))),
}


def transcription_sections(payload):
    """Read only the writing that the published edition places under each folio heading."""
    body, = BeautifulSoup(payload, "html.parser").select("div.markdown-body")
    sections = {}
    for heading in body.find_all("h5", recursive=False):
        label = heading.get_text(strip=True)
        if label in sections:
            raise ValueError(f"Duplicate master-transcription heading {label!r}")
        lines = []
        initial = ""
        for block in heading.next_siblings:
            if block.name in ("h5", "hr", "div"):
                break
            if block.name is None:
                if block.strip():
                    raise ValueError(f"Unwrapped transcription text under {label!r}")
                continue
            if block.name == "hi" and not initial:
                # The Venetian title puts two decorated initials before their paragraphs.
                initial = block.get_text(strip=True)
                if not initial.isalpha() or len(initial) != 1:
                    raise ValueError(f"Unexpected decorative initial under {label!r}")
                continue
            if block.name not in ("p", "ul"):
                raise ValueError(f"Unexpected <{block.name}> inside transcription for {label!r}")
            for line_break in block.find_all("br"):
                line_break.replace_with("\n")
            entries = block.find_all("li", recursive=False) if block.name == "ul" else [block]
            for entry in entries:
                for line in entry.get_text().splitlines():
                    line = " ".join(line.split())
                    if line:
                        lines.append(initial + line)
                        initial = ""
        if initial:
            raise ValueError(f"Detached initial under {label!r}")
        sections[label] = "\n".join(lines)
    return sections


def stage(source_dir, stage_dir, stratum):
    input_names = {"standards.html"}
    for record, (_, _, sides) in SOURCES.items():
        input_names.update(f"{record}-{suffix}" for suffix in ("essay.html", "transcription.html", "iiif.json"))
        input_names.update(f"IP_{record}_{serial}.jpg" for serial, _, _ in sides)
    bundle = sha256()
    inputs = {name: read_input(source_dir, Path(name), bundle) for name in sorted(input_names)}
    if bundle.hexdigest() != BUNDLE_SHA256:
        raise ValueError(f"Unexpected source bundle SHA-256 {bundle.hexdigest()}")

    pages = []
    for record, (shelfmark, date, sides) in SOURCES.items():
        ref = inputs[f"{record}-transcription.html"]
        texts = transcription_sections(ref)
        manifest = json.loads(inputs[f"{record}-iiif.json"])
        sequence, = manifest["sequences"]
        canvases = {canvas["label"]: canvas for canvas in sequence["canvases"]}
        for serial, heading, page_label in sides:
            scan_id = f"IP_{record}_{serial}"
            text = texts[heading]
            if len(text) < 200 or any(marker in text for marker in ("[", "]", "?", "\ufffd")):
                raise ValueError(f"Short or uncertain published reference for {scan_id}")
            resource = canvases[scan_id]["images"][0]["resource"]
            service = resource["service"]["@id"]
            if service.rsplit(":", 1)[-1] != scan_id:
                raise ValueError(f"Unexpected image service for {scan_id}")
            width = min(resource["width"], 1600)
            image_url = f"{service}/full/{width},/0/default.jpg"
            pages.append(ext.StagedPage(f"{record}-{page_label}", inputs[f"{scan_id}.jpg"], text, {
                "item_url": f"{PORTAL}/essay/{record}",
                "reference_url": f"{PORTAL}/transcription/{record}",
                "reference_source_sha256": sha256(ref).hexdigest(),
                "reference_page_id": page_label,
                "source_shelfmark": f"Newberry Library {shelfmark}",
                "source_scan_id": scan_id,
                "facsimile_id": canvases[scan_id]["@id"],
                "facsimile_url": image_url,
                "work_id": f"newberry-italian-paleography-{record}",
                "era": date,
            }))

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "newberry-italian-paleography-baroque",
        "collection": "Newberry Library Italian Paleography",
        "edition_id": "newberry-italian-paleography-master-transcriptions",
        "edition_url": f"{PORTAL}/transcriptions",
        "language": "Italian",
        "script": "Latn",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Seventeenth- and eighteenth-century Italian political, ecclesiastical and legal cursive",
        "licence": "Italian Paleography website CC BY-NC-ND 4.0. Newberry facsimiles delivered by "
                   "University of Toronto Libraries. Raw images and references retained privately.",
        "convention": "Published original-script text, retaining abbreviated expansions, "
                      "editorial spellings and line-end markers. HTML styling and navigation omitted. "
                      "Whitespace and Unicode composition normalized.",
        "contamination": "Public scholarly page transcriptions. Opaque pretraining exposure is unknown. "
                         "Exclude MEDUSA 0.2 (Medusa0.2Line-4B and Medusa0.2Line-9B) from independent "
                         "scoring because its training names Italian Paleography and does not specify "
                         "the included records. Exclude other readers trained on the selected works.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 1000})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source, args.stage, args.stratum)


if __name__ == "__main__":
    main()
