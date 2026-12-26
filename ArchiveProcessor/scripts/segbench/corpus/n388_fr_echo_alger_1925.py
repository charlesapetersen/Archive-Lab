#!/usr/bin/env python3
"""Deterministic extractor for N388: L'Écho d'Alger feuilleton (18 Nov – 27 Dec 1925).

Fetches double-validated (q=4) ProofreadPage wikitext from French Wikisource and
renders 12 single-column newspaper pages from the Wikimedia Commons RetroNews/BnF
DjVu (Public Domain, Algiers, French Algeria). Writes staged pages/ and
source-pairs.jsonl under ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-echo-alger-1925/.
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

STRATUM = "N388"
SOURCE = "fr-echo-alger-1925"
WS_FILENAME = "Magog - L'homme qui devint gorille, publié dans l'Écho d'Alger du 18 nov au 27 déc 1925.djvu"
DJVU_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/c/c9/"
    "Magog_-_L%27homme_qui_devint_gorille%2C_publi%C3%A9_dans_l%27%C3%89cho_d%27Alger_du_18_nov_au_27_d%C3%A9c_1925.djvu"
)
ITEM_URL = (
    "https://fr.wikisource.org/wiki/"
    "Livre:Magog_-_L%27homme_qui_devint_gorille,_publi%C3%A9_dans_l%27%C3%89cho_d%27Alger_du_18_nov_au_27_d%C3%A9c_1925.djvu"
)
CHOSEN_PAGES = [15, 16, 17, 18, 21, 27, 28, 30, 35, 39, 40, 42]
DEFAULT_FETCH_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/fr-echo-alger-1925"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/fr-echo-alger-1925"
MAX_HEIGHT = 1600
USER_AGENT = "ArchiveSuiteBench/1.0 (https://github.com/cp1/archive-suite)"


def clean_wikitext(raw: str) -> str:
    """Extract literal printed text from French Wikisource ProofreadPage wikitext.

    For {{corr|printed|corrected}}, retains the first argument (printed text)
    so the ground truth matches the scanned newspaper column rather than
    editorial corrections.
    """
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S).strip()
    body = re.sub(r"<nowiki\s*/>", "", body)
    body = re.sub(r"\{\{corr\|([^|}]*)\|[^}]*\}\}", r"\1", body)
    body = re.sub(r"\{\{tiret\|([^|}]*)\|[^}]*\}\}", r"\1-", body)
    body = re.sub(r"\{\{tiret2\|[^|}]*\|([^}]*)\}\}", r"\1", body)
    body = re.sub(r"\{\{M\.\|([^}]*)\}\}", r"M. \1", body)
    body = re.sub(r"\{\{Mme\|([^}]*)\}\}", r"Mme \1", body)
    body = re.sub(r"\{\{Mlle\|([^}]*)\}\}", r"Mlle \1", body)
    body = body.replace("'''", "").replace("''", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in body.splitlines()]
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    assert "{{" not in text and "}}" not in text, f"leftover template in cleaned text: {text[:200]!r}"
    return unicodedata.normalize("NFC", text)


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
    djvu_path = fetch_dir / "echo_alger_1925.djvu"
    if not djvu_path.is_file():
        fetch_dir.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(DJVU_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            djvu_path.write_bytes(resp.read())
    djvu_sha256 = hashlib.sha256(djvu_path.read_bytes()).hexdigest()

    cache_json = fetch_dir / "ws_pages.json"
    if cache_json.is_file():
        loaded = json.loads(cache_json.read_text(encoding="utf-8"))
        all_pages = {int(k): v for k, v in loaded.items()}
    else:
        all_pages = fetch_wikitext(CHOSEN_PAGES)
        cache_json.write_text(json.dumps({str(k): v for k, v in all_pages.items()}, ensure_ascii=False, indent=2), encoding="utf-8")

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for pnum in CHOSEN_PAGES:
        p = all_pages[pnum]
        raw = p["raw"]
        assert 'level="4"' in raw, f"page {pnum} is not q=4"
        truth = clean_wikitext(raw)
        pid = f"{STRATUM}-p{pnum:03d}"
        img_name = f"{SOURCE}__{pid}.jpg"
        txt_name = f"{SOURCE}__{pid}.txt"
        img_path = pages_dir / img_name
        txt_path = pages_dir / txt_name

        if refresh_images or not img_path.is_file():
            ppm = fetch_dir / f"render_{pnum:03d}.ppm"
            subprocess.run(
                ["ddjvu", "-format=ppm", f"-page={pnum}", f"-size={MAX_HEIGHT}x{MAX_HEIGHT}", str(djvu_path), str(ppm)],
                check=True,
            )
            im = Image.open(ppm).convert("RGB")
            im.save(img_path, format="JPEG", quality=92)
            ppm.unlink(missing_ok=True)
        else:
            im = Image.open(img_path)

        txt_path.write_text(truth + "\n", encoding="utf-8")
        img_sha = hashlib.sha256(img_path.read_bytes()).hexdigest()
        txt_sha = hashlib.sha256(txt_path.read_bytes()).hexdigest()
        w, h = im.size
        ref_url = f"https://fr.wikisource.org/wiki/Page:{urllib.parse.quote(WS_FILENAME)}/{pnum}"

        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": pid,
                "pdf_page": pnum,
                "printed_page": pnum - 1,
                "image_file": f"pages/{img_name}",
                "truth_file": f"pages/{txt_name}",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "width": w,
                "height": h,
                "truth_chars": len(truth),
                "truth_lines": len([ln for ln in truth.splitlines() if ln.strip()]),
                "source_pdf_sha256": djvu_sha256,
                "image_url": DJVU_URL,
                "item_url": ITEM_URL,
                "reference_url": ref_url,
                "ws_qlevel": 4,
                "ws_revid": p["revid"],
                "ws_user": p["user"],
                "ws_timestamp": p["timestamp"],
                "language": "French",
                "script": "Latn",
                "document_date": "1925-11",
                "era": "1925 Francophone colonial newspaper (L'Écho d'Alger, Algiers, French Algeria)",
                "era_bucket": "1900_present",
                "kind": "20th-century Francophone colonial daily newspaper column (degraded newsprint/microfilm scan, serialized feuilleton)",
                "document_type": "Printed colonial daily newspaper column (single-column degraded grayscale newsprint/microfilm, uneven inking, bleed-through)",
                "publication_city": "Algiers",
                "publication_country": "Algeria",
                "collection": "French Wikisource / Wikimedia Commons (RetroNews/BnF copy — L'Écho d'Alger, 18 Nov – 27 Dec 1925)",
                "contamination": (
                    "CHURRO-DS cbeaba69 clean (18,275 French records; 0 metadata hits, 705 unrelated text hits, "
                    "0/727 passage hits, 0/99,491 exact image SHA-256 hits, 0/28,080 held-out perceptual matches, "
                    "0/66 intradraw matches, 0 manifest duplicates; see N388-churro-audit.json)."
                ),
                "licence": "Public Domain (1925 newspaper; fr.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "French Wikisource ProofreadPage q=4 (double-validated) prose; {{corr|printed|corrected}} resolved "
                    "to printed text (first argument) so ground truth matches the scan; {{tiret}}/{{tiret2}} resolved "
                    "to page-boundary hyphenated fragments; {{M.}}/{{Mme}}/{{Mlle}} expanded; NFC-normalized."
                ),
                "data_source": (
                    "H.-J. Magog, 'L'homme qui devint gorille...', serialized in L'Écho d'Alger "
                    "(Algiers, French Algeria, 18 Nov – 27 Dec 1925; RetroNews/BnF copy on Wikimedia Commons). "
                    f"Ground truth extracted deterministically by n388_fr_echo_alger_1925.py from fr.wikisource ProofreadPage q=4 revision {p['revid']}."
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
