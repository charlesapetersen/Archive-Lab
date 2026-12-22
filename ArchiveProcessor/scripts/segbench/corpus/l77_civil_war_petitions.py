#!/usr/bin/env python3
"""Stage the reviewed Civil War Petitions photographs and original-edition text."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

import extension_manifest as extension

STRATUM = "L77"
SOURCE = "civil-war-petitions"
EDITION = "https://www.civilwarpetitions.ac.uk/"
PICKS = (
    "136", "245", "020", "139", "211", "242", "151", "002", "028", "137",
    "110", "099", "064", "160", "097", "145", "172", "089", "149", "215",
)
FIELDS = {
    "source": SOURCE,
    "collection": "Civil War Petitions scholarly edition",
    "edition_url": EDITION,
    "stratum": STRATUM,
    "language": "English",
    "script": "Latn",
    "era": "1646–1674",
    "kind": "Early modern English handwritten petitions",
    "licence": "Holding-archive photographs under the publisher's CC BY-NC notice and "
               "archive consent conditions. Private research pack.",
    "convention": "Use the published Original text in paragraph order. Preserve surface spelling "
                  "and punctuation. Omit explicitly bracketed interior alphabetic expansions. "
                  "Normalize prose whitespace and Unicode NFC.",
    "contamination": "Publisher edition online since 2018. Independent reprint screens, pinned "
                     "CHURRO-DS and both live benchmark inventories cleared for this exact draw. "
                     "General model training exposure is unknown. Hold Egerton, English Elder, "
                     "TCD 17th Century English and Text Titan pending source-disjoint training evidence.",
    "gt_origin": "external-human-verified",
    "track": "depth",
}


def read_reference(html):
    """Extract the one published original transcript and its corresponding scan URL."""
    page = BeautifulSoup(html, "html.parser")
    images = page.select(".document__image img[data-original]")
    transcripts = page.select(".document__transcript.js--original")
    if len(images) != 1 or len(transcripts) != 1:
        raise ValueError("Expected one archive photograph and one original transcript")
    transcript = transcripts[0]
    if transcript.select_one("s, strike, del, ins, table, img"):
        raise ValueError("Unsupported original-transcript markup")
    if any(part.name not in ("p", "div", "hr") for part in transcript.find_all(recursive=False)):
        raise ValueError("Unexpected original-transcript structure")
    for br in transcript.select("br"):
        br.replace_with(" ")
    text = " ".join(" ".join(block.get_text().split()) for block in transcript.find_all("p", recursive=False))
    if re.search(r"[{}<>…]|\.\.\.|\b(illegible|damaged|blank|torn|margin|crossed out)\b", text, re.I):
        raise ValueError("Ambiguous original-transcript annotation")
    if re.search(r"(?<![A-Za-z])\[", text):
        raise ValueError("Standalone editorial insertion")
    text = re.sub(r"\[[A-Za-z]{1,12}\]", "", text)
    if re.search(r"[\[\]\ufffd]", text) or len(text.split()) < 40:
        raise ValueError("Unresolved editorial marks or short original transcript")
    return text, images[0]["data-original"]


def stage(pack, output, *, verify=True):
    originals = json.loads((pack / "publisher-records.json").read_text(encoding="utf-8"))
    images = pack / "pages" if (pack / "pages").is_dir() else pack
    pages = []
    for index in PICKS:
        record = originals[index]
        url = record["url"]
        if not url.startswith(EDITION + "petition/"):
            raise ValueError(f"Unexpected petition URL for {index}")
        page_id = sha256(url.encode()).hexdigest()[:16]
        html = (pack / "original-html" / f"{index}.html").read_bytes()
        if sha256(html).hexdigest() != record["entry_sha256"]:
            raise ValueError(f"Publisher HTML digest differs for {index}")
        truth, image_url = read_reference(html)
        if image_url != record["image_url"]:
            raise ValueError(f"Published scan URL differs for {index}")
        image = (images / f"{SOURCE}__{page_id}.jpg").read_bytes()
        if sha256(image).hexdigest() != record["image_sha256"]:
            raise ValueError(f"Archive photograph digest differs for {index}")
        pages.append(extension.StagedPage(page_id, image, truth, {
            "item_url": url,
            "reference_url": url,
            "source_scan_url": image_url,
            "source_scan_id": Path(urlsplit(image_url).path).name,
            "source_image_sha256": record["image_sha256"],
            "reference_source_sha256": record["entry_sha256"],
            "source_date": record["date"],
            "source_archive": record["archive"],
            "source_shelfmark": record["shelfmark"],
        }))
    return extension.stage_stratum(
        output, pages, fields=FIELDS, image_checks={"fmt": "JPEG", "min_side": 960}, verify=verify,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path, help="Private retained publisher and image pack")
    parser.add_argument("output", type=Path, help="Where to stage the verified draw")
    parser.add_argument("--draft", action="store_true", help="Stage privately before registering the draw pin")
    args = parser.parse_args()
    stage(args.pack, args.output, verify=not args.draft)


if __name__ == "__main__":
    main()
