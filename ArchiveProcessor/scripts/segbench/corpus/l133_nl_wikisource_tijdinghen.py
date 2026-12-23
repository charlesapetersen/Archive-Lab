#!/usr/bin/env python3
"""Stage 32 validated pages of five issues of *Nieuwe Tijdinghen* (Antwerp: Abraham Verhoeven, 1620).

Dutch Wikisource ProofreadPage quality level 4 (two-contributor validation).
Fixed, non-text selection: every level-4 page of the five issues. Images are the Commons DjVu
pages rendered by ddjvu, grayscale at half size.
"""
import argparse
import json
from html import unescape
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "L133"
SOURCE = "nl-wikisource-tijdinghen-1620"
FIRST_ARG = {"xxx-larger", "xx-larger", "x-larger", "center", "c", "tt", "sp", "Initiaal", "initiaal",
             "Rechts", "rechts", "larger", "r"}
EMPTY = {"dhr", "lijn", "gap", "anker"}
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip()
    if name in EMPTY:
        return ""
    if name in FIRST_ARG and len(parts) >= 2:
        return parts[1]
    if name in ("alinea", "Alinea") and len(parts) >= 2:
        return parts[-1]
    if name == "SIC" and len(parts) >= 2:
        return parts[1]
    if name == "taal" and len(parts) == 3:
        return parts[2]
    raise ValueError(f"Unreviewed template: {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    quality = re.search(r'<pagequality\s+level="(\d)"', wikitext)
    if not quality or quality.group(1) != "4":
        raise ValueError("Page is not validated (quality level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<section\s+(?:begin|end)=[^<>]*/>", "", text)
    text = re.sub(r"\[\[Bestand:[^\[\]]*\]\]", "", text)
    text = re.sub(r"<br\s*/?>", "\n", text)
    while TEMPLATE.search(text):
        text = TEMPLATE.sub(_expand, text)
    text = text.replace("'''", "").replace("''", "")
    text = unescape(text)
    if re.search(r"[<>{}\[\]|]", text):
        raise ValueError(f"Leftover markup: {text[:300]!r}")
    lines = [re.sub(r"[ \t   ]+", " ", line).strip() for line in text.splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return unicodedata.normalize("NFC", text)


def stage(meta_dir: Path, out_dir: Path) -> None:
    revs_path = meta_dir / "pinned-revs-all.json"
    revs = json.loads(revs_path.read_text(encoding="utf-8"))
    info = json.loads((meta_dir / "fileinfo.json").read_text(encoding="utf-8"))
    files = sorted(info)
    keyed = {}
    for title in revs:
        name, number = title.split(":", 1)[1].rsplit("/", 1)
        keyed[(name.replace("_", " "), int(number))] = title
    order = {name.split(":", 1)[-1].replace("_", " "): (k, name) for k, name in enumerate(files)}
    if len(revs) != 32 or len(order) != 5:
        raise ValueError(f"Expected 32 pages of 5 issues, got {len(revs)} / {len(order)}")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for idx, (name, number) in enumerate(sorted(keyed, key=lambda k: (order[k[0]][0], k[1])), 1):
        scan, filename = order[name]
        title = keyed[(name, number)]
        rev = revs[title]
        truth = proofread_body(rev["content"])
        if len(truth) < 200:
            raise ValueError(f"{title}: text too short ({len(truth)} chars)")
        issue = re.search(r"1620-\d\d-\d\d(?: \(\d\))?", name).group(0)
        pid = issue.replace(" (", "-").replace(")", "") + f"-p{number:02d}"
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                ["ddjvu", "-format=ppm", f"-page={number}", str(meta_dir / f"scan{scan}.djvu"), f"{tmp}/p.ppm"],
                check=True,
            )
            with Image.open(f"{tmp}/p.ppm") as raster:
                page = raster.convert("L")
                page.resize((page.width // 2, page.height // 2), Image.Resampling.LANCZOS).save(image, quality=92)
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
            "collection": "Nieuwe Tijdinghen (Antwerpen: Abraham Verhoeven, 1620)",
            "language": "Dutch",
            "script": "Latn",
            "era": "1620 (17c blackletter)",
            "document_date": issue[:10],
            "document_type": "printed news pamphlet",
            "publication_city": "Antwerp",
            "publication_country": "Belgium",
            "kind": "17c Dutch blackletter letterpress news pamphlet",
            "item_url": info[filename]["url"].split("?")[0],
            "image_url": info[filename]["url"].split("?")[0],
            "reference_url": f"https://nl.wikisource.org/wiki/Special:PermanentLink/{rev['revid']}",
            "licence": "Scan: 1620 pamphlet on Wikimedia Commons (public domain; FelixArchief Antwerp). "
                       "Transcription: Dutch Wikisource, CC BY-SA 4.0.",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": "Original spelling as transcribed; the printed virgule is written as a comma, long s "
                          "mostly as s, abbreviation strokes expanded, line-end hyphenation joined. Running "
                          "page numbers, signatures and catchwords mostly excluded. NFC.",
            "contamination": "Public Wikisource text; a general model may have seen it. CHURRO-DS overlap audit "
                             "run at freeze; readers trained on Dutch Wikisource pages need a membership check "
                             "before scoring.",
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
    ap.add_argument("meta_dir", type=Path, help="pinned-revs-all.json, fileinfo.json, scan0..4.djvu")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir)


if __name__ == "__main__":
    main()
