#!/usr/bin/env python3
"""Stage N228: 31 leaf sides of the woodblock Chinese-Korean glossary
Yeogeo yuhae (譯語類解), vol. 1, Kyujanggak copy GR32256.

Truth is the Korean Wikisource ProofreadPage text at pinned revisions, every page
at level 4 (validated by a second person), extracted by the fixed rules below;
nothing is authored, checked or corrected by an LLM or against the scans.

Selection: every level-4 page of the volume (PDF pages 3-33).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import unicodedata
import urllib.parse

from PIL import Image

import common as corpus
from n224_ta_wikisource_dravida_nadu import extract, proofreaders

STRATUM = "N228"
SOURCE = "ko-yeogeo-yuhae"
HOST = "https://ko.wikisource.org"
FILE = "譯語類解 古 3912-5-v.1-2 GR32256 00 0001.pdf"
PDF_SHA256 = "509e2cf6bbce1ba44aa62d8e4e155cf637d00e49552f638a3b01fe2d65928411"

REVISIONS = {
    3: 426214, 4: 426215, 5: 426216, 6: 426218, 7: 426219, 8: 426220, 9: 426221, 10: 426222,
    11: 426231, 12: 426232, 13: 426233, 14: 426224, 15: 426225, 16: 426226, 17: 426227,
    18: 426228, 19: 426229, 20: 426230, 21: 426234, 22: 426235, 23: 426236, 24: 426237,
    25: 222887, 26: 426238, 27: 426239, 28: 222891, 29: 426240, 30: 426241, 31: 222897,
    32: 426242, 33: 426243,
}

LICENCE = (
    "Transcription CC BY-SA 4.0 (Korean Wikisource contributors). Scan of the "
    "Kyujanggak Institute copy, tagged public domain on Wikimedia Commons. Sealed "
    "extension holdout (publish_image: false)."
)

CONVENTION = (
    "One woodblock leaf side per page, columns right to left, upper entry before "
    "lower. Each entry is linearised as the Wikisource text has it: the Chinese "
    "headword, the first Hangul reading of all its characters, the second reading, "
    "then the gloss after the circle mark, each on its own line; print interleaves "
    "the readings with the headword characters. Variant glyphs are given in the "
    "standard form, printed errors marked SIC are kept as printed, and damaged "
    "characters supplied by the transcriber are kept. Fold title, folio numbers, "
    "margin section labels and the scanner's page tag are not transcribed. NFC."
)

CONTAMINATION = (
    "A well-studied source of historical Korean; typed transcriptions of the work "
    "are online elsewhere and the Wikisource text is public. Model exposure to the "
    "text cannot be excluded."
)


def _expand(match: re.Match[str]) -> str:
    name, *args = match.group(1).split("|")
    if any("=" in a for a in args):
        raise ValueError(f"named argument: {match.group(0)!r}")
    if name == "이체자" and len(args) in (1, 2):
        return args[-1]
    if name == "SIC" and len(args) == 2:
        return args[0]
    if name == "reconstruct" and len(args) == 1:
        return args[0]
    raise ValueError(f"unreviewed template: {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or level.group(1) != "4":
        raise ValueError("not validated (level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<section\s+(?:begin|end)=\"[^\"]*\"\s*/>|</?h[12]>", "\n", text)
    while re.search(r"\{\{[^{}]*\}\}", text):
        text = re.sub(r"\{\{([^{}]*)\}\}", _expand, text)
    lines = [re.sub(r"^[;:]", "", line.strip()).strip() for line in text.splitlines()]
    text = unicodedata.normalize("NFC", "\n".join(line for line in lines if line))
    leftovers = re.findall(r".{0,15}[<>{}|=\[\];:'].{0,15}", text)
    if leftovers:
        raise ValueError(f"leftover markup: {leftovers[:3]}")
    return text


def pin(meta_dir: Path) -> list[dict]:
    """Reduce the raw API history replies to the pinned revisions, oldest first."""
    found = json.loads((meta_dir / "api" / "hist.json").read_text(encoding="utf-8"))
    pages = []
    for number, revid in REVISIONS.items():
        page = found[str(number)]
        revisions = [
            {"revid": r["revid"], "user": r.get("user", ""), "content": r["slots"]["main"]["content"]}
            for r in reversed(page["revisions"]) if r["revid"] <= revid
        ]
        if not revisions or revisions[-1]["revid"] != revid:
            raise ValueError(f"pinned revision missing: {page['title']}")
        pages.append({"page": number, "title": page["title"], "revisions": revisions})
    (meta_dir / "ko-pinned.json").write_text(
        json.dumps({"pages": pages}, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return pages


def stage(meta_dir: Path, out_dir: Path) -> None:
    pdf = meta_dir / "pdf" / "ko.pdf"
    if corpus.sha256(pdf) != PDF_SHA256:
        raise ValueError("PDF hash changed")
    pages = pin(meta_dir)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for item in pages:
        proofreaders(item["revisions"])
        truth = proofread_body(item["revisions"][-1]["content"])
        revid = item["revisions"][-1]["revid"]
        page = item["page"]
        pid = f"v1-p{page:03d}"
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        extract(pdf, page, image)
        with Image.open(image) as im:
            width, height = im.size
            im.load()
        text.write_bytes((truth + "\n").encode("utf-8"))
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": page,
            "source_reference": f"{item['title']}@{revid}",
            "source_metadata_sha256": corpus.sha256(meta_dir / "ko-pinned.json"),
            "collection": "Yeogeo yuhae vol. 1 (Kyujanggak GR32256), Korean Wikisource",
            "language": "Korean / Chinese",
            "script": "Hang+Hani",
            "era": "1690 (Joseon woodblock glossary; deposit record dates the copy 1775)",
            "document_date": "1690",
            "document_type": "print",
            "publication_city": "Seoul",
            "publication_country": "Korea",
            "kind": "Joseon woodblock Chinese-Korean glossary with archaic Hangul",
            "item_url": f"{HOST}/wiki/" + urllib.parse.quote("Index:" + FILE),
            "image_url": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote("File:" + FILE),
            "reference_url": f"{HOST}/wiki/Special:PermanentLink/{revid}",
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows):,} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("meta_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir)


if __name__ == "__main__":
    main()
