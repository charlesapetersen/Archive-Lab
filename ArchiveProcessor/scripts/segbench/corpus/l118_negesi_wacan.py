#!/usr/bin/env python3
"""Stage the pinned Wikisumber body and scan for 13 leaves of Negesi Wacan."""

import argparse
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, Comment, NavigableString, Tag
from PIL import Image

import common as corpus


STRATUM = "L118"
SOURCE = "negesi-wacan-1977"
FILENAME = "Negesi Wacan.pdf"
SCAN_URL = "https://upload.wikimedia.org/wikipedia/commons/1/16/Negesi_Wacan.pdf"
PDF_SHA256 = "62e9e46dfb2674cde678d5f7839ebd83e3900104258f7cec09faabda5c8469cb"
WIKISUMBER = "https://jv.wikisource.org/wiki/Special:PermanentLink/"
# Scan leaf, validated revision, and downloaded rendition SHA-256.
PAGES = (
    (8, 80715, "3aeebe6c0bdffe993a9ec05d216e9529736ed6e2424646e6005dff4b498c51a8"),
    (9, 80719, "0d5cf31b0b28e8d9fe4317637c9a998ab0d92ce4d1f838b601e23a6cef4a28ea"),
    (10, 80834, "923c64fc5254a210a139d56c8bb576c1d22723b8fdf00c10af07ba0e6786e232"),
    (11, 80835, "e60183c60babfffbc67f92eff76b0969dc5d0b4a3280cf58ba4ab1d4777f573d"),
    (13, 80890, "6e9ed1d75e9a72d3a598705bf3920de451b65ad3373f6fbc886cf160f6aa02b3"),
    (15, 81099, "7753079f5cb06d0d1f03c74e716fd7fb826aee70a044b8807722fade0a5c6f11"),
    (17, 81098, "983c750c675e85984c67a257460baf8f1254378492ef3f831004d8d465cbbef8"),
    (18, 80989, "1e9d5b6d93ac66d6b389c2b65346efd04890d137258aa07c8baea1b19b113b05"),
    (20, 80836, "d4028aa2fc1b0786e50245db5b0730ae5c0169bcf46baec5b7076fe2959d860d"),
    (21, 80818, "1849900294ed8b6034a08f22da75cd69bb0db7252dbb7b8df88d4b24e4d38442"),
    (23, 80837, "205c9cf2baf558d0f611bc1bd281bb91713d2853577e2b613192e09565153520"),
    (24, 80838, "890e3cebab79514ca59211e6aaba8d14a295d5e5b58ae21df5c7b0a0793f7090"),
    (27, 80839, "8e1122a2d66e24a509a12394d6bae698407d8fea1974593e200478115988415b"),
)
CONVENTION = (
    "Use the visible text in the validated Wikisumber page body, including printed folios "
    "represented in that body and the edition's numbered and lettered lists. Read rows and "
    "cells in published order. Flatten styling and whitespace."
)
LICENCE = (
    "1977 Pradnya Paramita edition. Wikimedia Commons labels the digitized file public "
    "domain in Indonesia under its expired-copyright template. Underlying rights "
    "were not independently established. Wikisumber reference CC BY-SA 4.0."
)
CONTAMINATION = (
    "Wikisumber public proofread edition. The pinned CHURRO-DS audit and source review "
    "document the checked corpora and remaining web-exposure uncertainty."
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
        if style not in {"1", "a"} or any(key in node.attrs for key in ("reversed", "class", "style")):
            raise ValueError("Unsupported list marker in the pinned page")
        entries = []
        for item in node.children:
            if isinstance(item, Comment) or (isinstance(item, NavigableString) and not item.strip()):
                continue
            if not isinstance(item, Tag) or item.name != "li":
                raise ValueError("Unexpected content directly inside the pinned ordered list")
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
    scan = source / FILENAME.replace(" ", "_")
    if corpus.sha256(scan) != PDF_SHA256:
        raise ValueError("Negesi Wacan PDF digest differs from the pinned scan")

    pages = output / "pages"
    pages.mkdir(parents=True)
    rows = []
    for page, revision, html_digest in PAGES:
        text = page_reference(source / f"{page:02}-{revision}.html", page, revision, html_digest)
        if len(text.strip()) < 500:
            raise ValueError(f"Leaf {page}: expected substantive validated text")
        page_id = f"nw-{page:02}"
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
            source=SOURCE, page_id=page_id, stratum=STRATUM, collection="Negesi Wacan",
            item_url=SCAN_URL, reference_url=f"{WIKISUMBER}{revision}",
            source_page=page, source_pdf_sha256=PDF_SHA256, reference_html_sha256=html_digest,
            era="1977", language="Javanese", script="Latn", kind="Printed language instruction",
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
