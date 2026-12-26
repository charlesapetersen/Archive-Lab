#!/usr/bin/env python3
"""Deterministic builder for N405: Louis Meigret, Defenses (1550) microform.

Freezes 12 proofread (q=3) single-column Renaissance French pages from
Louis Meigret, "Defenses de Louis Meigret touchant son orthographe françoeze"
(Paris: Chrestien Wechel, 1550; University of Ottawa microfiche / IA
fre_b2063628; Public Domain) hosted on French Wikisource / Wikimedia Commons.

Preserves Meigret's diplomatic 1550 reformed phonetic French orthography
(long-s ſ, e-ogonek ę, c-ogonek c̨, high-stroke l ꝉ, -us modifier ꝰ, nasal
tildes ã/ẽ/ĩ/õ/ũ, acute accents í/ó/ę́). Genuine bitonal microform scan with
thick black frame borders, adjacent page edge bleed, speckle, and broken ink.

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-meigret-1550-microform/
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

STRATUM = "N405"
SOURCE = "fr-meigret-1550-microform"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival research)"

COMMONS_FILE = (
    "Défenses de Louis Meigret touchant son orthographe francoeze ... (microforme) (IA fre b2063628).pdf"
)
LIVRE_URL = (
    "https://fr.wikisource.org/wiki/Livre:D%C3%A9fenses_de_Louis_Meigret_touchant_son_orthographe_francoeze_..._(microforme)_(IA_fre_b2063628).pdf"
)
IA_URL = "https://archive.org/details/fre_b2063628"

# 12 template-free, proofread (q=3) pages spread across the treatise body.
PAGES: list[int] = [6, 8, 10, 12, 14, 16, 20, 22, 24, 26, 28, 34]

DEFAULT_RAW_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n405-meigret/raw"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/fr-meigret-1550-microform"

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
    for pg in PAGES:
        pid = f"p{pg:02d}"
        wpath = raw_dir / f"{pid}.wiki.txt"
        hpath = raw_dir / f"{pid}.html"
        ipath = raw_dir / f"{pid}.jpg"
        mpath = raw_dir / f"{pid}.meta.json"
        if wpath.is_file() and hpath.is_file() and ipath.is_file() and mpath.is_file():
            continue
        title = f"Page:{COMMONS_FILE}/{pg}"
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
            + urllib.parse.quote("File:" + COMMONS_FILE)
            + f"&prop=imageinfo&iiprop=url|size&iiurlwidth=1283&iiurlparam=page{pg}-1283px&format=json"
        )
        idata = _get_json(ui)
        ii = next(iter(idata["query"]["pages"].values()))["imageinfo"][0]
        turl = ii.get("thumburl") or ii.get("url")
        img_bytes = _get_bytes(turl)
        ipath.write_bytes(img_bytes)

        meta = {
            "page_id": pid,
            "commons_file": COMMONS_FILE,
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
        time.sleep(0.6)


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
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    out: list[str] = []
    for ln in lines:
        if ln:
            out.append(ln)
        elif out and out[-1] != "":
            out.append("")
    return "\n".join(out).strip()


def build_stage(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    ensure_raw(raw_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for pg in PAGES:
        pid = f"p{pg:02d}"
        wikitext = (raw_dir / f"{pid}.wiki.txt").read_text(encoding="utf-8")
        assert ('level="3"' in wikitext) or ('level="4"' in wikitext), f"{pid} not q=3/4"
        qlevel = 4 if 'level="4"' in wikitext else 3

        html_str = (raw_dir / f"{pid}.html").read_text(encoding="utf-8")
        truth = extract_html_text(html_str)
        assert len(truth) >= 800, f"{pid} text too short ({len(truth)})"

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
        ref_url = "https://fr.wikisource.org/wiki/" + urllib.parse.quote(
            meta["wikisource_title"].replace(" ", "_"), safe=":(),/-"
        )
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
                "item_url": IA_URL,
                "edition_url": LIVRE_URL,
                "reference_url": ref_url,
                "ws_qlevel": qlevel,
                "ws_revid": meta["revid"],
                "ws_user": meta["user"],
                "ws_timestamp": meta["timestamp"],
                "acquisition_medium": "microform",
                "language": "French",
                "script": "Latn",
                "document_date": "1550",
                "era": "16th-century Middle French reformed phonetic print on degraded microfiche (1550)",
                "era_bucket": "1500_1750",
                "kind": "Degraded bitonal microfiche scan of 1550 Middle French phonetic orthography print (Louis Meigret, Defenses)",
                "document_type": "Bitonal microfiche with heavy black film borders, adjacent page edge bleed, speckle, and broken Renaissance serifs",
                "publication_city": "Paris",
                "publication_country": "France",
                "collection": "University of Ottawa microfiche / Internet Archive fre_b2063628 / French Wikisource (Avancement=V)",
                "contamination": (
                    "CHURRO-DS cbeaba69 audit pending/verified via N405-churro-audit.json. "
                    "Source is independent University of Ottawa microfiche on Internet Archive + French Wikisource."
                ),
                "licence": "Public Domain (1550 print, Paris: Chrestien Wechel; fr.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "publish_image": False,
                "gt_origin": "external-human-verified",
                "convention": (
                    "French Wikisource ProofreadPage q=3 diplomatic transcription rendered via action=parse "
                    "(.pagetext body only; running ProofreadPage header/footer chrome excluded); NFC-normalized; "
                    "preserves Meigret's 1550 reformed phonetic French orthography (ſ, ę, c̨, ꝉ, ꝰ, ã/ẽ/ĩ/õ/ũ, í/ó/ę́)."
                ),
                "data_source": (
                    "Louis Meigret, Defenses de Louis Meigret touchant son orthographe françoeze "
                    "(Paris: Chrestien Wechel, 1550; IA fre_b2063628, microfiche). "
                    f"Ground truth extracted deterministically by n405_fr_meigret_1550_microform.py from "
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
