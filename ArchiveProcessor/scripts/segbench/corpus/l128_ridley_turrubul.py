#!/usr/bin/env python3
"""Stage Ridley's 1875 Turrubul section from State Library of NSW scans and volunteer keying."""

import argparse
import html
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image

from common import write_jsonl
from l99_rarotonga_jps_iro import sha256_bytes, sha256_file

STRATUM = "L128"
SOURCE = "ridley-turrubul-1875"
CAPTURES = {
    89: "20250425092928", 90: "20250421205642", 91: "20250421210311", 92: "20250421210929",
    93: "20250421211439", 94: "20250421212150", 95: "20250425091420", 96: "20250421212945",
    97: "20250421213409", 98: "20250421213800", 99: "20250425093247", 100: "20250425085253",
}
PINS = {
    89: (
        "dab5710c51d3646c847d8b8c4fb9ffbf44ebaabfbd1429e6ee201130fe0dc81e",
        "de1bc5dbed5796e63479479a3ad7a7a1d574accb76481157fdc15336a3871e86",
    ),
    90: (
        "1143688b4c00e82d8ca60ca70d0fea10cc2fe1b31fac866fce5222d43e25c134",
        "e6e0cc598568dfb2b2f5074aa4b4cc10426dbf39dfabe3a919e3c76884090b9e",
    ),
    91: (
        "947782e62861b3b6d692db8df3881c94c7d99a12673a93d855037cd5a2f5eca4",
        "048b0a863135da9f52e3209717e464c9555b7e6ceece55ef92c3bf14497fd7b7",
    ),
    92: (
        "89b1070cc77e5f7316256a3b6a2aee9c242ddeba6c854b8a81cf7b13c1489560",
        "d50f55be9bd60bd40feb7a595d08a05bdabd0355b6e0aab7924b0c343e617dd4",
    ),
    93: (
        "abc3d89ad1be71216f0506bf9d1d0d91e6800ad97dcc02996894bc34af2369f3",
        "c1b1f147111fbef68c448bda144892d0b3c2e06f458a902bf701ba627d0dee2d",
    ),
    94: (
        "fbf3307b18143470eafd44bc467d83c14789b8fcbb4d397df4ba5d4a6cb7b5d3",
        "c153730d9b67e98c6a47689e03c4b51e75617a520d00888dc922ba445ea4b417",
    ),
    95: (
        "5a411b82abfdd8531c42f31f75a740d16855d46a6b5b7820adbfcfb977f9be1b",
        "d3c12762ea22df0ccba2af8fdf1af33ba1d407c3438b380508106e2ae0680403",
    ),
    96: (
        "d456467f59ddd5e61dfb9fb00a3a32b2e6a0a6ebf628d33ad9e9478b167b14fe",
        "3025eeaff118be66fa785293f3d2cb79eff7eefaf3bb01e70baf4d53631aa1ff",
    ),
    97: (
        "362aa6d6e605f1db9f403c4239265ab2ce18cccc1af2388b1d766d11f11f6093",
        "02355fb827936de98e0c2d6f8e8f3263cede2b836f5925f30891fb0189457415",
    ),
    98: (
        "33b18e549fe78851d41b56bf9662eb4948edce618c7d5d9154d39e647e0d8a00",
        "44867cee9a0e02fa7d9c1b4a098471bcf77808d1d92a7f2ba2baaac7511f685a",
    ),
    99: (
        "a0574672f1446ff72db2cc785a79777e4fac3794e1f28d5293c21243edf4e0b8",
        "ad8e51fef3bb773ac178c3c61b4ebe2a438f685962792b2cc1f3502d1df23b1d",
    ),
    100: (
        "b30654f6fdfb1af210c197b662fd006a4f4ff0ac333927f26d7184e2c6d5253e",
        "4d2e4302bd29031f1a6e4b6fb6c3f4c789a790e1bbbf185e700a687f92e82eb8",
    ),
}
PAGE_URL = ("https://transcripts.sl.nsw.gov.au/page/item-02-kamilaroi-and-other-australian-languages-"
            "rev-william-ridley-2nd-ed-sydney-1875-page-{}")
IMAGE_URL = ("https://prod--slnsw-transcription-tool.s3.ap-southeast-2.amazonaws.com/s3fs-public/"
             "files/transcript_image/a8038{:03d}h_0.jpg")
HOLDING = "https://archival.sl.nsw.gov.au/Details/archive/110368574"
BODY = re.compile(
    r'field-name-body field-type-text-with-summary.*?<div class="field-item even">(.*?)</div></div></div>', re.S)


def reference(markup: str, portal_page: int) -> str:
    """Keyed body as published: tags removed, portal page marker and blank lines dropped."""
    bodies = BODY.findall(markup)
    if len(bodies) != 1:
        raise ValueError(f"Expected one transcription body for portal page {portal_page}")
    body = re.sub(r"\r?\n", " ", bodies[0])
    body = re.sub(r"<br\s*/?>|</p>", "\n", body)
    body = html.unescape(re.sub(r"<[^>]+>", "", body)).replace("​", "")
    lines = [" ".join(line.split()) for line in body.split("\n") if line.strip()]
    if not lines or lines[0] != f"[Page {portal_page}]":
        raise ValueError(f"Missing portal page marker {portal_page}")
    text = unicodedata.normalize("NFC", "\n".join(lines[1:]))
    if not text:
        raise ValueError(f"No keyed text for portal page {portal_page}")
    return text


def stage(inputs: Path, output: Path) -> None:
    pages = output / "pages"
    pages.mkdir(parents=True)
    rows = []
    for portal_page, (html_pin, image_pin) in PINS.items():
        source_html = inputs / f"p{portal_page:03d}.html"
        scan_path = inputs / f"a8038{portal_page:03d}h.jpg"
        for path, expected in ((source_html, html_pin), (scan_path, image_pin)):
            if sha256_file(path) != expected:
                raise ValueError(f"{path.name} differs from the pinned State Library capture")
        printed = portal_page - 12
        text = reference(source_html.read_text("utf-8"), portal_page)
        page_id = f"p{printed}"
        image = pages / f"{SOURCE}__{page_id}.jpg"
        shutil.copyfile(scan_path, image)
        with Image.open(image) as scan:
            width, height = scan.size
            scan.verify()
        truth = (text + "\n").encode("utf-8")
        image.with_suffix(".txt").write_bytes(truth)
        url = PAGE_URL.format(portal_page)
        rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "source_page": printed,
            "source_metadata_sha256": html_pin,
            "collection": "William Ridley, Kamilaroi, and other Australian Languages, 2nd ed., Sydney, 1875",
            "language": "Turrubul / English",
            "script": "Latn",
            "era": "1875",
            "kind": "Printed grammar, vocabulary, names and dialogue",
            "item_url": HOLDING,
            "image_url": IMAGE_URL.format(portal_page),
            "reference_url": f"https://web.archive.org/web/{CAPTURES[portal_page]}id_/{url}",
            "licence": ("1875 print, public domain by age. State Library of NSW scans and volunteer "
                        "transcription; portal reuse terms not reviewed. Private benchmark use."),
            "licence_permits_images": False,
            "publish_image": False,
            "convention": (
                "Single volunteer keying as published, with whitespace and Unicode NFC normalization and "
                "zero-width spaces removed. Running heads and folios appear where keyed. Braced vocabulary "
                "layouts are linearised with leader dots that may differ from the print."
            ),
            "contamination": "Public scans, transcription pages and derived wordlists. Possible exposure in web crawls.",
            "width": width,
            "height": height,
            "image_sha256": image_pin,
            "truth_sha256": sha256_bytes(truth),
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
        })
    write_jsonl(output / "source-pairs.jsonl", rows)
    print(len(rows), "pages,", sum(row["truth_chars"] for row in rows), "characters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path,
                        help="Flat directory of the pinned p089-p100 .html captures and a8038*h.jpg scans")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    stage(args.inputs, args.out)
