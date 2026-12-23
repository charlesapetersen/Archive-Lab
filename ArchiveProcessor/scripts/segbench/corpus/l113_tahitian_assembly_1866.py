#!/usr/bin/env python3
"""Freeze 17 proofread pages of the Tahitian-language 1866 assembly proceedings.

Selection (fixed, non-text): every transcribed page of the multilingual Wikisource
index (DjVu odd pages 7-45), except pages whose wikitext holds a wikitable
(25, 27, 29: two-column name lists and vote tables with no single reading order).
Truth is the pinned Wikisource revision with markup removed; nothing is edited.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "L113"
SOURCE = "mul-wikisource-tahiti-assembly-1866"
REVIDS = {
    7: 1372295, 9: 601880, 11: 1372345, 13: 601813, 15: 601814, 17: 601815,
    19: 601816, 21: 1351908, 23: 1346714, 31: 1349817, 33: 601865, 35: 601866,
    37: 601867, 39: 601868, 41: 601869, 43: 601870, 45: 601871,
}
TABLE_PAGES = (25, 27, 29)
DJVU_SHA1 = "e112c82875d1bdadd15b24816a935e1445304f9b"
CROP_FRACTION = 0.95
REVISION_URL = "https://wikisource.org/wiki/Special:PermanentLink/{revid}"
ITEM_URL = "https://wikisource.org/w/index.php?oldid=330576"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/0/0a/"
    "Proc%C3%A8s_verbaux_de_l%E2%80%99assembl%C3%A9e_l%C3%A9gislative_des_%C3%89tats_du_protectorat_des_%C3%8Eles_de_la_Soci%C3%A9t%C3%A9_et_d%C3%A9pendances_-_Session_de_1866.djvu#page={page}"
)

LICENCE = (
    "Page scans: public domain (Imprimerie du gouvernement, Papeete, 1866; Google-digitized "
    "DjVu on Wikimedia Commons). Transcriptions: multilingual Wikisource, CC BY-SA 4.0."
)
CONVENTION = (
    "Single-column page of the 1866 Tahitian-language proceedings of the legislative assembly "
    "of the Protectorate of the Society Islands (Latin script). Read the body text top to "
    "bottom in the printed orthography, including headings. Exclude running page numbers, "
    "signature marks and rules. Words hyphenated at a line end are joined, as in the "
    "Wikisource transcription. The bottom 5% of each scan (digitizer watermark) is cropped."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Multilingual Wikisource ProofreadPage text: DjVu page 7 "
    "is quality level 4, pages 9-45 level 3 (one proofreader), so the stratum is Tier 2 "
    "`external-human-unreviewed`. Text may appear in public web crawls."
)


def body(wikitext: str) -> str:
    level = re.search(r'<pagequality\s+level="(\d+)"', wikitext)
    if not level or int(level.group(1)) not in (3, 4):
        raise ValueError("page is not proofread or validated")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    if "{|" in text or "{{{!}}" in text:
        raise ValueError("wikitable in body")
    text = re.sub(r"<(?:br|hr)\b[^>]*/?>", "\n", text)
    text = re.sub(r"</?(?:div|p)\b[^>]*>", "\n", text)
    text = re.sub(r"<nowiki\s*/>|</?sup>", "", text)
    text = re.sub(r"\{\{sc\|([^{}|]*)\}\}", r"\1", text)
    text = text.replace("'''", "").replace("''", "")
    if re.search(r"[<>{}\[\]|=]|&\w+;", text):
        raise ValueError(f"leftover markup: {re.findall(r'.{0,30}[<>{}|=&].{0,30}', text)[:3]}")
    text = "\n".join(line.strip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", unicodedata.normalize("NFC", text)).strip()


def render(djvu: Path, page: int) -> Image.Image:
    ppm = subprocess.run(
        ["ddjvu", "-format=ppm", f"-page={page}", str(djvu)], check=True, capture_output=True
    ).stdout
    im = Image.open(io.BytesIO(ppm)).convert("L")
    return im.crop((0, 0, im.width, int(im.height * CROP_FRACTION)))


def stage(meta_dir: Path, out_dir: Path) -> list[dict]:
    pages_path = meta_dir / "pages.json"
    djvu = meta_dir / "scan.djvu"
    if hashlib.sha1(djvu.read_bytes()).hexdigest() != DJVU_SHA1:
        raise ValueError("scan.djvu does not match the pinned Commons SHA-1")
    revs = {}
    for page in json.loads(pages_path.read_text(encoding="utf-8"))["query"]["pages"]:
        revs[int(page["title"].rsplit("/", 1)[1])] = (page["title"], page["revisions"][0])

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, revid in REVIDS.items():
        title, rev = revs[number]
        if rev["revid"] != revid:
            raise ValueError(f"page {number}: revid {rev['revid']} != pinned {revid}")
        truth = body(rev["slots"]["main"]["content"])
        pid = f"p{number:03d}"
        image = pages_dir / f"{SOURCE}__{pid}.png"
        render(djvu, number).save(image)
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        text.write_bytes((truth + "\n").encode("utf-8"))
        with Image.open(image) as im:
            width, height = im.size
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": number,
            "source_reference": f"{title}@{revid}",
            "source_metadata_sha256": corpus.sha256(pages_path),
            "collection": "Procès verbaux de l'assemblée législative des États du protectorat des îles de la Société, session de 1866 (Tahitian edition)",
            "language": "Tahitian",
            "script": "Latn",
            "era": "1866 (printed legislative proceedings)",
            "document_date": "1866",
            "document_type": "printed_book",
            "publication_city": "Papeete",
            "publication_country": "French Polynesia",
            "kind": "Printed legislative proceedings (1866)",
            "item_url": ITEM_URL,
            "image_url": IMAGE_URL.format(page=number),
            "reference_url": REVISION_URL.format(revid=revid),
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
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--meta-dir", type=Path, required=True, help="Holds pages.json and scan.djvu.")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = stage(args.meta_dir, args.out)
    print(len(rows), "pages", sum(r["truth_chars"] for r in rows), "chars")
