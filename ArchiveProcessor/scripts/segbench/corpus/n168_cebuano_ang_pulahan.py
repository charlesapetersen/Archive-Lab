#!/usr/bin/env python3
"""Stage scan/reference pairs from the 1919 first edition of Ang pulahan."""

import argparse
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata

import common as corpus
import extension_manifest as ext


STRATUM = "N168"
SOURCE = "cebuano-ang-pulahan-1919"
FILE = "Ang pulahan (microform) - sugilanong binisaya (IA apt6492.0001.001.umich.edu).pdf"
SCAN_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/2/2e/"
    "Ang_pulahan_%28microform%29_-_sugilanong_binisaya_%28IA_apt6492.0001.001.umich.edu%29.pdf"
)
SCAN_SHA = "3e32f27f25f247038b83be13746c32bd5eeaf89178e7f5af335ac7376a475a60"
REVISION_EXPORTS = {
    "revisions-00.json": "86a32eb3d9a044d4566ac8052349a5a42c9ecc329cd2d5abe9927b0407661ba3",
    "revisions-15.json": "2569ec8587f8eebc879a54eef85bbb8b84cd730426fed56074d987b95ccaf1d1",
}
# The 15 sampled prose leaves with supported presentation markup and substantive text.
LEAVES = (10, 13, 17, 20, 23, 27, 30, 54, 57, 61, 64, 67, 81, 84, 94)
CONVENTION = (
    "Use the validated Wikisource page's prose, headings and folio; flatten presentation and "
    "whitespace. Keep numeric folios also when recorded in the ProofreadPage header; omit "
    "editorial categories and decorative rules. Preserve the published spelling and punctuation."
)
QUALITY = re.compile(r'<pagequality level="4" user="[^"]+"\s*/>')
PAGE = re.compile(r"<noinclude>(.*?)</noinclude>(.*?)<noinclude>(.*?)</noinclude>\s*", re.S)
FOLIO = re.compile(r"\{\{c\|(\d{1,3})\}\}")
UNSUPPORTED = re.compile(r"[{}<>]|\[\[|\]\]|(?m:^[ \t]*(?:----|==|[:;*#]))|"
                         r"\[(?:https?:)?//|__[A-Z_]+__")
RENDERER_VERSION = "pdftoppm version 26.07.0"
RENDER_OPTIONS = ("-singlefile", "-scale-to", "1700", "-png")


def plain_reference(wikitext):
    match = PAGE.fullmatch(wikitext)
    if not match or not QUALITY.search(match[1]):
        raise ValueError("Expected a complete level-4 ProofreadPage revision")
    header, body, footer = match.groups()
    folios = FOLIO.findall(header)
    header_remainder = QUALITY.sub("", FOLIO.sub("", header))
    header_remainder = re.sub(r"\[\[Category:[^]\n]+\]\]", "", header_remainder)
    if len(folios) > 1 or header_remainder.strip() or footer.strip():
        raise ValueError("Unsupported material outside the page body")
    body = re.sub(r"\{\{rh\|\|(\d{1,3})\|\}\}", r"\n\1\n", body)
    body = re.sub(r"\{\{x-larger\|([^{}|=]+)\}\}", r"\1", body)
    body = re.sub(r"\{\{c\|([^{}|=]+)\}\}", r"\n\1\n", body)
    body = re.sub(r"\{\{rule\|\d+(?:%|em)\}\}", "", body)
    body = re.sub(r'<br\s*/?>|<div style="text-align: center;">|</div>', "\n", body)
    body = re.sub(r"</?small>|'{2,3}", "", body)
    if UNSUPPORTED.search(body):
        raise ValueError("Unsupported markup in validated body")
    text = html.unescape(body)
    lines = [" ".join(line.split()) for line in text.splitlines()]
    result = "\n".join(folios + [line for line in lines if line])
    if len(result) < 400:
        raise ValueError("Expected a substantive prose leaf")
    return unicodedata.normalize("NFC", result)


def pinned_revisions(source):
    records = {}
    for filename, digest in REVISION_EXPORTS.items():
        path = source / filename
        if corpus.sha256(path) != digest:
            raise ValueError(f"{filename}: pinned revision export digest differs")
        for page in json.loads(path.read_bytes())["query"]["pages"]:
            title, leaf = page["title"].rsplit("/", 1)
            if title != f"Page:{FILE}" or int(leaf) in records:
                raise ValueError(f"Wrong or repeated Page: identity in {filename}")
            revision, = page["revisions"]
            records[int(leaf)] = revision, digest
    return records


def stage(source, output):
    scan = source / "scan.pdf"
    if corpus.sha256(scan) != SCAN_SHA:
        raise ValueError("Scan differs from pinned PDF")
    records = pinned_revisions(source)
    renderer = shutil.which("pdftoppm")
    if renderer is None:
        raise FileNotFoundError("pdftoppm is required to reconstruct the pinned draw")
    version = subprocess.run([renderer, "-v"], check=True, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.splitlines()
    if not version or version[0] != RENDERER_VERSION:
        raise ValueError(f"Reconstruction requires {RENDERER_VERSION}")
    fields = dict(
        stratum=STRATUM, source=SOURCE, collection="Ang pulahan, first edition, Cebu, 1919",
        item_url=SCAN_URL, work_id="openlibrary:OL16905622W", edition_id="openlibrary:OL25525249M",
        source_pdf_sha256=SCAN_SHA, renderer=RENDERER_VERSION, render_options=list(RENDER_OPTIONS),
        language="Cebuano", script="Latn", era="1919",
        kind="Printed novel on microfilm", iso_639_3="ceb", convention=CONVENTION,
        licence="Enarem, Ang pulahan, Falek, Cebu, 1919 (US public domain); Wikisource CC BY-SA 4.0.",
        licence_permits_images=False, publish_image=False, over_cap=False,
        contamination="Public scan and Wikisource text. See the pinned CHURRO-DS audit and slice record.",
    )
    staged = []
    with tempfile.TemporaryDirectory() as scratch:
        stem = Path(scratch) / "leaf"
        for leaf in LEAVES:
            revision, export_sha = records[leaf]
            try:
                reference = plain_reference(revision["slots"]["main"]["content"])
            except ValueError as error:
                raise ValueError(f"PDF leaf {leaf}: {error}") from error
            subprocess.run([renderer, "-f", str(leaf), "-l", str(leaf), *RENDER_OPTIONS, str(scan), str(stem)], check=True)
            image = stem.with_suffix(".png").read_bytes()
            page_fields = dict(source_page=leaf, wikisource_revid=revision["revid"],
                               wikisource_quality_level=4, reference_json_sha256=export_sha,
                               reference_url=f"https://wikisource.org/wiki/Special:PermanentLink/{revision['revid']}")
            staged.append(ext.StagedPage(f"ceb-{leaf:03d}", image, reference, fields=page_fields, suffix=".png"))
    output.mkdir(parents=True)
    return ext.stage_stratum(output, staged, fields=fields,
                             image_checks={"fmt": "PNG", "min_side": 700, "portrait": True})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    stage(**vars(parser.parse_args()))
