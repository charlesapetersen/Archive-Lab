#!/usr/bin/env python3
"""Stage N418: 15c–16c Italian diplomatic, chancery & state MSS (Newberry Italian Paleography)."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from bs4 import BeautifulSoup

import extension_manifest as ext
from it_bellini_letters import read_input

PORTAL = "https://italian.newberry.t-pen.org"
BUNDLE_SHA256 = "d4c2846e97259d574efa95b71d2325910ebf18ea1182b0541b20f26207f78646"

# Crosswalk verified directly against the downloaded IIIF JPEG pixels and the
# published master transcription headings on italian.newberry.t-pen.org.
# Distinct from L120 (055, 057, 058, 065, 072).
SOURCES = {
    "011": (
        "Wing MS folio ZW 1.469",
        "1469",
        (("001", "Front:", "front"),),
    ),
    "016": (
        "VAULT Case MS 101.1",
        "1485",
        (("001", "Recto:", "recto"),),
    ),
    "032": (
        "VAULT Case Wing MS folio ZW 1 .47",
        "1450–1570",
        (("002", "f. 149v:", "149v"),),
    ),
    "033": (
        "VAULT Case MS 5170",
        "1559",
        (("001", "Front:", "front"),),
    ),
    "034": (
        "VAULT Case MS folio E 5 .P7536",
        "c. 1560",
        (("001", "f. 13r:", "13r"),),
    ),
    "037": (
        "Wing MS ZW 1 .575",
        "c. 1570",
        (("001", "f. 65v:", "65v"), ("002", "f. 66r:", "66r")),
    ),
    "042": (
        "VAULT Case MS 5086",
        "1570 (copy 1595)",
        (("001", "Vol. 5, f. 123v:", "123v"),),
    ),
    "047": (
        "Wing MS folio ZW 5351 .71",
        "1568–1571",
        (
            ("001", "Recto, no. 5:", "no5-recto"),
            ("005", "Recto, no. 8:", "no8-recto"),
        ),
    ),
    "049": (
        "VAULT Case MS folio F 35993 .148",
        "1500–1599",
        (("001", "f.1r:", "1r"),),
    ),
}

# Markdown on the published 037 page turned the leading four-digit decree years
# ("1522." / "1523.") into bare <ol><li>...</li></ol> without start=. Restore
# those two MS-visible year prefixes verified directly on IP_037_001/002.jpg.
OL_YEAR_PREFIX = {
    ("037", "f. 65v:", "a di.24. Zener in Rogatis."): "1522. ",
    ("037", "f. 66r:", "Die.13. Mai in maiori Consilio."): "1523. ",
}


def transcription_sections(payload, record):
    """Extract published transcription text under each folio heading."""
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
            if block.name == "s":
                # Scribal strikethrough outside <p> (e.g. 032 f. 149v)
                continue
            if block.name == "hi" and not initial:
                token = block.get_text(strip=True)
                if len(token) == 1 and (token.isalpha() or token == "¶"):
                    initial = token + (" " if token == "¶" else "")
                    continue
                raise ValueError(f"Unexpected <hi> token {token!r} under {label!r}")
            if block.name not in ("p", "ul", "ol"):
                raise ValueError(f"Unexpected <{block.name}> inside transcription for {label!r}")
            for struck in block.find_all("s"):
                struck.decompose()
            for line_break in block.find_all("br"):
                line_break.replace_with("\n")
            if block.name in ("ul", "ol"):
                entries = block.find_all("li", recursive=False)
            else:
                entries = [block]
            for entry in entries:
                for line in entry.get_text().splitlines():
                    line = " ".join(line.split())
                    if line:
                        prefix = ""
                        if block.name == "ol":
                            prefix = OL_YEAR_PREFIX.get((record, label, line), "")
                            if not prefix:
                                raise ValueError(
                                    f"Unmapped <ol> line {line!r} in {record} {label!r}"
                                )
                        lines.append(initial + prefix + line)
                        initial = ""
        if initial:
            raise ValueError(f"Detached initial {initial!r} under {label!r}")
        sections[label] = "\n".join(lines)
    return sections


def stage(source_dir, stage_dir, stratum):
    input_names = {"standards.html"}
    for record, (_, _, sides) in SOURCES.items():
        input_names.update(
            f"{record}-{suffix}" for suffix in ("essay.html", "transcription.html", "iiif.json")
        )
        input_names.update(f"IP_{record}_{serial}.jpg" for serial, _, _ in sides)
    bundle = sha256()
    inputs = {name: read_input(source_dir, Path(name), bundle) for name in sorted(input_names)}
    if bundle.hexdigest() != BUNDLE_SHA256:
        raise ValueError(f"Unexpected source bundle SHA-256 {bundle.hexdigest()}")

    pages = []
    for record, (shelfmark, date, sides) in SOURCES.items():
        ref = inputs[f"{record}-transcription.html"]
        texts = transcription_sections(ref, record)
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
            pages.append(
                ext.StagedPage(
                    f"{record}-{page_label}",
                    inputs[f"{scan_id}.jpg"],
                    text,
                    {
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
                    },
                )
            )

    return ext.stage_stratum(
        stage_dir,
        pages,
        fields={
            "stratum": stratum,
            "source": "newberry-italian-paleography-chancery-15c-16c",
            "collection": "Newberry Library Italian Paleography",
            "edition_id": "newberry-italian-paleography-chancery-15c-16c",
            "language": "Italian",
            "script": "Latn",
            "acquisition_medium": "direct_scan",
            "modality": "handwriting",
            "kind": (
                "15c–16c Italian diplomatic dispacci, ducal/Medici chancery letters "
                "and Venetian state documents (cancellaresca italica & secretary hands)"
            ),
            "licence": (
                "Italian Paleography website CC BY-NC-ND 4.0. Newberry facsimiles delivered by "
                "University of Toronto Libraries. Raw images and references retained privately "
                "(publish_image=false, licence_permits_images=false)."
            ),
            "convention": (
                "Published diplomatic/original-script text, retaining parenthesized abbreviation "
                "expansions and editorial spellings. Scribal strikethroughs (<s>) omitted; "
                "two MS-verified four-digit year prefixes ('1522.', '1523.') restored where "
                "markdown converted them into bare <ol> items in record 037. HTML styling and "
                "navigation omitted. Whitespace and Unicode NFC normalized."
            ),
            "contamination": (
                "Public scholarly page transcriptions. Opaque pretraining exposure is unknown. "
                "Exclude MEDUSA 0.2 (Medusa0.2Line-4B and Medusa0.2Line-9B) from independent "
                "scoring because its training names Italian Paleography and does not specify "
                "the included records. Exclude other readers trained on the selected works."
            ),
            "gt_origin": "external-human-verified",
            "track": "depth",
            "publish_image": False,
            "licence_permits_images": False,
        },
        image_checks={"fmt": "JPEG", "min_side": 1000},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source, args.stage, args.stratum)


if __name__ == "__main__":
    main()
