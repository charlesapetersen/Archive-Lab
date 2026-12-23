#!/usr/bin/env python3
"""Stage the pinned Assamese Wikisource body and scan for 30 prose leaves of a 1905 Assamese reader."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, Comment, NavigableString, Tag
from PIL import Image

import common as corpus


STRATUM = "N167"
SOURCE = "assamese-reader-1905"
SCAN_URL = ("https://upload.wikimedia.org/wikipedia/commons/c/c3/"
            "Subject_Of_Examination_In_The_Assamese_Language.djvu")
WIKISOURCE = "https://as.wikisource.org/wiki/Special:PermanentLink/"
# Pinned inputs: the scan, the revision exports, and one rendered page per drawn leaf.
# Draw: 30 evenly spaced of the validated prose leaves 5-78 that carry a running head and no verse,
# table or footnote markup. Canonical verse later in the anthology is outside the range.
PINS = Path(__file__).with_name("n167_assamese_reader_1905_pins.json")
PINS_SHA256 = "55815eb288ea4f60125dac4478315f277d683665561359d0457808a9361729e7"
CONVENTION = (
    "Use the visible text in the validated Wikisource page body, including running heads and folios "
    "represented there. Flatten styling and whitespace; omit ornamental rules and picture content. "
    "Where the transcription uses the Bengali-form ru/ruu display template, encode the letter as "
    "Assamese ra (U+09F0) with its vowel sign."
)
LICENCE = (
    "1905 anthology published by Maheswar Goswami, Guwahati; Digital Library of India scan. Wikimedia "
    "Commons labels the file public domain; underlying rights were not independently established. "
    "Wikisource reference CC BY-SA 4.0."
)
CONTAMINATION = (
    "Public Assamese Wikisource transcription, which public Indic OCR datasets draw on, so model "
    "exposure is possible. See the pinned CHURRO-DS audit and slice note for the checked corpora."
)
DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# The template "Bengali ru" expands to U+09B0 plus the vowel sign purely to get that glyph shape.
TEMPLATE = re.compile("\\{\\{বঙালী ৰ")
BENGALI_RU = re.compile("র(?=[ুূ])")
RULE_LINE = re.compile("[\\s⸺⸻—–_-]+")


def visible_text(node):
    if isinstance(node, Comment):
        return ""
    if isinstance(node, NavigableString):
        return str(node)
    if not isinstance(node, Tag) or node.name in {"style", "script"}:
        return ""
    if node.has_attr("hidden") or re.search(
        r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b",
        node.get("style", ""),
        re.IGNORECASE,
    ):
        raise ValueError("Hidden element in the pinned page body")
    if node.name in {"ol", "ul", "li", "table"}:
        raise ValueError("Unsupported structure in the pinned page body")
    if node.name == "br":
        return "\n"
    contents = "".join(visible_text(child) for child in node.children)
    if node.name in {"center", "div", "p"}:
        return "\n" + contents + "\n"
    return contents


def revision_templates(source, digests):
    """Leaf number -> (revision id, count of Bengali-form display templates)."""
    leaves = {}
    for name, digest in digests.items():
        path = source / name
        if corpus.sha256(path) != digest:
            raise ValueError(f"{name}: pinned revision export digest differs")
        for page in json.loads(path.read_text(encoding="utf-8"))["query"]["pages"]:
            revision = page["revisions"][0]
            leaf = int(page["title"].rsplit("/", 1)[1].translate(DIGITS))
            content = revision["slots"]["main"]["content"]
            leaves[leaf] = (revision["revid"], len(TEMPLATE.findall(content)))
    return leaves


def page_reference(path, revision, expected_sha256, templates):
    if corpus.sha256(path) != expected_sha256:
        raise ValueError(f"{path.name}: pinned HTML digest differs")
    document = BeautifulSoup(path.read_bytes(), "html.parser")
    permalink = document.select_one("#t-permalink a")
    if permalink is None or parse_qs(urlsplit(permalink["href"]).query)["oldid"] != [str(revision)]:
        raise ValueError(f"{path.name}: expected the pinned page revision")
    quality = document.select_one(".prp-page-qualityheader.quality4")
    body = document.select_one(".pagetext")
    if quality is None or body is None:
        raise ValueError(f"{path.name}: expected a validated page body")
    text = visible_text(body).replace("﻿", "")
    text, replaced = BENGALI_RU.subn("ৰ", text)
    if replaced != templates:
        raise ValueError(f"{path.name}: {replaced} Bengali-form letters, {templates} display templates")
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line and not RULE_LINE.fullmatch(line)) + "\n"


def stage(source, output):
    if corpus.sha256(PINS) != PINS_SHA256:
        raise ValueError("Pinned input list differs")
    pins = json.loads(PINS.read_text(encoding="utf-8"))
    scan = source / "scan.djvu"
    if corpus.sha256(scan) != pins["djvu_sha256"]:
        raise ValueError("Scan digest differs from the pinned DjVu")
    leaves = revision_templates(source, pins["revision_exports"])

    pages = output / "pages"
    pages.mkdir(parents=True)
    rows = []
    for leaf, revision, html_digest in pins["pages"]:
        if leaves[leaf][0] != revision:
            raise ValueError(f"Leaf {leaf}: revision export differs from the pinned revision")
        text = page_reference(source / f"p{leaf:03}.html", revision, html_digest, leaves[leaf][1])
        if len(text.strip()) < 500:
            raise ValueError(f"Leaf {leaf}: expected substantive validated text")
        page_id = f"as-{leaf:03}"
        stem = pages / f"{SOURCE}__{page_id}"
        image, truth = stem.with_suffix(".png"), stem.with_suffix(".txt")
        bitmap = stem.with_suffix(".ppm")
        subprocess.run(["ddjvu", "-format=ppm", f"-page={leaf}", str(scan), str(bitmap)], check=True)
        with Image.open(bitmap) as rendered:
            width, height = rendered.size
            rendered.save(image)
        bitmap.unlink()
        truth.write_text(text, encoding="utf-8")
        rows.append(dict(
            source=SOURCE, page_id=page_id, stratum=STRATUM,
            collection="Assamese examination reader 1905",
            item_url=SCAN_URL, reference_url=f"{WIKISOURCE}{revision}",
            source_page=leaf, source_djvu_sha256=pins["djvu_sha256"], reference_html_sha256=html_digest,
            era="1905", language="Assamese", script="Beng", kind="Printed anthology",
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
