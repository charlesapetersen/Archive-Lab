#!/usr/bin/env python3
"""Stage 24 pages of the Jiajing Ganzhou prefecture gazetteer (Ming woodblock) from Chinese Wikisource.

Draw: every page of the Index that a non-bot account marked level 3 or 4 and that carries 60 or more
Han characters, except p. 781, whose rare-glyph template offers two different readings. Scans are the
embedded 1-bit images of the pinned Commons PDF. Page revisions are pinned by revision ID. Markup is
resolved without changing any character: double-column notes read right half then left half, the
editorial Gregorian year glosses are dropped, and the printed form is kept where a correction is noted.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request

from PIL import Image

import common as corpus

PDF_SHA256 = "82f8a4f1b85482dc4f568c3825621af9e9423015603786fcbceade234e5999a5"
PDF_URL = "https://upload.wikimedia.org/wikipedia/commons/1/1a/%E5%98%89%E9%9D%96%E8%B4%9B%E5%B7%9E%E5%BA%9C%E5%BF%97.pdf"
SOURCE = "zhws-ganzhou-jiajing"
INDEX_URL = "https://zh.wikisource.org/wiki/Index:%E5%98%89%E9%9D%96%E8%B4%9B%E5%B7%9E%E5%BA%9C%E5%BF%97.pdf"
REVIDS = {
    4: 1398814, 54: 1962603, 55: 1963057, 78: 1390776, 128: 1390779, 165: 1390778, 166: 1390790,
    219: 1390789, 220: 1392283, 474: 1392282, 576: 1390785, 617: 1390783, 618: 1390773, 619: 1390775,
    776: 1484931, 777: 1484932, 778: 1484933, 779: 1486163, 780: 1489159, 782: 1486464, 783: 1489042,
    784: 1489158, 785: 1489157, 790: 1810066,
}
TEMPLATE = re.compile(r"\{\{([^{}]*)\}\}")


def fetch_revisions() -> dict[int, str]:
    query = urllib.parse.urlencode({
        "action": "query", "prop": "revisions", "rvprop": "ids|content", "rvslots": "main",
        "revids": "|".join(str(r) for r in REVIDS.values()), "format": "json", "formatversion": "2",
    })
    req = urllib.request.Request("https://zh.wikisource.org/w/api.php?" + query,
                                 headers={"User-Agent": "ArchiveLabBench/1.0 (research)"})
    for _ in range(10):
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                data = json.load(response)
            break
        except urllib.error.HTTPError as err:
            if err.code != 429:
                raise
            time.sleep(int(err.headers.get("Retry-After") or 30) + 2)
    else:
        raise RuntimeError("Wikisource rate limit did not clear")
    return {rev["revid"]: rev["slots"]["main"]["content"]
            for page in data["query"]["pages"] for rev in page["revisions"]}


def _resolve(match: re.Match) -> str:
    name, *args = match.group(1).split("|")
    if name == "雙行註文" and len(args) in (1, 2):
        return "".join(args)
    if name in ("YL", "校") and args:
        return args[0]
    raise ValueError(f"unhandled template: {match.group(0)}")


def extract(wikitext: str) -> str:
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    body = re.sub(r"-\{([^{}]*)\}-", r"\1", body)
    while TEMPLATE.search(body):
        body = TEMPLATE.sub(_resolve, body)
    if re.search(r"[{}\[\]<>|]", body):
        raise ValueError("markup left after extraction")
    lines = (line.strip() for line in unicodedata.normalize("NFC", body).splitlines())
    return "\n".join(line for line in lines if line)


def stage(stratum: str, pdf: Path, out_dir: Path) -> None:
    if corpus.sha256(pdf) != PDF_SHA256:
        raise ValueError("PDF does not match the pinned SHA-256")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    texts = fetch_revisions()
    rows = []
    for page, revid in REVIDS.items():
        pid = f"p{page:04d}"
        truth = extract(texts[revid])
        image = pages_dir / f"{SOURCE}__{pid}.png"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["pdfimages", "-png", "-f", str(page), "-l", str(page), str(pdf), f"{tmp}/p"],
                           check=True)
            found = sorted(Path(tmp).glob("*.png"))
            if len(found) != 1:
                raise ValueError(f"{pid}: expected one embedded image, found {len(found)}")
            image.write_bytes(found[0].read_bytes())
        with Image.open(image) as im:
            width, height = im.size
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        text.write_bytes((truth + "\n").encode("utf-8"))
        url = f"https://zh.wikisource.org/w/index.php?oldid={revid}"
        rows.append({
            "stratum": stratum,
            "track": "depth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": page,
            "source_reference": f"PDF page {page}; Wikisource revision {revid}",
            "source_metadata_sha256": PDF_SHA256,
            "collection": "嘉靖贛州府志 (Jiajing Ganzhou prefecture gazetteer, 1536), Tianyi Ge reprint scan on Wikimedia Commons",
            "language": "Classical Chinese",
            "script": "Hant",
            "era": "1536",
            "document_date": "1536",
            "document_type": "local gazetteer page",
            "publication_city": "Ganzhou",
            "publication_country": "Ming China, now China",
            "kind": "Ming woodblock local gazetteer page",
            "licence": "Public domain (Commons PD-old); transcription CC BY-SA 4.0 (Wikisource).",
            "convention": "One line per printed column as keyed on Wikisource; double-column notes right half then "
                          "left half; fold-strip running title not transcribed; editorial year glosses dropped. NFC.",
            "item_url": INDEX_URL,
            "image_url": PDF_URL,
            "reference_url": url,
            "licence_permits_images": False,
            "publish_image": False,
            "contamination": "The whole book's text has been public on Chinese Wikisource since 2018, and punctuated "
                             "versions of the first two juan circulate online, so general models may have seen it. "
                             "No known OCR training set includes it. CHURRO-DS audit run at freeze.",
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
    ap.add_argument("stratum")
    ap.add_argument("pdf", type=Path, help="the pinned Commons PDF")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.stratum, args.pdf, args.out_dir)


if __name__ == "__main__":
    main()
