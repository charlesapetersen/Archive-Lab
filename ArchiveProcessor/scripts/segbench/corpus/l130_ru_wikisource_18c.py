#!/usr/bin/env python3
"""Stage 30 validated pages of Gamaleya, *O sibirskoi iazve* (Perm, 1792).

Russian Wikisource ProofreadPage quality level 4 (two-contributor validation).
Fixed, non-text selection: scan pages 4-33. Images are the Commons PDF at its native 150 dpi.
Each page's template pairs the original spelling (first argument) with a modernised copy
(second); only the first is kept. The misprint template's first argument is the printed reading.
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

STRATUM = "L130"
SOURCE = "ru-wikisource-gamaleya-1792"
PAGES = range(4, 34)
INDEX = "О сибирской язве и её народном лечении (Гамалея 1792).pdf"
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")
EMPTY = {"---", "Разделитель"}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name = parts[0].strip()
    if name in EMPTY:
        return ""
    if name == "Перенос" and len(parts) == 3:
        return parts[1] + "-"
    if name == "Перенос2" and len(parts) == 3:
        return parts[2]
    if name == "Опечатка" and len(parts) == 4:
        return parts[1]
    if name in ("Center", "Razr", "Razr2") and len(parts) == 2:
        return parts[1]
    if name == "ВАР" and len(parts) == 3:
        return parts[1]
    raise ValueError(f"Unreviewed template: {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    quality = re.search(r'<pagequality\s+level="(\d)"', wikitext)
    if not quality or quality.group(1) != "4":
        raise ValueError("Page is not validated (quality level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"</?small\b[^>]*>", "", text)
    text = text.replace("'''", "").replace("''", "")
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
        title = f"Страница:{INDEX}/{number}"
        rev = revs[title]
        truth = proofread_body(rev["content"])
        if len(truth) < 300:
            raise ValueError(f"p{number}: text too short ({len(truth)} chars)")
        pid = f"p{number:03d}"
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        subprocess.run(
            ["pdftoppm", "-r", "150", "-gray", "-jpeg", "-jpegopt", "quality=92", "-singlefile",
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
            "collection": "M. Gamaleia, O sibirskoi iazve i o eia narodnom liechenii (Perm, 1792)",
            "language": "Russian",
            "script": "Cyrl",
            "era": "1792 (civil script, pre-reform orthography)",
            "document_date": "1792",
            "document_type": "printed medical booklet",
            "publication_city": "Perm",
            "publication_country": "Russia",
            "kind": "18th-century provincial civil-script letterpress",
            "item_url": "https://commons.wikimedia.org/wiki/File:" + INDEX.replace(" ", "_"),
            "image_url": info["url"].split("?")[0],
            "reference_url": f"https://ru.wikisource.org/wiki/Special:PermanentLink/{rev['revid']}",
            "licence": "Scan: 1792 edition on Wikimedia Commons (public domain). "
                       "Transcription: Russian Wikisource, CC BY-SA 4.0.",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": "Original 1792 spelling as transcribed (yat, hard signs, dotted i), keeping end-of-page "
                          "split words with a hyphen and printed misprints. Running heads, page numbers, signature "
                          "marks, catchwords and ornaments excluded. Italics and letter-spacing unmarked; NFC.",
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
