#!/usr/bin/env python3
"""Stage vertical Japanese print from the paired 1920 scan and validated revisions."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

from common import pdf_extract_jpegs
from extension_manifest import StagedPage, stage_stratum
from extract_wikisource import NOINCLUDE_RE, parse_proofread_wikitext

TITLE = "Sengo ōbei kenbunroku.pdf"
ITEM = "https://commons.wikimedia.org/wiki/File:Sengo_%C5%8Dbei_kenbunroku.pdf"
SCAN = "https://upload.wikimedia.org/wikipedia/commons/e/ef/Sengo_%C5%8Dbei_kenbunroku.pdf"
SCAN_SHA256 = "57f2c89ccf4254c7f40c6d4d3d39c19861f2a3d0e698c37ac41b5570fdf130c7"
QUALITY = re.compile(r'<pagequality\s+level="([34])"\s+user="([^"]+)"')
ALLOWED_PAGES = (*range(28, 58), *range(100, 130))


def reference(history: dict, page_number: int) -> tuple[int, int, str] | None:
    page, = history["query"]["pages"]
    if page["title"] != f"Page:{TITLE}/{page_number}":
        raise ValueError(f"unexpected page title for leaf {page_number}: {page['title']}")
    revisions = page["revisions"]
    latest = revisions[0]
    current = latest["slots"]["main"]["content"]
    validated = QUALITY.search(current)
    if validated is None or validated[1] != "4":
        return None

    independent_proofread = None
    for revision in revisions[1:]:
        marker = QUALITY.search(revision["slots"]["main"]["content"])
        if marker is not None and marker[1] == "3" and marker[2] != validated[2]:
            independent_proofread = revision["revid"]
            break
    if independent_proofread is None:
        return None

    # The edition sometimes corrects the printed book and records the original in a
    # comment. Prefer pages without such interventions so the truth is diplomatic.
    body = NOINCLUDE_RE.sub("", current)
    if "<!--" in body:
        return None
    body = re.sub(r"\[\[[^|\[\]]+\|([^\[\]]+)\]\]", r"\1", body)
    body = body.replace("{{nop}}", "")
    body = re.sub(r"\{\{(?:left|right)\|([^{}|]+)\|\d+em\}\}", r"\1", body)
    body = re.sub(r"\{\{Ruby\|([^{}|]+)\|[^{}|]+\}\}", r"\1", body)
    body = re.sub(r"\{\{傍点\|(?:style=[^|{}]+\|)?([^{}|]+)\}\}", r"\1", body)
    body = re.sub(r'<span id="[^"]+"></span>', "", body)
    _, text = parse_proofread_wikitext(body)
    if len("".join(text.split())) < 175 or re.search(r"[{}<>\[\]\ufffd]", text):
        return None
    return latest["revid"], independent_proofread, text


def stage(pdf: Path, histories: Path, out: Path, stratum: str) -> None:
    if sha256(pdf.read_bytes()).hexdigest() != SCAN_SHA256:
        raise ValueError("expected the pinned Wikimedia Commons PDF")

    pages = []
    for number in ALLOWED_PAGES:
        path = histories / f"rev-{number:03}.json"
        result = reference(json.loads(path.read_text(encoding="utf-8")), number)
        if result is None:
            continue
        revision, proofread_revision, text = result
        image, = pdf_extract_jpegs(pdf, number)
        pages.append(StagedPage(
            f"leaf-{number:03}", image, text,
            {
                "source_page": number,
                "reference_url": f"https://ja.wikisource.org/wiki/Special:PermanentLink/{revision}",
                "proofread_revision": proofread_revision,
            },
        ))

    stage_stratum(
        out,
        pages,
        fields={
            "stratum": stratum,
            "source": "ndl-konoe-sengo-obei-1920",
            "collection": "Fumimaro Konoe, Sengo ōbei kenbunroku (1920)",
            "language": "Japanese",
            "script": "Jpan",
            "era": "1920",
            "document_date": "1920",
            "kind": "Vertical Japanese print (Taishō-era travel and political reportage)",
            "item_url": ITEM,
            "image_url": SCAN,
            "source_archive_sha256": SCAN_SHA256,
            "licence": "NDL scan marked public domain on Wikimedia Commons. Wikisource contributors, CC BY-SA.",
            "licence_permits_images": True,
            "convention": (
                "Read the vertical body text right to left, retaining historical glyphs and punctuation. "
                "Omit running headers, folios, ruby and emphasis marks. Use only validated Wikisource "
                "body pages without annotated editorial corrections."
            ),
            "contamination": "Public book and validated Wikisource edition; see the pinned CHURRO-DS audit.",
            "track": "breadth",
        },
        image_checks={"portrait": True, "min_side": 1000},
        min_pages=10,
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--histories", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.pdf, args.histories, args.out, args.stratum)


if __name__ == "__main__":
    main()
