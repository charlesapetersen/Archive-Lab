#!/usr/bin/env python3
"""Stage 30 validated pages of Šimáček, *Světla minulosti* I (Prague, 1901).

Czech Wikisource ProofreadPage quality level 4 (two-contributor validation).
Fixed, non-text selection: scan pages 20-49, the first consecutive validated prose pages. Images are the
Commons PDF's 600 dpi page rasters at half size; Google's separate footer stamp is left out.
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

STRATUM = "L132"
SOURCE = "cs-wikisource-simacek-1901"
PAGES = range(20, 50)
INDEX = "Matej Anastasia Simacek Svetla minulosti.pdf"
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip()
    if name == "Rozdělené slovo začátek" and len(parts) == 3:
        return parts[1] + "-"
    if name == "Rozdělené slovo konec" and len(parts) == 3:
        return parts[1]
    if name == "Nadpis" and len(parts) == 4:
        return parts[1]
    if name in ("Prostrkaně", "Iniciála horní") and len(parts) == 2:
        return parts[1]
    if name == "Cizojazyčně" and len(parts) == 3:
        return parts[2]
    raise ValueError(f"Unreviewed template: {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    quality = re.search(r'<pagequality\s+level="(\d)"', wikitext)
    if not quality or quality.group(1) != "4":
        raise ValueError("Page is not validated (quality level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<section (?:begin|end)=\w+/>", "", text)
    while TEMPLATE.search(text):
        text = TEMPLATE.sub(_expand, text)
    text = unescape(text)
    if re.search(r"[<>{}\[\]|]", text):
        raise ValueError(f"Leftover markup: {text[:200]!r}")
    lines = [re.sub(r"[ \t   ]+", " ", line).strip() for line in text.splitlines()]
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
        title = f"Stránka:{INDEX}/{number}"
        rev = revs[title]
        truth = proofread_body(rev["content"])
        if len(truth) < 800:
            raise ValueError(f"p{number}: text too short ({len(truth)} chars)")
        pid = f"p{number:03d}"
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                ["pdfimages", "-png", "-f", str(number), "-l", str(number), str(meta_dir / "scan.pdf"), f"{tmp}/im"],
                check=True,
            )
            with Image.open(f"{tmp}/im-000.png") as raster:
                if raster.width < 2000:
                    raise ValueError(f"p{number}: first image is not the page raster {raster.size}")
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
            "collection": "M. A. Šimáček, Světla minulosti I (Praha: F. Šimáček, 1901)",
            "language": "Czech",
            "script": "Latn",
            "era": "1901 (early 20c Antiqua)",
            "document_date": "1901",
            "document_type": "printed novel",
            "publication_city": "Prague",
            "publication_country": "Czechia",
            "kind": "early 20c Czech Antiqua letterpress novel",
            "item_url": "https://commons.wikimedia.org/wiki/File:" + INDEX.replace(" ", "_"),
            "image_url": info["url"].split("?")[0],
            "reference_url": f"https://cs.wikisource.org/wiki/Special:PermanentLink/{rev['revid']}",
            "licence": "Scan: 1901 edition on Wikimedia Commons (public domain, Google Books). "
                       "Transcription: Czech Wikisource, CC BY-SA 4.0.",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": "1901 spelling and quotation marks as transcribed; paragraphs not broken at printed line "
                          "ends, end-of-page split words kept with a hyphen. Chapter headings kept; page numbers "
                          "excluded. Letter-spacing and the drop initial unmarked; NFC.",
            "contamination": "Public Wikisource text; a general model may have seen it. CHURRO-DS overlap audit "
                             "run at freeze; readers trained on Czech Wikisource pages need a membership check "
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
    ap.add_argument("meta_dir", type=Path, help="pinned-revs-all.json, fileinfo.json, scan.pdf")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.meta_dir, args.out_dir)


if __name__ == "__main__":
    main()
