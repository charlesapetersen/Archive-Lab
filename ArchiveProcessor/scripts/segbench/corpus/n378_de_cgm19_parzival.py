#!/usr/bin/env python3
"""Deterministic extractor for N378 — BSB Munich Cgm 19 (Parzival Hs. G, ~1250).

Source:
  DHBern/parzival-digitalfaksimile-cgm19 (University of Bern Data Science Lab
  archival release of Michael Stolz et al., *Die Münchner Wolfram-Handschrift
  Cgm 19*, DOI 10.24894/978-3-7965-4223-7).

Tier:
  Tier 2 (`external-human-unreviewed`), `publish_image=false`.

Selection:
  12 undamaged, full-3-column Gothic Textualis parchment folios spanning
  Books II–VII of Wolfram von Eschenbach's *Parzival* (fols. 8v, 9r, 11v,
  12v, 14r, 17v, 19v, 23r, 26r, 26v, 27v, 29v; 2,583 lines, 73,524 chars).
  Every folio has 0 `unl`/`rasur`/damage spans and 0 `d` (deleted) spans.
  `span.k` (uncorrected scribal reading replaced by an in-manuscript
  correction `span.sr`) is dropped; `span.sr` (with interlinear `>`/`<`
  markers stripped) is kept so the transcription matches the final corrected
  text readable on the parchment. `span.rundeKlammern` CSS pseudo-elements
  add `(` and `)` only visually, so the raw DOM expanded letters are kept
  (6–13 abbreviated words per page, <1.5%).
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

from bs4 import BeautifulSoup
from PIL import Image

STRATUM = "N378"
SOURCE = "bsb-cgm19-parzival"
REPO_RAW = "https://raw.githubusercontent.com/DHBern/parzival-digitalfaksimile-cgm19/master"
SELECTED_FOLIOS = [
    "008v", "009r", "011v", "012v", "014r", "017v",
    "019v", "023r", "026r", "026v", "027v", "029v",
]
CONTAMINATION_NOTE = (
    "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, "
    "23,382 German records, fast index, 70.98 MB RSS): 0/575 passage hits, "
    "0/99,491 exact image SHA-256 hits, 0/28,080 held-out perceptual matches "
    "(0 borderline), 0/66 intradraw matches (4 expected same-layout borderline), "
    "0 manifest duplicates. Note: CHURRO-DS contains 47 metadata hits for the "
    "different manuscript witness parzival/d-* (St. Gallen, Cod. Sang. 857, Hs. D) "
    "and 86 generic text hits; BSB Munich Cgm 19 (Hs. G) has 0 metadata hits, "
    "0 passage hits, and 0 image/perceptual hits."
)
CONVENTION_NOTE = (
    "Diplomatic UTF-8 transcription from DHBern/parzival-digitalfaksimile-cgm19 "
    "HTML (g_ii.html–g_vii.html), NFC-normalized. Inline verse numbers (span.versnr) "
    "and uncorrected readings superseded by scribal corrections (span.k) are "
    "dropped; scribal corrections (span.sr) are kept with interlinear '>'/'<' "
    "markers removed. CSS-pseudo-element parentheses on span.rundeKlammern are "
    "absent from the raw DOM text, leaving expanded abbreviations (6–13 per "
    "page, <1.5%). Pipe line-break markers ('|') are split into separate lines. "
    "Original-script medieval German Unicode (incl. U+036E combining small v, "
    "U+00E6 æ, U+0307, U+0302, U+0366, U+0364) preserved."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def draw_digest(rows: list[dict]) -> str:
    encoded = sorted(
        json.dumps(row, sort_keys=True, separators=(",", ":")) for row in rows
    )
    return hashlib.sha256("\n".join(encoded).encode("utf-8")).hexdigest()


def parse_folios(html_dir: Path, folios: list[str]) -> tuple[dict[str, list[str]], dict[str, dict]]:
    wanted = set(folios)
    by_folio: dict[str, list[str]] = defaultdict(list)
    meta: dict[str, dict] = defaultdict(lambda: {"verses": [], "cols": [], "book": ""})

    for fn in sorted(html_dir.glob("*.html")):
        base = fn.name
        soup = BeautifulSoup(fn.read_text(encoding="utf-8", errors="replace"), "html.parser")
        cur_folio = None
        for el in soup.find_all(["span", "div"]):
            cls = el.get("class") or []
            if el.name == "span" and "seitenangabe" in cls:
                txt = el.get_text(strip=True)
                m = re.search(r"Bl\.\s*(\d+)([rv])([abc])", txt)
                if m:
                    cur_folio = f"{int(m.group(1)):03d}{m.group(2)}"
                    if cur_folio in wanted:
                        if txt not in meta[cur_folio]["cols"]:
                            meta[cur_folio]["cols"].append(txt)
                        meta[cur_folio]["book"] = base
            elif el.name == "div" and "vers" in cls and cur_folio in wanted:
                vn_el = el.find("span", class_="versnr")
                vn = vn_el.get_text(strip=True) if vn_el else ""
                if vn:
                    meta[cur_folio]["verses"].append(vn)
                parts = []
                for child in el.children:
                    if getattr(child, "name", None) == "span":
                        scls = child.get("class") or []
                        if "versnr" in scls or "k" in scls:
                            continue
                        t = child.get_text()
                        if "sr" in scls:
                            t = t.replace(">", "").replace("<", "")
                        parts.append(t)
                    else:
                        parts.append(child.get_text() if hasattr(child, "get_text") else str(child))
                joined = "".join(parts).replace("\xa0", " ").strip()
                if not joined:
                    continue
                for sub in joined.split("|"):
                    sub = re.sub(r"\s+", " ", sub).strip()
                    if sub:
                        by_folio[cur_folio].append(sub)
    return by_folio, meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1-cgm19",
    )
    ap.add_argument(
        "--kept-primary",
        type=Path,
        default=Path.home() / "Models/archive-suite/bench-corpus/extension-v1/kept" / STRATUM,
    )
    ap.add_argument(
        "--kept-backup",
        type=Path,
        default=Path("/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept") / STRATUM,
    )
    args = ap.parse_args()

    html_dir = args.cache_dir / "html"
    img_dir = args.cache_dir / "imgs"
    by_folio, meta = parse_folios(html_dir, SELECTED_FOLIOS)

    script_sha = sha256_bytes(Path(__file__).read_bytes())

    pages_out = args.kept_primary / "pages"
    pages_out.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    source_pairs = []
    total_lines = 0
    total_chars = 0

    for fol in SELECTED_FOLIOS:
        src_img = img_dir / f"G{fol}.jpg"
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing image: {src_img}")
        page_id = f"{STRATUM}-G{fol}"
        dst_img = pages_out / f"{page_id}.jpg"
        dst_txt = pages_out / f"{page_id}.txt"

        shutil.copy2(src_img, dst_img)
        img_bytes = dst_img.read_bytes()
        img_sha = sha256_bytes(img_bytes)
        with Image.open(dst_img) as im:
            width, height = im.size

        lines = by_folio[fol]
        text = unicodedata.normalize("NFC", "\n".join(lines))
        txt_bytes = text.encode("utf-8")
        dst_txt.write_bytes(txt_bytes)
        txt_sha = sha256_bytes(txt_bytes)

        verses = meta[fol]["verses"]
        vrange = f"{verses[0]}–{verses[-1]}" if verses else ""
        html_file = meta[fol]["book"]
        img_url = f"{REPO_RAW}/www/GBilder/G150/G{fol}.jpg"
        ref_url = f"{REPO_RAW}/www/Daten/Transkriptionen/{html_file}"

        total_lines += len(lines)
        total_chars += len(text)

        manifest_rows.append({
            "collection": "Bayerische Staatsbibliothek München, Cgm 19 (via DHBern archival release, DOI 10.24894/978-3-7965-4223-7)",
            "contamination": CONTAMINATION_NOTE,
            "convention": CONVENTION_NOTE,
            "data_source": (
                "Wolfram von Eschenbach, Parzival, München, Bayerische Staatsbibliothek, "
                "Cgm 19 (Hs. G, mid-13th century, ~1250), Gothic Textualis parchment codex. "
                "Diplomatic transcriptions and digital facsimile plates from "
                "DHBern/parzival-digitalfaksimile-cgm19 (Michael Stolz et al., Parzival-Projekt "
                "Universität Bern, DOI 10.24894/978-3-7965-4223-7), extracted deterministically "
                "by n378_de_cgm19_parzival.py."
            ),
            "document_date": "c. 1250",
            "document_type": "Mid-13th century Middle High German 3-column Gothic Textualis parchment codex with illuminated initials",
            "era": "Mid-13th century (~1250)",
            "era_bucket": "1000_1499",
            "folio": fol,
            "height": height,
            "image_sha256": img_sha,
            "image_url": img_url,
            "item_url": "https://github.com/DHBern/parzival-digitalfaksimile-cgm19",
            "kind": "13th-century Middle High German Textualis parchment codex (BSB Cgm 19, Parzival Hs. G)",
            "language": "German",
            "language_iso": "gmh",
            "licence": "Archival open research release (University of Bern / BSB München, DOI 10.24894/978-3-7965-4223-7; images not redistributed)",
            "licence_permits_images": False,
            "page_id": page_id,
            "publication_city": "Munich",
            "publication_country": "Germany",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Latn",
            "source": SOURCE,
            "source_filename": f"G{fol}.jpg",
            "stratum": STRATUM,
            "truth_chars": len(text),
            "truth_lines": len(lines),
            "truth_sha256": txt_sha,
            "verse_range": vrange,
            "width": width,
            "work_url": "https://doi.org/10.24894/978-3-7965-4223-7",
        })
        source_pairs.append({
            "source": SOURCE,
            "page_id": page_id,
            "folio": fol,
            "verse_range": vrange,
            "columns": meta[fol]["cols"],
            "image": f"pages/{page_id}.jpg",
            "image_sha256": img_sha,
            "gt_file": f"pages/{page_id}.txt",
            "truth_sha256": txt_sha,
            "lines": len(lines),
            "chars": len(text),
            "source_url": img_url,
            "reference_url": ref_url,
        })

    digest = draw_digest(manifest_rows)
    (args.kept_primary / "manifest_rows.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )
    (args.kept_primary / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )
    summary = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(manifest_rows),
        "lines": total_lines,
        "chars": total_chars,
        "draw_sha256": digest,
        "script_sha256": script_sha,
    }
    (args.kept_primary / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Mirror to backup volume if mounted
    backup_parent = args.kept_backup.parent
    mirrored = False
    if backup_parent.is_dir():
        args.kept_backup.mkdir(parents=True, exist_ok=True)
        (args.kept_backup / "pages").mkdir(parents=True, exist_ok=True)
        for src in sorted(args.kept_primary.rglob("*")):
            if src.is_file():
                rel = src.relative_to(args.kept_primary)
                dst = args.kept_backup / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        mirrored = True

    summary["mirrored_to_backup"] = mirrored
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
