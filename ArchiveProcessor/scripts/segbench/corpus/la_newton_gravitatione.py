#!/usr/bin/env python3
"""Stage holograph neo-Latin pages from the Newton Project TEI and Cambridge's facsimiles."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString

import extension_manifest as ext

EDITION = "https://www.newtonproject.ox.ac.uk/view/texts/diplomatic/THEM00093"
TEI_URL = "https://www.newtonproject.ox.ac.uk/view/texts/xml/THEM00093"
TEI_SHA256 = "5374773240a2f8b411ac0c90aca4248ae24d8ffe340854fc2a596e77831307ec"
MANIFEST_URL = "https://cudl.lib.cam.ac.uk/iiif/MS-ADD-04003"
MANIFEST_SHA256 = "5af4c9e17fec88cf6b8dd15cd0f1ee5baf00c624a0168f7f35988043d57c86a5"
BUNDLE_SHA256 = "bba718d02791c53db169bbf157646433c1acb3235cf5ae8120183afc53cfc800"
PAGES = 20
OMIT = ["del", "gap", "fw", "note", "reg", "corr", "supplied"]
BLOCKS = ["p", "ab", "head", "list", "item"]


def page_text(xml):
    body = BeautifulSoup(xml, "html.parser")
    for comment in body.find_all(string=lambda s: isinstance(s, Comment)):
        comment.extract()
    for node in body.find_all(OMIT):
        node.extract()
    # Source newlines are markup layout; only <lb/> and blocks break a line.
    for string in body.find_all(string=True):
        string.replace_with(NavigableString(re.sub(r"\s+", " ", string)))
    for lb in body.find_all("lb"):
        lb.insert_before(("-" if lb.get("type") == "hyphenated" else "") + "\n")
    for block in body.find_all(BLOCKS):
        block.insert_before("\n")
        block.insert_after("\n")
    return "\n".join(line for raw in body.get_text().split("\n") if (line := " ".join(raw.split())))


def draw(tei, manifest):
    """Pages without anchored margin additions, in a fixed hash order."""
    body = tei[tei.index("<pb "):tei.index("</body>")]
    parts = re.split(r"(<pb [^>]*>)", body)[1:]
    canvases = {c["images"][0]["resource"]["service"]["@id"]: c["label"]
                for c in manifest["sequences"][0]["canvases"]}
    eligible = []
    for head, xml in zip(parts[::2], parts[1::2]):
        if re.search(r'<addSpan|<anchor|place="[^"]*[mM]argin', xml):
            continue
        if len(re.sub(r"<[^>]+>", "", xml).split()) < 100:
            continue
        folio = re.search(r'n="([^"]+)"', head).group(1)
        number = int(re.search(r'facs="#i(\d+)"', head).group(1))
        service = next(s for s in canvases if s.endswith("-%05d.jp2" % number))
        if canvases[service] != folio:
            raise ValueError(f"Facsimile label mismatch at {folio}")
        eligible.append((number, folio, service + "/full/full/0/default.jpg", xml))
    picked = sorted(eligible, key=lambda p: sha256(f"newton-add4003:{p[1]}".encode()).hexdigest())[:PAGES]
    return sorted(picked)


def stage(source, stage_dir, stratum):
    tei_raw = (source / "THEM00093").read_bytes()
    manifest_raw = (source / "MS-ADD-04003").read_bytes()
    if sha256(tei_raw).hexdigest() != TEI_SHA256 or sha256(manifest_raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Edition or facsimile manifest differs from the pinned copy")
    fetched = {f["url"]: source / "img" / f["filename"]
               for f in json.loads((source / "img" / "fetch-result.json").read_text())["files"]}
    bundle = sha256()
    pages = []
    for number, folio, url, xml in draw(tei_raw.decode("utf-8"), json.loads(manifest_raw)):
        image = fetched[url].read_bytes()
        bundle.update(sha256(image).digest())
        pages.append(ext.StagedPage(f"add4003-{folio}", image, page_text(xml), {
            "item_url": f"https://cudl.lib.cam.ac.uk/view/MS-ADD-04003/{number}",
            "reference_page_id": f"THEM00093:{folio}",
            "facsimile_url": url,
            "source_scan_id": f"MS-ADD-04003-000-{number:05d}",
        }, suffix=".jpg"))
    if bundle.hexdigest() != BUNDLE_SHA256:
        raise ValueError(f"Facsimiles differ from the pinned bundle: {bundle.hexdigest()}")

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "newton-project-add4003",
        "collection": "Newton, De Gravitatione et æquipondio fluidorum (holograph), Cambridge University Library",
        "work_id": "newton-de-gravitatione",
        "edition_id": "newton-project-THEM00093",
        "source_shelfmark": "Cambridge University Library, MS Add. 4003",
        "edition_url": EDITION,
        "reference_url": TEI_URL,
        "reference_source_sha256": TEI_SHA256,
        "language": "Latin",
        "script": "Latn",
        "era": "Early Modern",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Seventeenth-century holograph neo-Latin scholarly treatise",
        "licence": "Text CC BY-NC-ND 3.0 (Newton Project); images CC BY-NC 4.0 (Cambridge University "
                   "Library). Inputs kept private.",
        "convention": "Newton Project diplomatic reading in XML order: original spellings and "
                      "abbreviations, inline additions kept; deleted text, folio numbers, catchwords, "
                      "notes and editorial supplements omitted. Pages with margin additions excluded.",
        "contamination": "Published scholarly text (Hall and Hall 1962) and public online edition; "
                         "exposure in training is possible. No known OCR training match.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 1000})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source, args.stage, args.stratum)
