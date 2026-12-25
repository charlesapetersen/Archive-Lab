#!/usr/bin/env python3
"""Stage N279: John Clark Marshman, Purabritter Sankshep Bibaran / Brief Survey
of History (Part I, Serampore Press, 1833).

Early 19c Serampore movable-type Bengali print (Tier 1.a slot
bn-type-early-19c-serampore). British Library Two Centuries of Indian Print
PDF scan on Wikimedia Commons (Public domain), cropped strictly to the top
Bengali section above the horizontal divider rule (and below the English
running header), paired with Bengali Wikisource ProofreadPage level-3
transcriptions (<section begin="বাংলা...">).

Excludes Chapter 1 Creation/Flood pages (PDF pp. 8-17) and Exodus/Moses
(PDF p. 40) to keep the draw 100% secular ancient history (Greece, Persia,
Macedon, Alexander, Rome). Also excludes short chapter-ending p. 240.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

STRATUM = "N279"
SOURCE = "bn-serampore-1833-marshman"
COMMONS_FILE = "File:পুরাবৃত্তের সংক্ষেপ বিবরণ - জন ক্লার্ক মার্শম্যান.pdf"
COMMONS_URL = (
    "https://commons.wikimedia.org/wiki/"
    + urllib.parse.quote(COMMONS_FILE, safe=":/")
)
WIKIDATA_ITEM = "Q107185289"
USER_AGENT = "ArchiveSuiteBenchAcquire/1.0 (https://github.com/cp1/ArchiveSuite; contact: research@local)"

# 15 secular ancient-history pages (even PDF pages; top Bengali half above rule)
PAGES = [70, 100, 130, 150, 160, 180, 210, 244, 270, 300, 330, 360, 390, 420, 450]
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def bn_num(n: int) -> str:
    return str(n).translate(BN_DIGITS)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean_bn_wikitext(raw: str) -> str:
    m = re.search(r'<section begin="বাংলা[^"]*"\s*/>(.*?)<section end="বাংলা[^"]*"\s*/>', raw, re.S)
    if not m:
        raise ValueError("Missing বাংলা section")
    s = m.group(1)
    s = re.sub(r"\{\{\s*(?:gap|nop)\s*\}\}", "", s)
    s = re.sub(r"\{\{\s*wdl\s*\|[^|}]*\|([^}]*)\}\}", r"\1", s)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.splitlines()]
    paras, cur = [], []
    for ln in lines:
        if ln == "":
            if cur:
                paras.append(" ".join(cur))
                cur = []
        else:
            cur.append(ln)
    if cur:
        paras.append(" ".join(cur))
    return "\n\n".join(paras).strip()


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def stage(cache_dir: Path, out_dir: Path) -> None:
    raw_dir = cache_dir / "raw"
    pages_dir = out_dir / "pages"
    raw_dir.mkdir(parents=True, exist_ok=True)
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for pg in PAGES:
        page_id = f"p{pg:03d}"
        title = f"পাতা:পুরাবৃত্তের সংক্ষেপ বিবরণ - জন ক্লার্ক মার্শম্যান.pdf/{bn_num(pg)}"
        api = "https://bn.wikisource.org/w/api.php?" + urllib.parse.urlencode(
            {
                "action": "query",
                "titles": title,
                "prop": "revisions|proofread",
                "rvprop": "ids|content|user",
                "format": "json",
            }
        )
        page_obj = next(iter(fetch_json(api)["query"]["pages"].values()))
        rev = page_obj["revisions"][0]
        gt_text = clean_bn_wikitext(rev["*"])
        img_out = pages_dir / f"{SOURCE}__{page_id}.jpg"
        txt_out = pages_dir / f"{SOURCE}__{page_id}.txt"
        txt_out.write_text(gt_text, encoding="utf-8")
        if not img_out.exists():
            raise FileNotFoundError(f"Expected cropped image at {img_out}")
        with Image.open(img_out) as im:
            width, height = im.size
        truth_bytes = gt_text.encode("utf-8")
        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": pg,
                "collection": (
                    "John Clark Marshman, Purabritter Sankshep Bibaran / Brief Survey of History, "
                    f"Part I (Serampore Press, 1833; Wikidata {WIKIDATA_ITEM}); British Library "
                    "Two Centuries of Indian Print scan via Wikimedia Commons (Public domain), "
                    f"PDF p. {pg} (cropped to top Bengali block above horizontal rule); "
                    f"Bengali Wikisource ProofreadPage level-3 (oldid {rev['revid']})"
                ),
                "language": "Bengali",
                "script": "Beng",
                "era": "1833 (early 19c Serampore Press)",
                "kind": "early 19c Serampore movable-type Bengali world history (bilingual page cropped to Bengali block)",
                "item_url": f"https://bn.wikisource.org/wiki/{urllib.parse.quote(title)}",
                "image_url": f"{COMMONS_URL}#page={pg}",
                "reference_url": f"https://bn.wikisource.org/w/index.php?oldid={rev['revid']}",
                "licence": (
                    "Public domain (printed 1833); scan held and digitised by the British Library "
                    "(Two Centuries of Indian Print) via Wikimedia Commons; transcription via "
                    "Bengali Wikisource (CC BY-SA 4.0)"
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "15 ProofreadPage level-3 secular ancient-history pages (PDF pp. 70-450), "
                    "cropped above the horizontal rule and below the English running header to "
                    "isolate pure Bengali Serampore movable type. <section begin='বাংলা...'> "
                    "extracted; {{gap}}/{{nop}} removed and {{wdl|Q...|text}} unwrapped; original "
                    "1833 orthography kept verbatim (e.g. পর্য্যন্ত, পূর্ব্ব, সেকন্দরশাহ)."
                ),
                "contamination": (
                    "Public British Library Two Centuries of Indian Print scan on Wikimedia Commons "
                    "and public Bengali Wikisource proofread pages; general VLM/LLM training "
                    "exposure is unknown. No CHURRO-DS overlap (N279-churro-audit.json)."
                ),
                "width": width,
                "height": height,
                "image_sha256": sha256_file(img_out),
                "truth_sha256": hashlib.sha256(truth_bytes).hexdigest(),
                "truth_chars": len(gt_text),
                "truth_lines": gt_text.count("\n"),
            }
        )

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages for {STRATUM} ({sum(r['truth_chars'] for r in rows)} chars) -> {pairs_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-bn-serampore-1833",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-bn-serampore-1833/stage",
    )
    args = ap.parse_args()
    stage(args.cache_dir, args.out_dir)


if __name__ == "__main__":
    main()
