#!/usr/bin/env python3
"""Stage Latin Gothic-type incunable pages from the Reichenau PAGE XML deposit."""

import argparse
import html
import re
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZipFile

import extension_manifest as ext

DEPOSIT = "https://zenodo.org/records/11046062"
ARCHIVE_SHA256 = "993d73ca5896507dec72b12509120f526bc1da5b9e8ba3bc5fe9fd982cf6a8d1"
PAGES_PER_EDITION = 4
MIN_LINE_SHARE = 0.8
# slug: (first page id, last page id, titleinfo id, author and title, imprint)
EDITIONS = {
    "oratio": (7474406, 7474420, 7397617, "Wimpfeling, Oratio quaerulosa contra invasores sacerdotum",
               "[Speyer: Konrad Hist, c. 1496]"),
    "aqua": (7561038, 7561050, 7555048, "Turrecremata, De efficacia aquae benedictae",
             "[Augsburg: Anton Sorg, c. 1476]"),
    "superstitiosis": (7604753, 7604766, 7589090, "Heinrich von Gorkum, De superstitiosis quibusdam casibus",
                       "[Esslingen: Konrad Fyner, not after 1473]"),
    "horis": (7681773, 7681785, 7670844, "Trotti, De horis canonicis", "[Ulm: Johann Zainer, c. 1476]"),
    "fraternitatibus": (7474260, 7474274, 7397615, "De fraternitatibus", "[Memmingen: Albrecht Kunne], 1500"),
    "vitiis": (7606376, 7606391, 7571924, "Guilelmus Peraldus, Summa de vitiis",
               "[Basel: Michael Wenssler, not after 1475]"),
    "rhetorica": (7637463, 7637474, 7621180, "Guilelmus Arvernus, Rhetorica divina",
                  "[Freiburg: Kilian Fischer, not after 1491]"),
}


def page_lines(xml):
    if len(re.findall(r"<TextRegion\b", xml)) < 1 or 'status="GT"' not in xml:
        raise ValueError("Page is not a ground-truth transcription")
    lines = []
    for block in re.findall(r"<TextLine\b.*?</TextLine>", xml, re.S):
        texts = re.findall(r"<Unicode>(.*?)</Unicode>", block, re.S)
        if texts and texts[-1].strip():
            # Transkribus writes the printed line-end hyphen as U+00AC.
            lines.append(html.unescape(texts[-1]).strip().replace("¬", "-"))
    return lines


def stage(archive, stage_dir, stratum):
    if sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Archive does not match the pinned deposit")
    pages = []
    with ZipFile(archive) as bundle:
        xml_names = {int(Path(n).stem): n for n in bundle.namelist() if n.endswith(".xml")}
        for slug, (first, last, record, title, imprint) in EDITIONS.items():
            found = {i: page_lines(bundle.read(xml_names[i]).decode("utf-8"))
                     for i in range(first, last + 1) if i in xml_names}
            floor = MIN_LINE_SHARE * median(len(v) for v in found.values())
            eligible = [i for i, v in found.items() if len(v) >= floor]
            draw = sorted(sorted(eligible, key=lambda i: sha256(str(i).encode()).hexdigest())[:PAGES_PER_EDITION])
            if len(draw) != PAGES_PER_EDITION:
                raise ValueError(f"Too few full pages in {slug}")
            for number in draw:
                xml_name = xml_names[number]
                image_name = xml_name.replace("/page/", "/")[:-4] + ".jpg"
                pages.append(ext.StagedPage(f"p{number}", bundle.read(image_name), "\n".join(found[number]), {
                    "item_url": f"https://digital.blb-karlsruhe.de/blbihd/content/pageview/{number}",
                    "reference_page_id": xml_name,
                    "facsimile_id": image_name,
                    "work_id": f"blb-{record}",
                    "edition_id": f"blb-{record}",
                    "title": f"{title}, {imprint}",
                }, suffix=".jpg"))

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "blb-reichenau-incunables",
        "collection": "Reichenauer Inkunabeln (Latin), Badische Landesbibliothek",
        "edition_url": DEPOSIT,
        "reference_url": DEPOSIT,
        "reference_source_sha256": ARCHIVE_SHA256,
        "language": "Latin",
        "script": "Latn",
        "era": "Early Modern",
        "acquisition_medium": "direct_scan",
        "modality": "print",
        "kind": "Gothic-type Latin incunables with scribal abbreviations",
        "licence": "CC BY-SA 4.0 (Zenodo deposit 11046062, Badische Landesbibliothek). Inputs kept private.",
        "convention": "Publisher's PAGE XML line transcription in file order. Abbreviations unexpanded, "
                      "original letter forms kept, line-end hyphen sign mapped to '-'. Handwritten "
                      "marginalia are not transcribed.",
        "contamination": "The deposit is an upstream source of CHURRO-DS. Exclude CHURRO-trained readers "
                         "and any reader trained on this deposit, including the BLB recognition models.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 1000})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.archive, args.stage, args.stratum)
