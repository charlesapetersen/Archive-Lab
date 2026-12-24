#!/usr/bin/env python3
"""Stage validated pages of the manuscript Kitabcheh-ye Qanun-e Nezamiyeh (Tehran, 1282 AH).

Truth is Persian Wikisource ProofreadPage wikitext at quality level 4 (two contributors),
extracted deterministically from pinned revisions. Selection never looks at any OCR: every
level-4 page without a table, footnote, link, or editorial illegible/sic mark is taken.

`meta_dir` holds `fa-pinned.json` (pinned revision histories) and `nezam.pdf`, the Wikimedia
Commons scan; page images are its embedded JPEG streams, copied without re-encoding.
"""
import argparse
import hashlib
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

STRATUM = "N201"
SOURCE = "fa-wikisource-nezamiyeh-manuscript-1865"
INDEX = "کتابچه قانون نظامیه.pdf"
PDF_SHA1 = "3b1e43868895577562f3c0fbc5703480045cc979"
WORK = "Kitabcheh-ye Qanun-e Nezamiyeh (military code), manuscript, Tehran, 1282 AH"
LICENCE = (
    "Page scans: marked public domain on Wikimedia Commons (manuscript of 1865; Majlis Library "
    "copy). Transcriptions: Persian Wikisource (fa.wikisource.org), CC BY-SA 4.0."
)
CONVENTION = (
    "Single page of a Persian nastaliq manuscript. Text inside the ruled frame only, line by line; "
    "folio numbers and catchwords excluded; overlining is not marked. Original spelling kept "
    "(including kaf written for gaf). Pages with tables, footnotes or illegible marks excluded. NFC."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Public-domain manuscript scan on Wikimedia Commons with "
    "pinned Persian Wikisource revisions, both public. Images stay outside the published repo "
    "(publish_image: false)."
)
SHOWN = {"و", "روخط"}
HIDDEN = {"فمخ", "ته"}


def _expand(match: re.Match[str]) -> str:
    name, _, arg = match.group(1).partition("|")
    if name.strip() in HIDDEN:
        return ""
    if name.strip() in SHOWN and arg and "|" not in arg:
        return arg
    raise ValueError(f"unreviewed template {name!r}")


def validated_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) != "4":
        raise ValueError("not validated (level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<section\s+(?:begin|end)=[^>]*/>", "", text)
    if "{|" in text or "<ref" in text or "[[" in text:
        raise ValueError("table, footnote or link on page")
    if "ناخوانا" in text or "کذا" in text:
        raise ValueError("editorial illegible or sic mark")
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    text = text.replace("'''", "").replace("''", "")
    if re.search(r"[<>{}\[\]|=]", text):
        raise ValueError("leftover markup")
    text = unicodedata.normalize("NFC", text)
    text = "\n".join(re.sub(r" {2,}", " ", line.strip()) for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def proofreaders(revisions: list[dict]) -> list[str]:
    """Humans who raised the page to level 3 or 4; revisions are oldest first."""
    users, previous = [], None
    for rev in revisions:
        found = re.search(r'<pagequality\s+level="(\d+)"', rev["content"])
        level = found.group(1) if found else None
        if level in ("3", "4") and level != previous:
            users.append(rev["user"])
        previous = level
    if previous != "4" or len(set(users)) < 2 or any(u.lower().endswith("bot") for u in users):
        raise ValueError(f"no two-contributor validation history: {users}")
    return users


def stage(meta_dir: Path, out_dir: Path) -> None:
    pinned = meta_dir / "fa-pinned.json"
    book = json.loads(pinned.read_text(encoding="utf-8"))
    pdf = meta_dir / "nezam.pdf"
    if hashlib.sha1(pdf.read_bytes()).hexdigest() != PDF_SHA1:
        raise ValueError("scan does not match the pinned Commons file")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for page in sorted(map(int, book["pages"])):
        revisions = book["pages"][str(page)]
        try:
            truth = validated_body(revisions[-1]["content"])
            proofreaders(revisions)
        except ValueError as err:
            print(f"skip {page}: {err}")
            continue
        revid = revisions[-1]["revid"]
        pid = f"nezam-{page:04d}"
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["pdfimages", "-f", str(page), "-l", str(page), "-j", str(pdf), f"{tmp}/p"], check=True)
            extracted = list(Path(tmp).iterdir())
            if len(extracted) != 1 or extracted[0].suffix != ".jpg":
                raise ValueError(f"{pid}: expected one embedded JPEG, found {extracted}")
            shutil.copy2(extracted[0], image)
        with Image.open(image) as im:
            width, height = im.size
            im.load()
        text.write_bytes((truth + "\n").encode("utf-8"))
        rows.append({
            "stratum": STRATUM, "track": "breadth", "source": SOURCE, "page_id": pid,
            "source_page": page,
            "source_reference": f"برگه:{INDEX}/{page}@{revid}",
            "source_metadata_sha256": corpus.sha256(pinned), "collection": WORK,
            "language": "Persian", "script": "Arab", "era": "1865 (Qajar)",
            "document_date": "1282 AH (1865)", "document_type": "manuscript administrative code",
            "publication_city": "Tehran", "publication_country": "Iran",
            "kind": "Qajar Persian nastaliq manuscript, military code (1865)",
            "item_url": "https://fa.wikisource.org/wiki/" + urllib.parse.quote(f"فهرست:{INDEX}"),
            "image_url": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(f"File:{INDEX}") + f"?page={page}",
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
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir)


if __name__ == "__main__":
    main()
