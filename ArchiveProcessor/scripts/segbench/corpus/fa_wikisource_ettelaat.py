#!/usr/bin/env python3
"""Stage proofread pages of the Tehran daily Ettelaat (1926) from Persian Wikisource.

Truth is the rendered HTML of pinned ProofreadPage revisions at quality level 3 or 4,
extracted deterministically. Selection never looks at any OCR: every listed page of the
1926 issues at level 3 or above is taken.

`meta_dir` holds `meta2/rev-<issue>-<page>.json` (revision histories), `html/<issue>-<page>.json`
(`action=parse&oldid=` of the latest revision) and `pdf/Ettelaat<issue>.pdf` (Commons scans).
`--partial` stages only the pages whose scan is present, for testing.
"""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unicodedata
import urllib.parse

from PIL import Image

import common as corpus

SOURCE = "fa-wikisource-ettelaat-newspaper-1926"
WORK = "Ettelaat (daily newspaper), Tehran, August 1926"
PAGES = [(issue, page) for issue in
         ("13050419", "13050519", "13050520", "13050523", "13050524", "13050525", "13050526")
         for page in (1, 2)] + [("13050527", 1)]
LICENCE = (
    "Page scans: marked public domain on Wikimedia Commons (newspaper of 1926). "
    "Transcriptions: Persian Wikisource (fa.wikisource.org), CC BY-SA 4.0."
)
CONVENTION = (
    "Whole multi-column Persian newspaper page, in the transcriber's reading order; running "
    "head included, table cells separated by spaces. Words the transcriber marked illegible "
    "are omitted. Ornaments and picture content excluded. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain newspaper scan on Wikimedia Commons with "
    "pinned Persian Wikisource revisions, both public. Images stay outside the published repo "
    "(publish_image: false)."
)
ILLEGIBLE = "(متن ناخوانا)"
BREAKS = {"br", "p", "div", "tr", "table", "li", "hr"}


class _Text(HTMLParser):
    """Visible text of a rendered page, without the quality banner or illegible marks."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip: list[str] = []

    def handle_starttag(self, tag, attrs):
        classes = (dict(attrs).get("class") or "").split()
        if self.skip:
            if tag == self.skip[0]:
                self.skip.append(tag)
        elif tag == "style" or "prp-page-qualityheader" in classes:
            self.skip.append(tag)
        elif tag in BREAKS:
            self.parts.append("\n")
        elif tag == "td":
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[0]:
                self.skip.pop()
        elif tag in BREAKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data.replace("\n", " "))


def page_text(html: str) -> str:
    parser = _Text()
    parser.feed(html)
    parser.close()
    text = "".join(parser.parts).replace(ILLEGIBLE, "").replace("🟌", "")
    if re.search(r"<|\{\{|\}\}|\[\[|\]\]|ناخوانا", text):
        raise ValueError("leftover markup or editorial mark")
    text = unicodedata.normalize("NFC", text)
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def proofread_by(revisions: list[dict]) -> tuple[str, str]:
    """Level of the latest revision and the human who first raised the page to it."""
    users, previous = {}, None
    for rev in revisions:
        found = re.search(r'<pagequality\s+level="(\d+)"', rev["slots"]["main"]["content"])
        previous = found.group(1) if found else None
        users.setdefault(previous, rev["user"])
    if previous not in ("3", "4") or users[previous].lower().endswith("bot"):
        raise ValueError(f"not proofread by a person: level {previous}")
    return previous, users[previous]


def stage(meta_dir: Path, out_dir: Path, stratum: str, partial: bool) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for issue, page in PAGES:
        pdf = meta_dir / "pdf" / f"Ettelaat{issue}.pdf"
        if partial and not pdf.exists():
            continue
        pinned = meta_dir / "meta2" / f"rev-{issue}-{page}.json"
        revisions = json.loads(pinned.read_text(encoding="utf-8"))["query"]["pages"][0]["revisions"]
        parsed = json.loads((meta_dir / "html" / f"{issue}-{page}.json").read_text(encoding="utf-8"))["parse"]
        revid = revisions[-1]["revid"]
        if parsed["revid"] != revid:
            raise ValueError(f"{issue}-{page}: rendered revision differs from pinned history")
        level, _ = proofread_by(revisions)
        truth = page_text(parsed["text"])
        pid = f"ettelaat-{issue}-{page}"
        image = pages_dir / f"{SOURCE}__{pid}.png"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["pdfimages", "-f", str(page), "-l", str(page), "-png", str(pdf), f"{tmp}/p"], check=True)
            extracted = list(Path(tmp).iterdir())
            if len(extracted) != 1:
                raise ValueError(f"{pid}: expected one embedded image, found {extracted}")
            shutil.copy2(extracted[0], image)
        with Image.open(image) as im:
            width, height = im.size
            im.load()
        text.write_bytes((truth + "\n").encode("utf-8"))
        index = f"Ettelaat{issue}.pdf"
        rows.append({
            "stratum": stratum, "track": "breadth", "source": SOURCE, "page_id": pid,
            "source_page": page,
            "source_reference": f"برگه:{index}/{page}@{revid} (level {level})",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": WORK,
            "language": "Persian", "script": "Arab", "era": "1926",
            "document_date": f"{issue[:4]} SH (1926)", "document_type": "newspaper page",
            "publication_city": "Tehran", "publication_country": "Iran",
            "kind": "Persian multi-column daily newspaper (1926)",
            "item_url": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(f"File:{index}"),
            "image_url": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(f"File:{index}") + f"?page={page}",
            "reference_url": f"https://fa.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "licence": LICENCE, "licence_permits_images": True, "publish_image": False,
            "convention": CONVENTION, "contamination": CONTAMINATION,
            "width": width, "height": height,
            "truth_lines": len(truth.splitlines()), "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image), "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("meta_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--stratum", required=True)
    ap.add_argument("--partial", action="store_true")
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir, args.stratum, args.partial)


if __name__ == "__main__":
    main()
