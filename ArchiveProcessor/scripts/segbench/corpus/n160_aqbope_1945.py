#!/usr/bin/env python3
"""Stage the pinned validated Wikisource text and scan for 30 pages of Aqbope (Almaty, 1945)."""

import argparse
import json
from pathlib import Path
import re
import subprocess

from PIL import Image

import common as corpus


STRATUM = "N160"
SOURCE = "aqbope-1945"
SCAN_URL = "https://upload.wikimedia.org/wikipedia/commons/d/d1/Akbope_%28Isa_Baizakov_1945%29.pdf"
PDF_SHA256 = "dbb9c898719548e91a54c4a442af8bf7494b6688390ae330cd0206039fbdcb1a"
REFERENCES = {
    "rev-a.json": "c0412f8c1db8d42daca01ce9e416394eb30086d30f27cd402b47f6ad83e7bfaa",
    "rev-b.json": "7e575f91ffa3b16a7a9ff1dc118ec488fee7d3cea7362ebf976fe69894607377",
}
WIKISOURCE = "https://wikisource.org/wiki/Special:PermanentLink/"
PAGE_WRAP = re.compile(
    r'<noinclude><pagequality level="4" user="[^"]*" /></noinclude><poem>(.*)</poem>'
    r"<noinclude>(.*)</noinclude>",
    re.DOTALL,
)
FOLIO = re.compile(r"\{\{(?:Left|Right)\|(\d+)\}\}")
CENTER = re.compile(r"\{\{[Cc]enter\|([^{}|]*)\}\}")
CONVENTION = (
    "Use the visible verse, section headings and printed folio as in the validated Wikisource page. "
    "Flatten styling, stanza breaks and whitespace. The 1945 fount draws Kazakh U+04B1 with a "
    "macron-like stroke; the reference encodes it as U+04B1."
)
LICENCE = (
    "1945 Kazakh state publishing house edition. Wikimedia Commons labels the file public domain; "
    "underlying rights were not independently established. Wikisource reference CC BY-SA."
)
CONTAMINATION = (
    "Public multilingual Wikisource transcription, so web-text exposure in general models is possible. "
    "See the pinned CHURRO-DS audit and slice note for the checked corpora."
)


def load_pages(source):
    pages = {}
    for name, digest in REFERENCES.items():
        path = source / name
        if corpus.sha256(path) != digest:
            raise ValueError(f"{name}: pinned revision export digest differs")
        for page in json.loads(path.read_text(encoding="utf-8"))["query"]["pages"]:
            revision = page["revisions"][0]
            number = int(page["title"].rsplit("/", 1)[1])
            pages[number] = (revision["revid"], revision["slots"]["main"]["content"])
    return pages


def eligible(leaf, content):
    """A validated verse page with no footnote whose transcribed folio is the leaf number less one."""
    match = PAGE_WRAP.fullmatch(content)
    if match is None or "<ref" in match[1] or len(match[1]) < 500:
        return False
    folio = FOLIO.fullmatch(match[2])
    return folio is not None and int(folio[1]) == leaf - 1


def page_reference(content):
    body, footer = PAGE_WRAP.fullmatch(content).groups()
    body = CENTER.sub(r"\1", body).replace("'''", "")
    if re.search(r"\{\{|\}\}|<|>|''|\[\[|&\w+;", body):
        raise ValueError("Unrecognised markup in the pinned page body")
    lines = [" ".join(line.split()) for line in body.splitlines()]
    lines.append(FOLIO.fullmatch(footer)[1])
    return "\n".join(line for line in lines if line) + "\n"


def draw(pages):
    """30 evenly spaced eligible leaves."""
    leaves = [leaf for leaf in sorted(pages) if 4 <= leaf <= 60 and eligible(leaf, pages[leaf][1])]
    if len(leaves) < 30:
        raise ValueError("Fewer than 30 eligible leaves")
    return [leaves[round(i * (len(leaves) - 1) / 29)] for i in range(30)]


def stage(source, output):
    scan = source / "akbope.pdf"
    if corpus.sha256(scan) != PDF_SHA256:
        raise ValueError("Aqbope PDF digest differs from the pinned scan")
    references = load_pages(source)

    directory = output / "pages"
    directory.mkdir(parents=True)
    rows = []
    for leaf in draw(references):
        revision, content = references[leaf]
        text = page_reference(content)
        page_id = f"aq-{leaf:03}"
        stem = directory / f"{SOURCE}__{page_id}"
        image, truth = stem.with_suffix(".png"), stem.with_suffix(".txt")
        subprocess.run(
            ["pdftoppm", "-f", str(leaf), "-l", str(leaf), "-singlefile",
             "-scale-to", "1700", "-png", str(scan), str(stem)],
            check=True,
        )
        truth.write_text(text, encoding="utf-8")
        with Image.open(image) as rendered:
            width, height = rendered.size
        rows.append(dict(
            source=SOURCE, page_id=page_id, stratum=STRATUM, collection="Aqbope 1945",
            item_url=SCAN_URL, reference_url=f"{WIKISOURCE}{revision}",
            source_page=leaf, source_pdf_sha256=PDF_SHA256,
            reference_json_sha256=REFERENCES["rev-a.json" if leaf <= 31 else "rev-b.json"],
            era="1945", language="Kazakh", script="Cyrl", kind="Printed verse",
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
