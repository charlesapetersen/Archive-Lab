#!/usr/bin/env python3
"""Stage the 10 validated pages of the manuscript "Sekreta rozne" from Polish Wikisource (Tier 1).

Fixed, non-text selection: every page of the index (all are ProofreadPage level 4, Validated).
Images are Wikimedia Commons' standard 1920 px-wide PNG renditions of the originals,
re-encoded as quality-95 JPEG.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image

import common as C  # noqa: F401  (path setup shared by the stratum scripts)
import extension_manifest as E

STRATUM = "N227"
SOURCE = "pl-wikisource-sekreta-rozne"
INDEX = "Sekreta różne"
TEXT_SHA256 = "124c93ab5071328c36614669d329877a31f9e6e449a46d6046d44f357337e3ca"
REVISIONS = {1: 4061058, 2: 4086234, 3: 4086235, 4: 4086236, 5: 4086237,
             6: 4060935, 7: 4086239, 8: 4086240, 9: 4086244, 10: 4086246}
IMAGE_SHA256 = {
    1: "04a147ec229f79580fb872988b9282f206f8611927f453b8cdea6017d64151e8",
    2: "c17e86f2513dd38c7a8917ed68292c0ff8887c19eec79dd4f7af12ce570f939b",
    3: "b5bb102410b54dd2a324f80d42e924b4351fbb975b50f3903856d7871de1ab71",
    4: "efd4773d607786b95e549bc730e18056f3983c972a999270baa3c1c4af74bcb1",
    5: "2aecd4bf1267ca21a42453bd36c523b1249355f0878811aa894d4e2745f0cd61",
    6: "44be670b3f31343d890edcc169542d9429f368d6b6111c012fcef397bc0fdf48",
    7: "e512caca22d7137390703d72d3872a5bc80803af467fc324a5c7df4d37bf8d26",
    8: "e2953893cb34ec2aaf6a4ee63197ab0412cd385b4fda5d82a4e980033a76109e",
    9: "da950aaf27ac7a42d2cfba6d3d6b1c4d7c314065d44fdec03dd18d9322daf8cc",
    10: "bda2adc14815640dc12a2de551d06f25c4b59e23742925a967f7ac1ac6e8e9fd",
}


def validated_body(wikitext: str) -> str:
    if not re.search(r'<pagequality\s+level="4"', wikitext):
        raise ValueError("page is not validated")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<section[^>]*/>", "", text)
    text = text.replace("''", "").replace("&nbsp;", " ")
    # The running head, transcribed on page 1 only.
    text = re.sub(r"\{\{C\|\{\{f\*\|I\.M\.I\.\|u\}\}\{\{pw\|[^{}]*\}\}\}\}", "", text)
    # Archival folio number (a later pencil foliation), set off in a floating table.
    text = re.sub(r"\{\|align=right\n.*?\n\|\}", "", text, flags=re.S)
    text = text.replace("{{f*|__________}}", "")  # a ruled line
    # Innermost templates first, so nested ones resolve.
    rules = (
        (r"\{\{tab\}\}", ""),
        (r"\{\{Separator linia\}\}", ""),
        (r"\{\{---\|[^{}]*\}\}", ""),
        (r"\{\{pw\|[^{}]*\}\}", ""),  # transcribers' footnotes
        (r"\{\{f\*\|(?:(?:kol|w)=[^|{}]*\|)*([^{}|]*)(?:\|u)?\}\}", r"\1"),
        (r"\{\{korekta\|([^{}|]*)\|[^{}|]*\}\}", r"\1"),  # keep what the manuscript says
        (r"\{\{tns\|([^{}|]*)\|[^{}]*\}\}", r"\1"),  # page-view form of a page/transclusion pair
        (r"\{\{C\|(?:(?:w|przed)=[^|{}]*\|)*([^{}|]*)\}\}", r"\1"),
        (r"\{\{Wcięcie wiszące\|3\|em\|([^{}|]*)\}\}", r"\1"),
    )
    previous = None
    while text != previous:
        previous = text
        for pattern, repl in rules:
            text = re.sub(pattern, repl, text)
    text = re.sub(r"\[\[[^\[\]|]*\|([^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*)\]\]", r"\1", text)
    text = re.sub(r"<br\s*/?>\n?", "\n", text)
    text = re.sub(r"^-{4,}$", "", text, flags=re.M)
    if re.search(r"[<>{}|_]|\[\[|\]\]|=", text):
        bad = re.search(r".{0,80}([<>{}|_=]|\[\[|\]\]).{0,80}", text, re.S)
        raise ValueError(f"leftover markup: {bad.group(0)!r}")
    lines = [re.sub(r"[ \t ]+", " ", line).strip() for line in text.splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return unicodedata.normalize("NFC", text)


def as_jpeg(png: bytes) -> bytes:
    out = io.BytesIO()
    with Image.open(io.BytesIO(png)) as scan:
        scan.convert("RGB").save(out, "JPEG", quality=95)
    return out.getvalue()


def stage(fetched: Path, out_dir: Path) -> None:
    dump = fetched / "revisions.json"
    if hashlib.sha256(dump.read_bytes()).hexdigest() != TEXT_SHA256:
        raise ValueError("revisions.json does not match its pinned SHA-256")
    revisions = {int(re.search(r"(\d+)\.png$", p["title"]).group(1)): p["revisions"][0]
                 for p in json.loads(dump.read_text(encoding="utf-8"))["query"]["pages"]}
    pages = []
    for number, revid in REVISIONS.items():
        rev = revisions[number]
        if rev["revid"] != revid:
            raise ValueError(f"page {number}: revision {rev['revid']}, pinned {revid}")
        image = (fetched / "w1920" / f"p{number:02d}.png").read_bytes()
        if hashlib.sha256(image).hexdigest() != IMAGE_SHA256[number]:
            raise ValueError(f"page {number}: image does not match its pinned SHA-256")
        pages.append(E.StagedPage(f"p{number:02d}", as_jpeg(image), validated_body(rev["slots"]["main"]["content"]), {
            "source_page": number,
            "source_reference": f"{INDEX}/{number:02d}@{revid}",
            "reference_url": f"https://pl.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "proofread_level": 4,
        }))
    E.stage_stratum(out_dir, pages, fields=dict(
        stratum=STRATUM, track="breadth", source=SOURCE, iso_639_3="pol", language="Polish", script="Latn",
        era="18th c. (index gives 1752)",
        kind="18th-century Polish handwritten household and remedy book",
        document_date="1752", document_type="manuscript book of household secrets and remedies",
        publication_city="not published", publication_country="Poland",
        collection="Archiwum Państwowe w Bydgoszczy, Archiwum Komierowskich z Komierowa, 6/815/0/18/119, "
                   "pp. 283-291",
        item_url="https://pl.wikisource.org/wiki/Indeks:Sekreta_r%C3%B3%C5%BCne",
        licence="Scans: public domain (Wikimedia Commons). Transcription: Polish Wikisource, CC BY-SA 4.0.",
        licence_permits_images=True,
        convention="Original spelling as transcribed; scribal slips kept (Wikisource corrections undone). "
                   "Running head, transcribers' footnotes, the archival folio number and ruled lines excluded; bracketed "
                   "supplied letters kept; line breaks reflowed into paragraphs, not diplomatic. NFC.",
        contamination="Public Polish Wikisource text of an unpublished manuscript; a general model may have "
                      "seen it.",
        truth_tier="external-human-verified",
    ))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fetched", type=Path, help="dir with revisions.json (formatversion=2) and w1920/p01..p10.png")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.fetched, args.out_dir)


if __name__ == "__main__":
    main()
