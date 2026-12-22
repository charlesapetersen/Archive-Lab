#!/usr/bin/env python3
"""Stage ninth-century St Gall charter rectos with the scholar-reviewed Wartmann edition."""

from __future__ import annotations

import argparse
from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import common as corpus
import extension_manifest as ext


CATALOGUE_SHA256 = "95e1f503c63503e93e09d06fec8a30cf58f73ce227d5c31e0ca32bf36ec911f0"
CONCORDANCE_SHA256 = "4bb217f605fdf17a224294d36306733e123a1391c2eb171e09d8d27154036aae"
EDITION_SHA256 = "8b848cc3549c981ffc7ec66bcfadb689bbdf753d9cff11a3a79965fa6f628bf9"
CATALOGUE_URL = "https://www.e-chartae.ch/de/charters"
EDITION_URL = "https://doi.org/10.5281/zenodo.10083574"
SOURCE = "st-gall-charters-wartmann"
NS = {"tei": "http://www.tei-c.org/ns/1.0"}
ORIGINAL = re.compile(r"^W\. (\d+)/(\d+) \([^\n,]+, O, (\d+)/(\d+),", re.M)
WARTMANN_TEI = re.compile(r"/stgallen/wartmann(\d+)/stgallen\.wartmann\1\.lat\d+\.xml$")
APPARATUS = frozenset("[]{}<>⟨⟩〈〉⟦⟧\ufffd")
XML = "{http://www.w3.org/XML/1998/namespace}"
TEI = f"{{{NS['tei']}}}"
INLINE_ATTRIBUTES = {f"{TEI}seg": {"function"}, f"{TEI}w": {"lemmaRef"}}
CONVENTION = (
    "Join Zeller's original-witness concordance to the catalogue on both ChLA and Chartularium "
    "identifiers, then use the single Formulae TEI Latin body for the corresponding Wartmann "
    "entry. Exclude unresolved apparatus delimiters and unexpected elements. Keep the edition's "
    "spelling, punctuation and abbreviation treatment. Collapse whitespace and apply NFC. "
    "Use one complete catalogue recto per original parchment charter."
)


class Catalogue(HTMLParser):
    def __init__(self, html: str):
        super().__init__()
        self.records = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "search-results-list":
            results = json.loads(dict(attrs)[":search-results"])
            self.records.extend(row["_source"] for row in results)


def concordance(path: Path) -> dict:
    table = subprocess.check_output(
        ["pdftotext", "-f", "542", "-l", "560", "-layout", str(path), "-"], text=True
    )
    rows = [(int(w), int(cs), int(vol), int(no)) for w, cs, vol, no in ORIGINAL.findall(table)]
    by_wartmann = Counter(w for w, _, _, _ in rows)
    by_chla = Counter((vol, no) for _, _, vol, no in rows)
    return {
        (vol, no): (w, str(cs))
        for w, cs, vol, no in rows
        if by_wartmann[w] == 1 and by_chla[vol, no] == 1
    }


def only_child(element: ET.Element, tag: str) -> ET.Element | None:
    children = list(element)
    return children[0] if len(children) == 1 and children[0].tag == f"{TEI}{tag}" else None


def edition_text(xml: bytes, wartmann: int) -> str | None:
    root = ET.fromstring(xml)
    texts = root.findall("tei:text", NS)
    identifier = f"stgallen.wartmann{wartmann:04d}"
    if len(texts) != 1 or texts[0].attrib != {"type": "charta", f"{XML}id": identifier}:
        return None
    bodies = texts[0].findall("tei:body", NS)
    if len(bodies) != 1 or (edition := only_child(bodies[0], "div")) is None:
        return None
    if edition.attrib != {
        "type": "edition", f"{XML}lang": "lat",
        "n": f"urn:cts:formulae:{identifier}.lat001",
    }:
        return None
    charter = only_child(edition, "div")
    if charter is None or charter.attrib != {"n": "1", "type": "textpart", "subtype": "charta"}:
        return None
    paragraphs = list(charter)
    if not paragraphs or any(
        node.tag != f"{TEI}p" or node.attrib != {f"{XML}space": "preserve"}
        for node in paragraphs
    ):
        return None
    for paragraph in paragraphs:
        for node in paragraph.iter():
            for child in node:
                if child.tag not in INLINE_ATTRIBUTES or child.attrib.keys() - INLINE_ATTRIBUTES[child.tag]:
                    return None
            siblings = list(node)
            for left, right in zip(siblings, siblings[1:]):
                if left.tag == right.tag == f"{TEI}w" and not left.tail:
                    return None
    text = unicodedata.normalize("NFC", " ".join(
        " ".join("".join(paragraph.itertext()).split()) for paragraph in paragraphs
    ))
    if len(text.split()) < 50 or any(
        char in APPARATUS or unicodedata.category(char) in {"Co", "Cn"} for char in text
    ):
        return None
    return text


def draw(catalogue_path: Path, concordance_path: Path, edition_path: Path) -> list[dict]:
    for path, expected in (
        (catalogue_path, CATALOGUE_SHA256),
        (concordance_path, CONCORDANCE_SHA256),
        (edition_path, EDITION_SHA256),
    ):
        if corpus.sha256(path) != expected:
            raise ValueError(f"source pin mismatch: {path}")
    records = Catalogue(catalogue_path.read_text(encoding="utf-8")).records
    mappings = concordance(concordance_path)
    eligible = []
    with ZipFile(edition_path) as archive:
        variants = {}
        for name in archive.namelist():
            if match := WARTMANN_TEI.search(name):
                variants.setdefault(int(match[1]), []).append(name)
        for row in records:
            if (
                row["type"] != "privaturkunde" or row["transmission"] != "original"
                or row["language"] != "lateinisch" or row["material"] != "pergament"
                or not row["image_name_recto"]
                or not 800 <= (row["earliest_year"] or 0) <= (row["latest_year"] or 0) <= 899
                or not str(row["chla_number"]).isdigit()
            ):
                continue
            mapping = mappings.get((row["chla_volume"], int(row["chla_number"])))
            if mapping is None or mapping[1] != row["cs_number"]:
                continue
            wartmann = mapping[0]
            files = variants.get(wartmann, [])
            if len(files) != 1 or not files[0].endswith(".lat001.xml"):
                continue
            if (text := edition_text(archive.read(files[0]), wartmann)) is not None:
                eligible.append(dict(row, wartmann=wartmann, truth=text))
    for field in ("shelfmark", "id", "wartmann", "image_name_recto"):
        if len({row[field] for row in eligible}) != len(eligible):
            raise ValueError(f"duplicate identity in eligible catalogue: {field}")
    eligible.sort(key=lambda row: (row["earliest_year"], row["latest_year"], row["wartmann"]))
    print(f"{len(eligible)} ninth-century concordance matches")
    return ext.even_sample(eligible, 40)


def image_name(row: dict) -> str:
    return f"wartmann{row['wartmann']:04d}-recto.jpg"


def image_url(row: dict) -> str:
    expected_base = f"https://www.e-chartae.ch/loris/images/documents/{row['id']}"
    if type(row["id"]) is not int or row["id"] <= 0:
        raise ValueError("invalid catalogue ID")
    if row["image_server_base_path"] != expected_base or not re.fullmatch(
        r"[\w.-]+r\.jp2", row["image_name_recto"]
    ):
        raise ValueError(f"unexpected recto identity: {row['id']}")
    return f"{expected_base}/{row['image_name_recto']}/full/2400,/0/default.jpg"


def stage(rows: list[dict], images: Path, output: Path, stratum: str) -> None:
    if output.exists():
        raise FileExistsError(output)
    receipt = json.loads((images / "fetch-result.json").read_text(encoding="utf-8"))
    image_receipts = {file["filename"]: file for file in receipt["files"] if file["status"] == "ok"}
    pages = []
    for row in rows:
        filename = image_name(row)
        photo = images / filename
        if filename not in image_receipts:
            raise ValueError(f"no successful download receipt: {filename}")
        entry = image_receipts[filename]
        if entry["url"] != image_url(row) or entry["sha256"] != corpus.sha256(photo):
            raise ValueError(f"image receipt mismatch: {filename}")
        pages.append(ext.StagedPage(
            f"wartmann{row['wartmann']:04d}", photo.read_bytes(), row["truth"],
            {
                "item_url": f"{CATALOGUE_URL}/view/{row['id']}",
                "reference_url": EDITION_URL,
                "image_url": entry["url"],
                "shelfmark": row["shelfmark"],
                "chartularium_number": row["cs_number"],
                "chla_reference": row["chla_reference"],
                "witness_date_bounds": [row["earliest_year"], row["latest_year"]],
            },
        ))
    with tempfile.TemporaryDirectory(prefix=".st-gall-", dir=output.parent) as folder:
        candidate = Path(folder) / "candidate"
        candidate.mkdir(mode=0o700)
        ext.stage_stratum(
            candidate, pages,
            fields={
                "stratum": stratum, "source": SOURCE, "track": "breadth",
                "collection": "St Gall Abbey Archive private charters",
                "language": "Latin", "script": "Latn", "era": "9th century CE",
                "era_bucket": "0_1000", "kind": "Handwritten parchment charters",
                "publication_city": "St Gall", "publication_country": "Switzerland",
                "licence": "e-chartae images CC BY-NC. Formulae v1.0.1 edition CC BY 4.0.",
                "convention": CONVENTION,
                "contamination": "Candidate stage pending source exposure and training-pool review.",
            },
            image_checks={"fmt": "JPEG", "min_side": 600},
        )
        candidate.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", type=Path, required=True)
    parser.add_argument("--concordance", type=Path, required=True)
    parser.add_argument("--edition", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch-manifest", type=Path)
    mode.add_argument("--out", type=Path)
    parser.add_argument("--images", type=Path)
    parser.add_argument("--stratum", default="N9999", help="Use a reserved ID only when ready to freeze.")
    parser.add_argument("--omit-wartmann", type=int, action="append", default=[],
                        help="Omit an explicitly documented unavailable charter after sampling.")
    args = parser.parse_args()
    chosen = draw(args.catalogue, args.concordance, args.edition)
    if set(args.omit_wartmann) - {row["wartmann"] for row in chosen}:
        parser.error("omission does not name a charter in the sampled draw")
    chosen = [row for row in chosen if row["wartmann"] not in args.omit_wartmann]
    if args.fetch_manifest:
        manifest = [{"url": image_url(row), "filename": image_name(row)} for row in chosen]
        with args.fetch_manifest.open("x", encoding="utf-8") as output:
            json.dump(manifest, output, indent=2)
            output.write("\n")
    else:
        if not args.images:
            parser.error("--out requires --images")
        stage(chosen, args.images, args.out, args.stratum)
