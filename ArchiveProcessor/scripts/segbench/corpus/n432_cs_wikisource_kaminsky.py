#!/usr/bin/env python3
"""Deterministic extractor & stager for N432: Bohdan Kaminský, *Den štěstí* (1890).

Source:
  Czech Wikisource ProofreadPage quality level 4 (two-contributor human validation),
  category ``Korektura:Ověřeno``, paired with the Wikimedia Commons 300 dpi DjVu scan
  ``File:Bohdan Kaminský - Den štěstí - 1890.djvu`` (120 pp., public domain).
  Caches downloaded by click-through lead ``cs-ws-den-stesti-1890``.

Selection (fixed, non-text criteria — 12 substantial stanzaic poetry pages,
each >= 670 NFC chars and 26–35 lines):
  DjVu pages 12, 16, 20, 29, 30, 31, 109, 110, 111, 112, 113, 114.

Complements ``L132`` (M. A. Šimáček, *Světla minulosti* I, 1901 Antiqua novel prose)
with earlier 19c Czech Antiqua letterpress *poetry* (verse lineation, stanza breaks,
centered poem titles, and full Czech diacritics).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unicodedata
from html import unescape
from pathlib import Path

from PIL import Image

DEFAULT_CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/cs-ws-den-stesti-1890"
    )
)
DEFAULT_STAGE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-acq3-n432-kaminsky/stage_N432"
    )
)

STRATUM = "N432"
SOURCE = "cs-wikisource-kaminsky-1890"
CLUSTER_ID = "cs-wikisource-kaminsky-1890"
INDEX_FILE = "Bohdan Kaminský - Den štěstí - 1890.djvu"
WORK_TITLE = "Bohdan Kaminský, Den štěstí (1890)"
ITEM_URL = "https://commons.wikimedia.org/wiki/File:Bohdan_Kaminsk%C3%BD_-_Den_%C5%A1t%C4%9Bst%C3%AD_-_1890.djvu"

# 12 clean, q4-validated Czech poetry pages with substantial text (>= 670 chars, 26–35 lines)
SELECTED_PAGES: list[int] = [12, 16, 20, 29, 30, 31, 109, 110, 111, 112, 113, 114]

NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
QUALITY_RE = re.compile(r'<pagequality\s+level="(\d)"')
HEADING_RE = re.compile(r"^==\s*(.*?)\s*==\s*$", re.M)
TAG_RE = re.compile(r"</?(?:div|poem)(?:\s+[^>]*)?>")
WS_RE = re.compile(r"[ \t\u00a0\u2009\u202f]+")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_wikitext(wikitext: str) -> str:
    m = QUALITY_RE.search(wikitext)
    if not m or m.group(1) != "4":
        raise ValueError(f"Page is not ProofreadPage quality level 4: {wikitext[:120]!r}")
    body = NOINCLUDE_RE.sub("", wikitext)
    body = HEADING_RE.sub(r"\1", body)
    body = TAG_RE.sub("", body)
    body = unescape(body)
    if re.search(r"[<>{}\[\]|]", body):
        raise ValueError(f"Leftover markup after cleaning: {body[:200]!r}")
    lines = [WS_RE.sub(" ", line).strip() for line in body.splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return unicodedata.normalize("NFC", text)


def stage(cache_dir: Path, stage_dir: Path) -> None:
    djvu_path = cache_dir / "source.djvu"
    gt_path = cache_dir / "pages_gt.json"
    if not djvu_path.is_file():
        raise FileNotFoundError(f"Missing DjVu: {djvu_path}")
    if not gt_path.is_file():
        raise FileNotFoundError(f"Missing GT JSON: {gt_path}")

    gt_data = json.loads(gt_path.read_text(encoding="utf-8"))
    gt_sha = sha256_file(gt_path)
    djvu_sha = sha256_file(djvu_path)
    image_url = str(gt_data["url"]).split("?")[0]

    pages_by_num: dict[int, dict[str, object]] = {}
    for entry in gt_data["pages"]:
        title = str(entry["title"])
        m = re.search(r"/(\d+)$", title)
        if not m:
            continue
        pages_by_num[int(m.group(1))] = entry

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, object]] = []
    total_chars = 0
    total_lines = 0

    with tempfile.TemporaryDirectory(prefix="n432-ddjvu-") as tmp:
        tmp_dir = Path(tmp)
        for idx, pnum in enumerate(SELECTED_PAGES, 1):
            if pnum not in pages_by_num:
                raise KeyError(f"DjVu page {pnum} missing from {gt_path}")
            entry = pages_by_num[pnum]
            title = str(entry["title"])
            truth = clean_wikitext(str(entry["wikitext"]))
            if len(truth) < 650:
                raise ValueError(f"p{pnum:03d}: text too short ({len(truth)} chars)")

            pid = f"p{pnum:03d}"
            tiff_path = tmp_dir / f"{pid}.tiff"
            subprocess.run(
                [
                    "ddjvu",
                    "-format=tiff",
                    f"-page={pnum}",
                    "-scale=300",
                    str(djvu_path),
                    str(tiff_path),
                ],
                check=True,
            )

            img_name = f"{SOURCE}__{pid}.jpg"
            txt_name = f"{SOURCE}__{pid}.txt"
            img_path = pages_dir / img_name
            txt_path = pages_dir / txt_name

            with Image.open(tiff_path) as im:
                gray = im.convert("L")
                gray.save(img_path, format="JPEG", quality=92)
                width, height = gray.size

            txt_path.write_bytes((truth + "\n").encode("utf-8"))
            nlines = sum(1 for line in truth.splitlines() if line.strip())
            total_chars += len(truth)
            total_lines += nlines

            slug = title.replace(" ", "_")
            ref_url = f"https://cs.wikisource.org/wiki/{slug}"

            rows.append(
                {
                    "stratum": STRATUM,
                    "track": "depth",
                    "source": SOURCE,
                    "cluster_id": CLUSTER_ID,
                    "page_id": pid,
                    "source_page": idx,
                    "source_reference": f"{title} (DjVu p.{pnum})",
                    "source_metadata_sha256": gt_sha,
                    "source_archive_sha256": djvu_sha,
                    "collection": WORK_TITLE,
                    "language": "Czech",
                    "script": "Latn",
                    "era": "1890 (late 19c Antiqua)",
                    "document_date": "1890",
                    "document_type": "printed poetry book",
                    "publication_city": "Prague",
                    "publication_country": "Czechia",
                    "kind": "19c Czech Antiqua letterpress poetry",
                    "item_url": ITEM_URL,
                    "image_url": image_url,
                    "reference_url": ref_url,
                    "licence": (
                        "Scan: 1890 edition on Wikimedia Commons (public domain). "
                        "Transcription: Czech Wikisource, CC BY-SA 4.0."
                    ),
                    "licence_permits_images": True,
                    "publish_image": False,
                    "convention": (
                        "1890 Czech spelling, punctuation, and verse lineation as transcribed; "
                        "poem titles kept; printed page numbers excluded; stanza breaks preserved "
                        "as blank lines; NFC Unicode."
                    ),
                    "contamination": (
                        "Public Wikisource text; a general model may have seen it. CHURRO-DS "
                        "overlap audit run at freeze; readers trained on Czech Wikisource "
                        "pages need a membership check before scoring."
                    ),
                    "width": width,
                    "height": height,
                    "image_sha256": sha256_file(img_path),
                    "truth_sha256": sha256_file(txt_path),
                    "truth_chars": len(truth),
                    "truth_lines": nlines,
                    "extraction_script_sha256": sha256_file(Path(__file__)),
                    "gt_quality": "wikisource-proofread-level-4",
                }
            )

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(
        f"Staged {len(rows)} pages to {stage_dir} "
        f"({total_chars} chars, {total_lines} non-empty lines); "
        f"source-pairs.jsonl sha256={sha256_file(pairs_path)}"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    stage(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
