#!/usr/bin/env python3
"""Stage the pinned Sundanese Wikisource body and scan for 30 leaves of Volksalmanak Soenda 1930."""

import argparse
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, Comment, NavigableString, Tag
from PIL import Image

import common as corpus


STRATUM = "L127"
SOURCE = "volksalmanak-soenda-1930"
FILENAME = "Volksalmanak Soenda XII, 1930.pdf"
SCAN_URL = "https://upload.wikimedia.org/wikipedia/commons/7/77/Volksalmanak_Soenda_XII%2C_1930.pdf"
PDF_SHA256 = "163fb19e87c4626bfc3dc159d95e531208e283e2cc959650b0f605a60020ff1c"
WIKISOURCE = "https://su.wikisource.org/wiki/Special:PermanentLink/"
# Scan leaf, validated revision, and downloaded rendition SHA-256.
# Draw: 30 evenly spaced leaves of the 177 validated leaves 18-405 with no table markup, no dotted-leader,
# missing-picture or illegible-text template or footnote, and at least 1000 extracted wikitext characters.
PAGES = (
    (51, 38075, "14a75402fb45c5cc8ef66f193f353d4df94f4b7439bf66823a80ec0abf86c158"),
    (79, 37640, "b29c314a69884167506379ff5b9bcfca9620347252374b442601afdc4755a42f"),
    (154, 38530, "684b97019147e3f6a853c00c55282f5a256b953ecf9b4b7abbe9b19f21ca108a"),
    (165, 37675, "8f1c41f75bc2a44852b103443cf529fef3d2b902e8b6d5a247f0f2b9b62d5413"),
    (182, 38398, "195cd5f21deaf890d9b64ca6a57a8735fe5f11fc0745d27a5648926ed4893b94"),
    (195, 38454, "f92481158decd1331a7f41c95a13f1bade0a0bb8032dd51723eb1a049e57edf3"),
    (203, 38448, "0dd0b4ac6565a8c6165ec8a62c612cf47791b41d69a60b2ca2d3ddd3f4719c4d"),
    (213, 38241, "498121675d47aa99ae2ea01bd88063495529518ffeff9e4f1e1183c28f99137c"),
    (222, 38227, "5d3ac56bcadf85d9e13f6577f0f0a16a085a7b998c53c4e7392f0f5e44f3ef84"),
    (232, 38445, "7b55c1e9dbbdfb720b678cc2b90208c702cb8db207858b1dd60b9762e5d5b521"),
    (240, 37568, "804ff923b9e8017228f1b366423867cd0d1441c9806c127b10af4463c74b8790"),
    (252, 38397, "33388a3ae0a68f185a1e494961a9f81afc897284c22829c52bafef98267b2701"),
    (260, 37724, "c84114aa1411071ec80794c495e57946c27191764232af0632dde6f7778ea2d1"),
    (270, 37694, "3baf2e3c8d06684a3e832bb8f98a9f97eec91039a773088de3d0004a8f21e779"),
    (286, 38253, "9c846b100e501396a71df2aed186fc9f48c998e22c0e02faf6eb5700bad362c3"),
    (293, 37804, "0ce136d68504cb903c1f0c6802d09ec8ae34e4553f3b3d6a4593f724f87c5c61"),
    (303, 38088, "a6f5a70fff8faaa4fa5dc8d564140d0e56f2cc7c6848c22a42575250f79b090f"),
    (311, 40963, "ad99cc6f531c6cf1bb7b039b7f492e8bd896b709c330a1a3045dbf958e84c62f"),
    (319, 38166, "2320277fa450b2252ba04837acb5e336e9229e936094ffcf7782a527dcef2e74"),
    (325, 38181, "36eb9591ca25a36baa7c5a536aa808bcd2a5305a610a9d985cc7606448e93f4b"),
    (332, 40977, "a441bae1b00ae1a453d2b5046b519c872f48cf66ce6b0c63626d6b6a2c94015f"),
    (338, 40983, "a81fb68939afdeb7181ccc3560f0bf0bdf75b5a5ca9ce6d8d16044828747cffb"),
    (345, 39760, "58526504698a884b8777533b804d884977b30ac5ee0bda29a761c0bacffcd91b"),
    (352, 38199, "2cdcb1ce28b534336346b85a4fc121ced8338f4f69b1a6df9b14a50c2eb87f05"),
    (364, 38330, "6d13d86aef12332ce258c6c5615be64dc9a0b548b0a2e735789273e1ed9ab4d1"),
    (380, 38078, "ec218c582171b71a189090cfc49def153726ec7a5e5ed218304bf923eacc6e9a"),
    (387, 38345, "644e0ccf1c151c940e7c40e50dfdabbec55e5fcb5f37dc9d2b490c192d0da1c4"),
    (393, 38351, "62c47efb990f15795c2b721642a48daf132b8d8465f0b95ae60d88a8e5cd7f30"),
    (399, 38358, "e1d44b662151612374e98919e5aa932efbd07a4aa9fa63554ad6e9f10f7cf476"),
    (405, 38246, "052144a686d9a10b84d9754aaa89ca3d1b7e75eb4a6123c2d7aa897b04e9b117"),
)
CONVENTION = (
    "Use the visible text in the validated Wikisource page body, including running heads and folios "
    "represented there and the edition's numbered lists. Read rows and cells in published order. "
    "Flatten styling and whitespace."
)
LICENCE = (
    "1930 Balai Pustaka almanac. Wikimedia Commons labels the file CC0; digital copy credited to "
    "Lopian, Universitas Padjadjaran. Underlying rights were not independently established. "
    "Wikisource reference CC BY-SA 4.0."
)
CONTAMINATION = (
    "Public Sundanese Wikisource transcription, so web-text exposure in general models is possible. "
    "See the pinned CHURRO-DS audit and slice note for the checked corpora."
)


def visible_text(node):
    if isinstance(node, Comment):
        return ""
    if isinstance(node, NavigableString):
        return str(node)
    if not isinstance(node, Tag):
        return ""
    if node.name in {"style", "script"}:
        return ""
    if node.has_attr("hidden") or re.search(
        r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b",
        node.get("style", ""),
        re.IGNORECASE,
    ):
        raise ValueError("Hidden element in the pinned page body")
    if node.name == "br":
        return "\n"
    if node.name == "ol":
        value = int(node.get("start", 1))
        style = node.get("type", "1")
        if (style not in {"1", "a"} or any(key in node.attrs for key in ("reversed", "class"))
                or node.get("style", "list-style-type:decimal") != "list-style-type:decimal"):
            raise ValueError("Unsupported list marker in the pinned page")
        entries = []
        for item in node.children:
            if isinstance(item, Comment) or (isinstance(item, NavigableString) and not item.strip()):
                continue
            if not isinstance(item, Tag) or item.name != "li":
                raise ValueError("Unexpected content directly inside the pinned ordered list")
            if "mw-empty-elt" in item.get("class", []):
                continue
            if any(key in item.attrs for key in ("class", "style", "type", "hidden")):
                raise ValueError("Unsupported list item style in the pinned page")
            value = int(item.get("value", value))
            if style == "a" and not 1 <= value <= 26:
                raise ValueError("Unsupported alphabetic list position")
            marker = str(value) if style == "1" else chr(ord("a") + value - 1)
            body = "".join(visible_text(child) for child in item.children)
            entries.append(f"{marker}. {body}")
            value += 1
        return "\n" + "\n".join(entries) + "\n"
    if node.name in {"ul", "li"}:
        raise ValueError("Unsupported list structure in the pinned page")
    if node.name == "tr":
        cells = node.find_all(["td", "th"], recursive=False)
        return "\n" + " ".join(visible_text(cell).strip() for cell in cells) + "\n"
    contents = "".join(visible_text(child) for child in node.children)
    if node.name in {"center", "dd", "div", "dl", "p", "section"}:
        return "\n" + contents + "\n"
    return contents


def page_reference(path, page, revision, expected_sha256):
    if corpus.sha256(path) != expected_sha256:
        raise ValueError(f"{path.name}: pinned HTML digest differs")
    document = BeautifulSoup(path.read_bytes(), "html.parser")
    permalink = document.select_one("#t-permalink a")
    title = f"Kaca:{FILENAME.replace(' ', '_')}/{page}"
    expected = {"title": [title], "oldid": [str(revision)]}
    if permalink is None or parse_qs(urlsplit(permalink["href"]).query) != expected:
        raise ValueError(f"{path.name}: expected the pinned scan leaf and page revision")
    quality = document.select_one(".prp-page-qualityheader.quality4")
    body = document.select_one(".pagetext")
    if quality is None or body is None:
        raise ValueError(f"{path.name}: expected a validated page body")
    lines = [" ".join(line.split()) for line in visible_text(body).splitlines()]
    return "\n".join(line for line in lines if line) + "\n"


def stage(source, output):
    scan = source / "vs1930.pdf"
    if corpus.sha256(scan) != PDF_SHA256:
        raise ValueError("Volksalmanak PDF digest differs from the pinned scan")

    pages = output / "pages"
    pages.mkdir(parents=True)
    rows = []
    for page, revision, html_digest in PAGES:
        text = page_reference(source / f"p{page:03}.html", page, revision, html_digest)
        if len(text.strip()) < 500:
            raise ValueError(f"Leaf {page}: expected substantive validated text")
        page_id = f"vs-{page:03}"
        stem = pages / f"{SOURCE}__{page_id}"
        image, truth = stem.with_suffix(".png"), stem.with_suffix(".txt")
        subprocess.run(
            ["pdftoppm", "-f", str(page), "-l", str(page), "-singlefile",
             "-scale-to", "1700", "-png", str(scan), str(stem)],
            check=True,
        )
        truth.write_text(text, encoding="utf-8")
        with Image.open(image) as rendered:
            width, height = rendered.size
        rows.append(dict(
            source=SOURCE, page_id=page_id, stratum=STRATUM, collection="Volksalmanak Soenda 1930",
            item_url=SCAN_URL, reference_url=f"{WIKISOURCE}{revision}",
            source_page=page, source_pdf_sha256=PDF_SHA256, reference_html_sha256=html_digest,
            era="1930", language="Sundanese", script="Latn", kind="Printed almanac",
            convention=CONVENTION, licence=LICENCE, licence_permits_images=False,
            publish_image=False, over_cap=False, contamination=CONTAMINATION,
            image_sha256=corpus.sha256(image), truth_sha256=corpus.sha256(truth),
            truth_chars=len(text.strip()), width=width, height=height,
        ))
    corpus.write_jsonl(output / "source-pairs.jsonl", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    stage(**vars(parser.parse_args()))
