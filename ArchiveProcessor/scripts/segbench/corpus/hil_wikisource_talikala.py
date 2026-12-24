#!/usr/bin/env python3
"""Stage the 27 validated pages of the play "Talikala" (Iloilo, 1916) from Wikisource (Tier 1).

Fixed, non-text selection: every page of the index (all are ProofreadPage level 4, Validated).
Images are rendered 1920 px wide from the pinned University of Michigan microfilm PDF.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

import common as C  # noqa: F401  (path setup shared by the stratum scripts)
import extension_manifest as E

STRATUM = "N231"
SOURCE = "mul-wikisource-talikala-1916"
INDEX = "!Talikala! (microform) - drama sa duha ka bahin (IA aps8632.0001.001.umich.edu).pdf"
TEXT_SHA256 = "6a248a57be2e06e7fc8963022c27f351ceedbb3190a55372d0fa4b7bb84da36e"
PDF_SHA256 = "9aa9cd9b5a9e2a646f86b3638be2d59a00085e14044784b33eadf2e2cef804b6"

# Templates whose visible content is their positional argument(s).
WRAPPERS = {"c", "larger", "x-larger", "xx-larger", "xxx-larger", "xxxx-larger", "outdent",
            "block center", "block right", "right", "border", "ppoem"}
DROPPED = {"rule", "custom rule"}  # drawn rules
TEMPLATE = re.compile(r"\{\{([^{}|]*)((?:\|[^{}]*)?)\}\}")


def expand(match: re.Match) -> str:
    name = match.group(1).strip().lower()
    if name in DROPPED:
        return ""
    if name == "gap":
        return " "
    if name not in WRAPPERS:
        raise ValueError(f"unknown template: {name}")
    args = match.group(2).split("|")[1:]
    return "|".join(a for a in args if not re.match(r"\s*(position|compact)=", a))


def validated_body(wikitext: str) -> str:
    if not re.search(r'<pagequality\s+level="4"', wikitext):
        raise ValueError("page is not validated")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = text.replace("'''", "").replace("''", "")
    previous = None
    while text != previous:
        previous = text
        text = TEMPLATE.sub(expand, text)
    text = re.sub(r"<br\s*/?>\n?", "\n", text)
    text = re.sub(r"</?(?:div|big|small)\b[^<>]*>", "", text)
    text = re.sub(r"^[ \t]*:+", "", text, flags=re.M)  # wiki indentation
    # "=" alone is the print's own speaker dash; only a wiki heading is markup.
    bad = re.search(r".{0,80}([<>{}|_]|\[\[|\]\]|(?m:^==.*==$)).{0,80}", text, re.S)
    if bad:
        raise ValueError(f"leftover markup: {bad.group(0)!r}")
    lines = [re.sub(r"[ \t ]+", " ", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if not re.fullmatch(r"o{10,}", line)]  # ornamental title-page border
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return unicodedata.normalize("NFC", text)


def pinned(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{path.name} does not match its pinned SHA-256")
    return data


def render(pdf: Path, number: int, work: Path) -> bytes:
    subprocess.run(["pdftoppm", "-f", str(number), "-l", str(number), "-singlefile", "-gray", "-png",
                    "-scale-to-x", "1920", "-scale-to-y", "-1", str(pdf), str(work / "page")], check=True)
    out = io.BytesIO()
    with Image.open(work / "page.png") as scan:
        scan.convert("RGB").save(out, "JPEG", quality=95)
    return out.getvalue()


def stage(fetched: Path, out_dir: Path) -> None:
    pinned(fetched / "talikala.pdf", PDF_SHA256)
    dump = json.loads(pinned(fetched / "talikala-revs.json", TEXT_SHA256))
    revisions = {int(p["title"].rsplit("/", 1)[1]): p["revisions"][0] for p in dump["query"]["pages"]}
    if sorted(revisions) != list(range(1, 28)):
        raise ValueError("expected pages 1-27")
    pages = []
    with tempfile.TemporaryDirectory() as tmp:
        for number in sorted(revisions):
            rev = revisions[number]
            pages.append(E.StagedPage(
                f"p{number:02d}", render(fetched / "talikala.pdf", number, Path(tmp)),
                validated_body(rev["slots"]["main"]["content"]), {
                    "source_page": number,
                    "source_reference": f"Page:{INDEX}/{number}@{rev['revid']}",
                    "reference_url": f"https://wikisource.org/wiki/Special:PermanentLink/{rev['revid']}",
                    "proofread_level": 4,
                }))
    E.stage_stratum(out_dir, pages, fields=dict(
        stratum=STRATUM, track="breadth", source=SOURCE, iso_639_3="hil", language="Hiligaynon", script="Latn",
        era="1916", kind="early 20th-century Hiligaynon printed play (microfilm)",
        document_date="1916", document_type="printed stage play",
        publication_city="Mandurriao, Iloilo", publication_country="Philippines",
        collection="University of Michigan, The United States and its Territories, 1870-1925 "
                   "(APS8632.0001.001), microfilm",
        item_url="https://archive.org/details/aps8632.0001.001.umich.edu",
        licence="Work: published 1916, public domain in the United States. Transcription: Wikisource, CC BY-SA 4.0.",
        licence_permits_images=True,
        convention="Original spelling and diacritics as transcribed. Running page numbers, drawn rules and the "
                   "ornamental title-page border excluded; italics and bold dropped. Printed line breaks mostly "
                   "kept as transcribed, not guaranteed diplomatic. NFC.",
        contamination="Public Wikisource text of an obscure work; a general model may have seen it.",
        truth_tier="external-human-verified",
    ))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fetched", type=Path, help="dir with talikala.pdf and talikala-revs.json")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.fetched, args.out_dir)


if __name__ == "__main__":
    main()
