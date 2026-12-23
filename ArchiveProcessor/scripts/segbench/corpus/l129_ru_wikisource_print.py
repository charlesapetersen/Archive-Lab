#!/usr/bin/env python3
"""Stage 30 validated pages of Gornfeld, *Novye slovechki i starye slova* (Petrograd, 1922).

Russian Wikisource ProofreadPage quality level 4 (two-contributor validation).
Fixed, non-text selection: scan pages 9-38. Images are rendered from the Commons PDF.
Template expansion was checked against the scan: the first argument of the
misprint template is the printed reading, and split words keep the printed hyphen.
"""
import argparse
import json
from html import unescape
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "L129"
SOURCE = "ru-wikisource-gornfeld-1922"
PAGES = range(9, 39)
INDEX = "Горнфельд А. Г. Новые словечки и старые слова. 1922.pdf"
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")
EMPTY = {"nop", "noindent", "indent", "^", "разделитель", "---"}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip()
    if name in EMPTY:
        return ""
    if name == "перенос" and len(parts) == 3:
        return parts[1] + "-"
    if name == "перенос2" and len(parts) == 3:
        return parts[2]
    if name == "опечатка2" and len(parts) == 3:
        return parts[1]
    if name == "Lang" and len(parts) == 3:
        return parts[2]
    if name in ("ы", "right", "razr2") and len(parts) == 2:
        return parts[1]
    if name == "акут" and len(parts) == 1:
        return "́"
    if name.lower() == "r" and len(parts) == 2:
        return _roman(int(parts[1]))
    if name == "poemx1" and len(parts) == 3 and not parts[1]:
        return "\n" + parts[2].strip("\n") + "\n"
    raise ValueError(f"Unreviewed template: {match.group(0)!r}")


def _roman(n: int) -> str:
    out = ""
    for value, mark in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= value:
            out, n = out + mark, n - value
    return out


def proofread_body(wikitext: str) -> str:
    quality = re.search(r'<pagequality\s+level="(\d)"', wikitext)
    if not quality or quality.group(1) != "4":
        raise ValueError("Page is not validated (quality level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<poem\b[^>]*>(.*?)</poem>", r"\1", text, flags=re.S)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"</?(?:div|small|center|b)\b[^>]*>", "", text)
    text = re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]", r"\1", text)
    text = text.replace("'''", "").replace("''", "")
    while TEMPLATE.search(text):
        text = TEMPLATE.sub(_expand, text)
    text = unescape(text)
    if re.search(r"[<>{}\[\]|]", text):
        raise ValueError(f"Leftover markup: {text[:200]!r}")
    lines = [re.sub(r"[ \t   ]+", " ", line).strip().lstrip(":") for line in text.splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return unicodedata.normalize("NFC", text)


def stage(meta_dir: Path, out_dir: Path) -> None:
    revs_path = meta_dir / "pinned-revs-all.json"
    revs = json.loads(revs_path.read_text(encoding="utf-8"))
    info = json.loads((meta_dir / "fileinfo.json").read_text(encoding="utf-8"))
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for idx, number in enumerate(PAGES, 1):
        title = f"Страница:{INDEX}/{number}"
        rev = revs[title]
        truth = proofread_body(rev["content"])
        if len(truth) < 400:
            raise ValueError(f"p{number}: text too short ({len(truth)} chars)")
        pid = f"p{number:03d}"
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        subprocess.run(
            ["pdftoppm", "-r", "200", "-gray", "-jpeg", "-jpegopt", "quality=90", "-singlefile",
             "-f", str(number), "-l", str(number), str(meta_dir / "scan.pdf"), str(image.with_suffix(""))],
            check=True,
        )
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        text.write_bytes((truth + "\n").encode("utf-8"))
        with Image.open(image) as im:
            width, height = im.size
        rows.append({
            "stratum": STRATUM,
            "track": "depth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": idx,
            "source_reference": f"{title}@{rev['revid']}",
            "source_metadata_sha256": corpus.sha256(revs_path),
            "collection": "A. G. Gornfeld, Novye slovechki i starye slova (Petrograd: Kolos, 1922)",
            "language": "Russian",
            "script": "Cyrl",
            "era": "1922 (early Soviet print, post-1918 orthography)",
            "document_date": "1922",
            "document_type": "printed essay booklet",
            "publication_city": "Petrograd",
            "publication_country": "Russia",
            "kind": "Early Soviet letterpress booklet (1922)",
            "item_url": "https://commons.wikimedia.org/wiki/File:" + INDEX.replace(" ", "_"),
            "image_url": info["url"].split("?")[0],
            "reference_url": f"https://ru.wikisource.org/wiki/Special:PermanentLink/{rev['revid']}",
            "licence": "Scan: 1922 edition on Wikimedia Commons, author died 1941 (public domain). "
                       "Transcription: Russian Wikisource, CC BY-SA 4.0.",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": "Main text as printed, keeping end-of-page split words with their hyphen, printed "
                          "misprints and Latin-script words. Running heads, page numbers and signature marks "
                          "excluded. Italics unmarked; NFC; non-breaking and thin spaces folded to spaces.",
            "contamination": "Public Wikisource text; a general model may have seen it. CHURRO-DS overlap audit "
                             "run at freeze; kgeorgii/wikisource-slavic-ocr membership not checked, so readers "
                             "trained on it need that check before scoring.",
            "width": width,
            "height": height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("meta_dir", type=Path, help="pinned-revs-all.json, fileinfo.json, scan.pdf")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir)


if __name__ == "__main__":
    main()
