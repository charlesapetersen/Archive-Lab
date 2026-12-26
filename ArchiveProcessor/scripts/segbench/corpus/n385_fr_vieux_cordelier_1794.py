#!/usr/bin/env python3
"""Deterministic extractor for N385: Le Vieux Cordelier, No. 5 (1793-12-25 / 5 Nivose an II).

Fetches double-validated (q=4) ProofreadPage wikitext from French Wikisource and
renders 12 single-column octavo letterpress pages from the Wikimedia Commons
BnF Gallica PDF (Public Domain). Writes staged pages/ and source-pairs.jsonl
under ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-vieux-cordelier-1794/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import unicodedata
import urllib.parse
import urllib.request

from PIL import Image

STRATUM = "N385"
SOURCE = "fr-vieux-cordelier-n5-1794"
WS_FILENAME = "Desmoulins, Camille - Le Vieux cordelier (n°5).pdf"
PDF_URL = "https://upload.wikimedia.org/wikipedia/commons/a/ad/Desmoulins%2C_Camille_-_Le_Vieux_cordelier_%28n%C2%B05%29.pdf"
ITEM_URL = "https://fr.wikisource.org/wiki/Livre:Desmoulins,_Camille_-_Le_Vieux_cordelier_(n%C2%B05).pdf"
CHOSEN_PAGES = [4, 9, 11, 14, 17, 20, 23, 27, 30, 33, 39, 41]
DEFAULT_FETCH_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/fr-rev-check"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/fr-vieux-cordelier-1794"
MAX_HEIGHT = 1600
USER_AGENT = "ArchiveSuiteBench/1.0 (https://github.com/cp1/archive-suite)"


def clean_wikitext(raw: str) -> tuple[str, int | None]:
    m_nr = re.search(r"\{\{nr\|\|?\(?(\d+)\)?\}\}", raw)
    printed_page = int(m_nr.group(1)) if m_nr else None
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S).strip()
    body = re.sub(r"<nowiki\s*/>", "", body)
    body = body.replace("'''", "").replace("''", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in body.splitlines()]
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return unicodedata.normalize("NFC", text), printed_page


def fetch_wikitext(pages: list[int]) -> dict[int, dict]:
    result: dict[int, dict] = {}
    for start in range(0, len(pages), 20):
        chunk = pages[start : start + 20]
        titles = "|".join(f"Page:{WS_FILENAME}/{p}" for p in chunk)
        params = {
            "action": "query",
            "prop": "revisions",
            "titles": titles,
            "rvprop": "ids|timestamp|user|content",
            "rvslots": "main",
            "format": "json",
        }
        url = "https://fr.wikisource.org/w/api.php?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for pinfo in data["query"]["pages"].values():
            if "missing" in pinfo:
                continue
            pnum = int(pinfo["title"].rsplit("/", 1)[1])
            rev = pinfo["revisions"][0]
            raw = rev["slots"]["main"]["*"]
            result[pnum] = {
                "pdf_page": pnum,
                "revid": rev["revid"],
                "user": rev["user"],
                "timestamp": rev["timestamp"],
                "raw": raw,
            }
    return result


def build_stage(fetch_dir: pathlib.Path, stage_dir: pathlib.Path, *, refresh_images: bool = False) -> None:
    pdf_path = fetch_dir / "vc5.pdf"
    if not pdf_path.is_file():
        fetch_dir.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(PDF_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            pdf_path.write_bytes(resp.read())
    pdf_sha256 = hashlib.sha256(pdf_path.read_bytes()).hexdigest()

    cache_json = fetch_dir / "vc5_all_pages.json"
    if cache_json.is_file():
        all_pages = {p["pdf_page"]: p for p in json.loads(cache_json.read_text(encoding="utf-8"))}
    else:
        all_pages = fetch_wikitext(CHOSEN_PAGES)

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for pnum in CHOSEN_PAGES:
        p = all_pages[pnum]
        raw = p["raw"]
        assert 'level="4"' in raw, f"page {pnum} is not q=4"
        truth, printed_page = clean_wikitext(raw)
        pid = f"{STRATUM}-p{pnum:03d}"
        img_name = f"{SOURCE}__{pid}.jpg"
        txt_name = f"{SOURCE}__{pid}.txt"
        img_path = pages_dir / img_name
        txt_path = pages_dir / txt_name

        if refresh_images or not img_path.is_file():
            tmp_prefix = fetch_dir / f"render_{pnum}"
            subprocess.run(
                ["pdftoppm", "-png", "-r", "120", "-f", str(pnum), "-l", str(pnum), str(pdf_path), str(tmp_prefix)],
                check=True,
            )
            png_file = next(fetch_dir.glob(f"render_{pnum}-*.png"))
            im = Image.open(png_file).convert("RGB")
            if im.height > MAX_HEIGHT:
                new_w = round(im.width * MAX_HEIGHT / im.height)
                im = im.resize((new_w, MAX_HEIGHT), Image.Resampling.LANCZOS)
            im.save(img_path, format="JPEG", quality=90)
            png_file.unlink()
        else:
            im = Image.open(img_path)

        txt_path.write_text(truth + "\n", encoding="utf-8")
        img_bytes = img_path.read_bytes()
        txt_bytes = txt_path.read_bytes()
        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": pid,
                "pdf_page": pnum,
                "printed_page": printed_page,
                "image_file": f"pages/{img_name}",
                "truth_file": f"pages/{txt_name}",
                "image_sha256": hashlib.sha256(img_bytes).hexdigest(),
                "truth_sha256": hashlib.sha256(txt_bytes).hexdigest(),
                "width": im.width,
                "height": im.height,
                "truth_chars": len(truth),
                "truth_lines": len([ln for ln in truth.splitlines() if ln.strip()]),
                "source_pdf_sha256": pdf_sha256,
                "image_url": PDF_URL,
                "item_url": ITEM_URL,
                "reference_url": f"https://fr.wikisource.org/wiki/Page:Desmoulins,_Camille_-_Le_Vieux_cordelier_(n%C2%B05).pdf/{pnum}",
                "ws_qlevel": 4,
                "ws_revid": p["revid"],
                "ws_user": p["user"],
                "ws_timestamp": p["timestamp"],
                "language": "French",
                "script": "Latn",
                "document_date": "1793-12-25",
                "era": "1793-12-25 (5 Nivôse an II) French Revolutionary pamphlet",
                "era_bucket": "1750_1900",
                "kind": "18th-century French Revolutionary pamphlet/journal (original an II letterpress, archaic -oit spelling)",
                "document_type": "Printed Revolutionary political pamphlet/journal (single-column octavo, italic emphasis, foxed rag paper with verso bleed-through)",
                "publication_city": "Paris",
                "publication_country": "France",
                "collection": "French Wikisource / Wikimedia Commons (BnF Gallica copy — Le Vieux Cordelier, No. 5, an II / Dec 1793)",
                "contamination": (
                    "CHURRO-DS cbeaba69 clean (18,275 French records; 0 metadata hits, 481 unrelated text hits, "
                    "0/560 passage hits, 0/99,491 exact image SHA-256 hits, 0/28,080 held-out perceptual matches, "
                    "0/66 intradraw matches, 0 manifest duplicates; see N385-churro-audit.json)."
                ),
                "licence": "Public Domain (1793 publication; fr.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "publish_image": False,
                "convention": "French Wikisource ProofreadPage q=4 (double-validated) zero-template prose; running page number in <noinclude>{{nr||...}}</noinclude> excluded; wikisource '' italic markup stripped; NFC-normalized; original 1793 spelling (-oit imperfects, punctuation) preserved.",
                "data_source": (
                    "Camille Desmoulins, Le Vieux Cordelier, No. 5 (5 Nivôse an II / 25 Dec 1793; "
                    "BnF Gallica copy on Wikimedia Commons, Public Domain). Ground truth extracted "
                    f"deterministically by n385_fr_vieux_cordelier_1794.py from fr.wikisource ProofreadPage q=4 revision {p['revid']}."
                ),
            }
        )

    sp = stage_dir / "source-pairs.jsonl"
    sp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"Staged {len(rows)} pages ({sum(r['truth_chars'] for r in rows)} chars) to {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch-dir", type=pathlib.Path, default=DEFAULT_FETCH_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    ap.add_argument("--refresh-images", action="store_true")
    args = ap.parse_args()
    build_stage(args.fetch_dir, args.stage_dir, refresh_images=args.refresh_images)


if __name__ == "__main__":
    main()
