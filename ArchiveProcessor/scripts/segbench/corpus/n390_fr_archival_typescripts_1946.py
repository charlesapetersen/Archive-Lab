#!/usr/bin/env python3
"""Deterministic builder for N390: Mid-20c French archival typescripts (1946).

Combines 11 proofread (q=3) onion-skin carbon-copy typescript pages from
Jean Britsch, "Rapport sur le coût de l'occupation allemande dans le domaine
aéronautique" (Ministère de l'Armement, Corps du Contrôle, 1946; Public Domain)
and 1 double-validated (q=4) letterhead typescript page from Air France,
"Lettre de la Direction Générale sur les rapports de la Société avec les
Autorités Allemandes d'occupation" (10 août 1946; Public Domain), both hosted on
French Wikisource / Wikimedia Commons.

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-archival-typescripts-1946/
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import time
import unicodedata
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image

STRATUM = "N390"
SOURCE = "fr-archival-typescripts-1946"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/archive-suite; archival research)"

BRITSCH_FILE = (
    "Jean Britsch - Rapport sur le coût de l'occupation allemande dans le domaine aéronautique, 1946.djvu"
)
AIRFR_FILE = (
    "Air France - Lettre de la Direction Générale sur les rapports de la Société avec les Autorités Allemandes d'occupation, 1946.djvu"
)

PAGES: list[tuple[str, str, int, str]] = [
    ("britsch_p04", BRITSCH_FILE, 4, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p06", BRITSCH_FILE, 6, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p07", BRITSCH_FILE, 7, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p09", BRITSCH_FILE, 9, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p10", BRITSCH_FILE, 10, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p12", BRITSCH_FILE, 12, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p13", BRITSCH_FILE, 13, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p16", BRITSCH_FILE, 16, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p17", BRITSCH_FILE, 17, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p18", BRITSCH_FILE, 18, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("britsch_p20", BRITSCH_FILE, 20, "https://fr.wikisource.org/wiki/Livre:Jean_Britsch_-_Rapport_sur_le_co%C3%BBt_de_l%27occupation_allemande_dans_le_domaine_a%C3%A9ronautique,_1946.djvu"),
    ("airfrance_p01", AIRFR_FILE, 1, "https://fr.wikisource.org/wiki/Livre:Air_France_-_Lettre_de_la_Direction_G%C3%A9n%C3%A9rale_sur_les_rapports_de_la_Soci%C3%A9t%C3%A9_avec_les_Autorit%C3%A9s_Allemandes_d%27occupation,_1946.djvu"),
]

DEFAULT_RAW_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n388-fr-typescript/raw"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/fr-archival-typescripts-1946"

BLOCK_TAGS = {
    "p", "div", "li", "ul", "ol", "tr", "table", "tbody", "thead",
    "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "hr", "center",
}


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def ensure_raw(raw_dir: pathlib.Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    for pid, fname, pg, _ in PAGES:
        wpath = raw_dir / f"{pid}.wiki.txt"
        hpath = raw_dir / f"{pid}.html"
        ipath = raw_dir / f"{pid}.jpg"
        mpath = raw_dir / f"{pid}.meta.json"
        if wpath.is_file() and hpath.is_file() and ipath.is_file() and mpath.is_file():
            continue
        title = f"Page:{fname}/{pg}"
        u = (
            "https://fr.wikisource.org/w/api.php?action=query&titles="
            + urllib.parse.quote(title)
            + "&prop=revisions&rvprop=content|ids|timestamp|user&rvslots=main&format=json"
        )
        data = _get_json(u)
        pdata = next(iter(data["query"]["pages"].values()))
        rev = pdata["revisions"][0]
        wpath.write_text(rev["slots"]["main"]["*"], encoding="utf-8")

        up = (
            "https://fr.wikisource.org/w/api.php?action=parse&page="
            + urllib.parse.quote(title)
            + "&prop=text&disabletoc=1&format=json"
        )
        pd = _get_json(up)
        hpath.write_text(pd["parse"]["text"]["*"], encoding="utf-8")

        ui = (
            "https://commons.wikimedia.org/w/api.php?action=query&titles="
            + urllib.parse.quote("File:" + fname)
            + f"&prop=imageinfo&iiprop=url|size&iiurlwidth=1280&iiurlparam=page{pg}-1280px&format=json"
        )
        idata = _get_json(ui)
        ii = next(iter(idata["query"]["pages"].values()))["imageinfo"][0]
        turl = ii.get("thumburl") or ii.get("url")
        img_bytes = _get_bytes(turl)
        ipath.write_bytes(img_bytes)

        meta = {
            "page_id": pid,
            "commons_file": fname,
            "page_number": pg,
            "wikisource_title": title,
            "revid": rev["revid"],
            "timestamp": rev["timestamp"],
            "user": rev["user"],
            "thumb_url": turl,
            "orig_width": ii.get("width"),
            "orig_height": ii.get("height"),
            "img_bytes": len(img_bytes),
        }
        mpath.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        time.sleep(0.5)


def extract_html_text(html_str: str) -> str:
    soup = BeautifulSoup(html_str, "html.parser")
    body = soup.select_one(".pagetext") or soup
    for el in body.select(".pagenum, .ws-noexport, .noprint, style, script, sup.reference"):
        el.decompose()

    chunks: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, NavigableString):
            chunks.append(str(node))
            return
        if not isinstance(node, Tag):
            return
        name = (node.name or "").lower()
        if name == "br":
            chunks.append("\n")
            return
        if name == "td" or name == "th":
            for c in node.children:
                walk(c)
            chunks.append(" ")
            return
        if name in BLOCK_TAGS:
            chunks.append("\n")
            for c in node.children:
                walk(c)
            chunks.append("\n")
            return
        for c in node.children:
            walk(c)

    walk(body)
    text = "".join(chunks)
    text = text.replace("\ufeff", "").replace("\u200b", "").replace("\xa0", " ")
    text = unicodedata.normalize("NFC", text)
    # Collapse spaces inside lines while preserving paragraph breaks
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    out: list[str] = []
    for ln in lines:
        if ln:
            out.append(ln)
        elif out and out[-1] != "":
            out.append("")
    # Strip trailing ProofreadPage continuation markers like "../.." if absent from prose? Keep verbatim what is printed.
    return "\n".join(out).strip()


def build_stage(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    ensure_raw(raw_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for pid, fname, pg, livre_url in PAGES:
        wikitext = (raw_dir / f"{pid}.wiki.txt").read_text(encoding="utf-8")
        assert ('level="3"' in wikitext) or ('level="4"' in wikitext), f"{pid} not q=3/4"
        qlevel = 4 if 'level="4"' in wikitext else 3

        html_str = (raw_dir / f"{pid}.html").read_text(encoding="utf-8")
        truth = extract_html_text(html_str)
        assert len(truth) >= 400, f"{pid} text too short ({len(truth)})"

        src_img = raw_dir / f"{pid}.jpg"
        meta = json.loads((raw_dir / f"{pid}.meta.json").read_text(encoding="utf-8"))

        out_pid = f"{STRATUM}-{pid}"
        img_name = f"{SOURCE}__{out_pid}.jpg"
        txt_name = f"{SOURCE}__{out_pid}.txt"
        img_path = pages_dir / img_name
        txt_path = pages_dir / txt_name

        im_bytes = src_img.read_bytes()
        img_path.write_bytes(im_bytes)
        txt_path.write_text(truth + "\n", encoding="utf-8")

        with Image.open(img_path) as im:
            w, h = im.size

        img_sha = hashlib.sha256(im_bytes).hexdigest()
        txt_sha = hashlib.sha256((truth + "\n").encode("utf-8")).hexdigest()

        title_short = (
            "Jean Britsch, Rapport sur le coût de l'occupation allemande dans le domaine aéronautique (Ministère de l'Armement, 1946)"
            if pid.startswith("britsch")
            else "Air France, Lettre de la Direction Générale sur les rapports de la Société avec les Autorités Allemandes d'occupation (10 août 1946)"
        )
        ref_url = "https://fr.wikisource.org/wiki/" + urllib.parse.quote(meta["wikisource_title"].replace(" ", "_"), safe=":(),/-")
        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": out_pid,
                "pdf_page": pg,
                "image_file": f"pages/{img_name}",
                "truth_file": f"pages/{txt_name}",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "width": w,
                "height": h,
                "truth_chars": len(truth),
                "truth_lines": len([ln for ln in truth.splitlines() if ln.strip()]),
                "image_url": meta["thumb_url"],
                "item_url": livre_url,
                "reference_url": ref_url,
                "ws_qlevel": qlevel,
                "ws_revid": meta["revid"],
                "ws_user": meta["user"],
                "ws_timestamp": meta["timestamp"],
                "language": "French",
                "script": "Latn",
                "document_date": "1946",
                "era": "1946 post-Liberation French archival/ministerial typescripts",
                "era_bucket": "1900_present",
                "kind": "Mid-20c French archival typescript / carbon copy (1946 ministerial report & Air France confidential letter)",
                "document_type": (
                    "Onion-skin carbon-copy typescript with verso bleed-through, underlined headings, and footnotes"
                    if pid.startswith("britsch")
                    else "Letterhead archival typescript with CONFIDENTIELLE stamp, faded ribbon, and pencil marks"
                ),
                "publication_city": "Paris",
                "publication_country": "France",
                "collection": f"French Wikisource / Wikimedia Commons ({title_short})",
                "contamination": (
                    "CHURRO-DS cbeaba69 clean (18,275 French records; 0 metadata hits, 0/842 passage hits, "
                    "0/99,491 exact image SHA-256 hits, 0/28,080 held-out perceptual matches, 0/66 intradraw matches, "
                    "0 manifest duplicates; see N390-churro-audit.json)."
                ),
                "licence": "Public Domain (1946 official French archival documents; fr.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "French Wikisource ProofreadPage q=3/q=4 human-verified transcriptions rendered via action=parse "
                    "(.pagetext body only; running ProofreadPage header/footer chrome excluded); NFC-normalized; "
                    "original 1946 spelling, capitalization, accents, and punctuation preserved."
                ),
                "data_source": (
                    f"{title_short} (Wikimedia Commons DjVu, Public Domain). "
                    f"Ground truth extracted deterministically by n390_fr_archival_typescripts_1946.py from "
                    f"fr.wikisource ProofreadPage q={qlevel} revision {meta['revid']}."
                ),
            }
        )

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Staged {len(rows)} pages under {stage_dir}")
    print(f"Total chars: {sum(r['truth_chars'] for r in rows)}")
    print(f"source-pairs.jsonl sha256: {hashlib.sha256(pairs_path.read_bytes()).hexdigest()}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=pathlib.Path, default=DEFAULT_RAW_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
