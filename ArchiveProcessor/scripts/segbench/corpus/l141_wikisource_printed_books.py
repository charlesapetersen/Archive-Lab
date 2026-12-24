#!/usr/bin/env python3
"""Stage 20 validated pages of one printed book from Indonesian (L141) or Persian (L142) Wikisource.

L141: Swan Pen, *Melati van Agam* (Weltevreden, 1923). L142: Ahmad Kasravi, *Tarikh-e pansad saleh-ye
Khuzestan* (first published Tehran, 1312 SH / 1933; the scan is an undated later re-typeset reprint). ProofreadPage quality level 4. Fixed, non-text selection: 20 evenly
spaced pages of the pinned body range that carry no illustration or footnote (printed footnote numbers are
not in the wikitext). L142 also leaves out pages 205-210, duplicated in the scan per the index note.
"""
import argparse
from html import unescape
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

import common as corpus
import extension_manifest as E

TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")
LAST_ARG = {
    "sp", "Sp", "C", "c", "center", "right", "r", "x-larger", "xx-larger", "smaller",
    "و", "ود", "بزرگتر", "وب۱", "وب۲", "اندازه قلم", "wdl",
}
EMPTY = {"rule", "custom rule", "ته", "شعر", "پایان شعر", "چپ‌چین", "پایان"}

BOOKS = {
    "L141": {
        "source": "id-wikisource-melati-van-agam-1923",
        "host": "id",
        "pages": lambda n: 5 <= n <= 137,
        "pdf": "Melati_van_Agam__novel__1923.pdf",
        "item_url": "https://commons.wikimedia.org/wiki/File:Melati_van_Agam,_novel,_1923.pdf",
        "fields": {
            "collection": "Swan Pen, Melati van Agam (Weltevreden: Bintang Hindia, 1923)",
            "language": "Indonesian / Malay",
            "script": "Latn",
            "era": "1923",
            "document_date": "1923",
            "document_type": "printed novel",
            "publication_city": "Weltevreden (Batavia)",
            "publication_country": "Indonesia",
            "kind": "1920s Malay-language letterpress book, Van Ophuijsen spelling",
            "licence": "Scan: 1923 book on Wikimedia Commons. Author's pen name of Parada Harahap (died 1959); "
                       "may remain in copyright. Transcription: Indonesian Wikisource, CC BY-SA 4.0.",
            "convention": "Original spelling as transcribed; letterspaced words written unspaced; running page "
                          "numbers excluded; paragraphs, not printed lines. NFC.",
        },
    },
    "L142": {
        "source": "fa-wikisource-kasravi-khuzestan-1933",
        "host": "fa",
        "pages": lambda n: n >= 9 and not 205 <= n <= 210,
        "pdf": "Tarikhe_500_Saleh_Khouzestan.pdf",
        "item_url": "https://commons.wikimedia.org/wiki/File:Tarikhe_500_Saleh_Khouzestan.pdf",
        "fields": {
            "collection": "Ahmad Kasravi, Tarikh-e pansad saleh-ye Khuzestan (undated re-typeset reprint)",
            "language": "Persian",
            "script": "Arab",
            "era": "later reprint of a 1933 work",
            "document_date": "undated reprint (work first published 1933)",
            "document_type": "printed history book",
            "publication_city": "not stated in the scan",
            "publication_country": "Iran",
            "kind": "modern re-typeset Persian book (Naskh type) with a digital-library watermark",
            "licence": "Scan: undated later reprint on Wikimedia Commons, watermarked by a digital library; author died 1946, "
                       "reprint typography may carry its own rights. "
                       "Transcription: Persian Wikisource, CC BY-SA 4.0.",
            "convention": "Modern-keyboard Persian spelling as transcribed; verse hemistichs on one line; running "
                          "heads and page numbers excluded; paragraphs, not printed lines. NFC.",
        },
    },
}


def _expand(match: re.Match[str]) -> str:
    parts = match.group(1).split("|")
    name, args = parts[0].strip(), parts[1:]
    if name in EMPTY:
        return ""
    if name in LAST_ARG and args:
        return args[-1]
    if name == "hws" and args:
        return args[0] + "-"
    if name == "hwe" and args:
        return args[0]
    if name == "rh":
        return " ".join(a.strip() for a in args if a.strip())
    if name == "ب" and args:
        return "\n" + " ".join(a.strip() for a in args) + "\n"
    if name == "--":
        return "—"
    if name == "..." and len(args) == 1:
        return "." * int(args[0])
    if name == "***":
        return "* * *"
    if name == "asterism":
        return "⁂"
    if name == "سخ":
        return "\n"
    if name == "فاصله":
        return " "
    raise ValueError(f"Unreviewed template: {match.group(0)!r}")


def proofread_body(wikitext: str) -> str:
    quality = re.search(r'<pagequality\s+level="(\d)"', wikitext)
    if not quality or quality.group(1) != "4":
        raise ValueError("Page is not validated (quality level 4)")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"\[\[(?:Berkas|File):[^\[\]]*\]\]", "", text)
    text = re.sub(r"\[\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]", r"\1", text)
    text = re.sub(r"</?(?:ol|poem|center|big)\b[^<>]*>", "", text)
    text = re.sub(r"</?br\s*/?>", "\n", text)
    while TEMPLATE.search(text):
        text = TEMPLATE.sub(_expand, text)
    text = unescape(text.replace("'''", "").replace("''", ""))
    if re.search(r"[<>{}\[\]|=]", text):
        raise ValueError(f"Leftover markup: {text[:300]!r}")
    lines = [re.sub(r"[ \t ]+", " ", re.sub(r"^:+", "", line)).strip() for line in text.splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return unicodedata.normalize("NFC", text)


def select(stratum: str, records: list[dict], count: int = 20) -> list[dict]:
    keep = BOOKS[stratum]["pages"]
    eligible = [
        r for r in records
        if keep(r["source_page"])
        and not re.search(r"<ref|\[\[(?:Berkas|File):", r["wikitext"])
        and len(re.sub(r"<noinclude>.*?</noinclude>", "", r["wikitext"], flags=re.S)) >= 200
    ]
    return E.even_sample(eligible, count, ends=False)


def stage(stratum: str, revs_path: Path, pdf: Path, out_dir: Path) -> None:
    book = BOOKS[stratum]
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for idx, rec in enumerate(select(stratum, json.loads(revs_path.read_text(encoding="utf-8"))), 1):
        number = rec["source_page"]
        truth = proofread_body(rec["wikitext"])
        pid = f"p{number:03d}"
        image = pages_dir / f"{book['source']}__{pid}.jpg"
        subprocess.run(
            ["pdftoppm", "-f", str(number), "-l", str(number), "-r", "150", "-gray", "-jpeg",
             "-jpegopt", "quality=92", "-singlefile", str(pdf), str(image.with_suffix(""))],
            check=True,
        )
        text = pages_dir / f"{book['source']}__{pid}.txt"
        text.write_bytes((truth + "\n").encode("utf-8"))
        with Image.open(image) as im:
            width, height = im.size
        rows.append({
            "stratum": stratum,
            "track": "depth",
            "source": book["source"],
            "page_id": pid,
            "source_page": idx,
            "source_reference": f"{rec['title']}@{rec['revid']}",
            "source_metadata_sha256": corpus.sha256(revs_path),
            **book["fields"],
            "item_url": book["item_url"],
            "image_url": book["item_url"],
            "reference_url": f"https://{book['host']}.wikisource.org/wiki/Special:PermanentLink/{rec['revid']}",
            "licence_permits_images": True,
            "publish_image": False,
            "contamination": "Public Wikisource text and Commons scan; a general model may have seen them. "
                             "CHURRO-DS overlap audit run at freeze.",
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
    ap.add_argument("stratum", choices=sorted(BOOKS))
    ap.add_argument("revs", type=Path, help="pinned revisions: [{title, revid, wikitext, source_page}]")
    ap.add_argument("pdf", type=Path)
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.stratum, args.revs, args.pdf, args.out_dir)


if __name__ == "__main__":
    main()
