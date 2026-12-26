#!/usr/bin/env python3
"""Deterministic extractor for N387: Paul et Virginie (P. Didot l'Aine, Paris, 1806).

Fetches double-validated (q=4) zero-template, quote-free, ellipsis-free
ProofreadPage wikitext from French Wikisource and renders 12 single-column
Didot-type letterpress pages from the Wikimedia Commons BnF Gallica DjVu
(bpt6k1063752, Public Domain). Writes staged pages/ and source-pairs.jsonl
under ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-paul-virginie-1806/.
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

STRATUM = "N387"
SOURCE = "fr-paul-virginie-didot-1806"
WS_FILENAME = "Bernardin de Saint-Pierre - Paul et Virginie, Didot, 1806.djvu"
DJVU_URL = "https://upload.wikimedia.org/wikipedia/commons/2/29/Bernardin_de_Saint-Pierre_-_Paul_et_Virginie%2C_Didot%2C_1806.djvu"
ITEM_URL = "https://fr.wikisource.org/wiki/Livre:Bernardin_de_Saint-Pierre_-_Paul_et_Virginie,_Didot,_1806.djvu"
CHOSEN_PAGES = [96, 100, 116, 124, 128, 160, 164, 168, 180, 188, 232, 236]
DEFAULT_FETCH_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/fr-didot-1806"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/fr-paul-virginie-1806"
MAX_HEIGHT = 1600
USER_AGENT = "ArchiveSuiteBench/1.0 (https://github.com/cp1/archive-suite)"


def clean_wikitext(raw: str) -> tuple[str, str | None]:
    m_nr = re.search(r"\{\{nr\|([^}]*)\}\}", raw)
    printed_page = None
    if m_nr:
        parts = m_nr.group(1).split("|")
        # Even: {{nr|12|PAUL|}}, Odd: {{nr||ET VIRGINIE|43}}, Preamble: {{nr||{{sc|( lxxx )}}|}}
        cand = next((p.strip() for p in (parts[0], parts[2] if len(parts) > 2 else "", parts[1] if len(parts) > 1 else "") if p.strip()), None)
        if cand:
            printed_page = re.sub(r"\{\{sc\|([^}]+)\}\}", r"\1", cand).strip()
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S).strip()
    body = re.sub(r"<nowiki\s*/>", "", body)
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
    djvu_path = fetch_dir / "paul_et_virginie_didot_1806.djvu"
    if not djvu_path.is_file():
        fetch_dir.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(DJVU_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            djvu_path.write_bytes(resp.read())
    djvu_sha256 = hashlib.sha256(djvu_path.read_bytes()).hexdigest()

    cache_json = fetch_dir / "pv_candidates.json"
    if cache_json.is_file():
        cached = json.loads(cache_json.read_text(encoding="utf-8"))
        all_pages = {int(k): v for k, v in cached.items() if int(k) in CHOSEN_PAGES}
        missing = [p for p in CHOSEN_PAGES if p not in all_pages]
        if missing:
            all_pages.update(fetch_wikitext(missing))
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
        assert "{{" not in truth and "}}" not in truth, f"page {pnum} has leftover template"
        assert "«" not in truth and "…" not in truth, f"page {pnum} has quote/ellipsis artifact"
        pid = f"{STRATUM}-p{pnum:03d}"
        img_name = f"{SOURCE}__{pid}.jpg"
        txt_name = f"{SOURCE}__{pid}.txt"
        img_path = pages_dir / img_name
        txt_path = pages_dir / txt_name

        if refresh_images or not img_path.is_file():
            ppm_path = fetch_dir / f"render_{pnum}.ppm"
            subprocess.run(
                ["ddjvu", "-format=ppm", f"-page={pnum}", str(djvu_path), str(ppm_path)],
                check=True,
            )
            im = Image.open(ppm_path).convert("RGB")
            if im.height > MAX_HEIGHT:
                new_w = round(im.width * MAX_HEIGHT / im.height)
                im = im.resize((new_w, MAX_HEIGHT), Image.Resampling.LANCZOS)
            im.save(img_path, format="JPEG", quality=92)
            ppm_path.unlink()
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
                "source_djvu_sha256": djvu_sha256,
                "image_url": DJVU_URL,
                "item_url": ITEM_URL,
                "reference_url": f"https://fr.wikisource.org/wiki/Page:{urllib.parse.quote(WS_FILENAME, safe='(),')}/{pnum}",
                "ws_qlevel": 4,
                "ws_revid": p["revid"],
                "ws_user": p["user"],
                "ws_timestamp": p["timestamp"],
                "language": "French",
                "script": "Latn",
                "document_date": "1806",
                "era": "Early 19c French Didot-type literary edition (Paris: P. Didot l'Aîné, 1806)",
                "era_bucket": "1750_1900",
                "kind": "19c French Didot-type literary printed book (archaic -oit spelling)",
                "document_type": "Printed literary book (single-column quarto, Pierre Didot l'Aîné serif typography, BnF Gallica scan)",
                "publication_city": "Paris",
                "publication_country": "France",
                "collection": "French Wikisource / Wikimedia Commons (BnF Gallica bpt6k1063752 — Paul et Virginie, P. Didot l'Aîné, 1806)",
                "contamination": (
                    "CHURRO-DS cbeaba69 clean (18,275 French records; 0 metadata hits on work-specific regex, "
                    "856 unrelated text hits, 0/577 passage hits, 0/99,491 exact image SHA-256 hits, "
                    "0/28,080 held-out perceptual matches, 0/66 intradraw matches, 0 manifest duplicates; "
                    "see N387-churro-audit.json)."
                ),
                "licence": "Public Domain (1806 publication; fr.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "French Wikisource ProofreadPage q=4 (double-validated) zero-template, quote-free, "
                    "ellipsis-free prose; running header in <noinclude>{{nr|...}}</noinclude> excluded; "
                    "NFC-normalized; original 1806 spelling (-oit imperfects, punctuation) preserved."
                ),
                "data_source": (
                    "Jacques-Henri Bernardin de Saint-Pierre, Paul et Virginie (Paris: P. Didot l'Aîné, 1806; "
                    "BnF Gallica bpt6k1063752, Wikimedia Commons Public Domain). Ground truth extracted "
                    f"deterministically by n387_fr_paul_virginie_1806.py from fr.wikisource ProofreadPage q=4 revision {p['revid']}."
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
