#!/usr/bin/env python3
"""Build N415: Il Baretti (Torino, 1924–1926) Italian multi-column newspaper draw.

Slot: it-type-20c-newspaper (Tier 1.a Italian; type, Latn, 1900–1965).
Source: Public Domain DjVu scans from Erasmo.it via Wikimedia Commons, paired
with double-human-proofread it.wikisource.org ProofreadPage quality=4 pages.

Selection: 12 inner pages across 4 issues and 3 years (1924–1926), deliberately
excluding front pages (p. 1) whose flanking masthead promo sideboxes were not
transcribed on Wikisource:
  - Anno I, N. 1 (23 Dicembre 1924): pp. 2, 3, 4 (3p, bitonal)
  - Anno II, N. 1 (15 Gennaio 1925): pp. 2, 3, 4 (3p, bitonal)
  - Anno II, N. 2 (31 Gennaio 1925): p. 2 (1p, bitonal)
  - Anno III, N. 1 (1 Gennaio 1926): pp. 2, 3, 4, 5, 6 (5p, warm grayscale/color)
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from PIL import Image

STRATUM = "N415"
SOURCE = "wikisource-it-baretti-1924-1926"
UA = "ArchiveSuiteBench/1.0 (https://github.com/archive-suite; bench@example.org)"

ISSUES = {
    "1924_I_1": {
        "title": "Il Baretti — Anno I, N. 1 (23 Dicembre 1924)",
        "wiki_file": "Il Baretti - Anno I, n. 1, Torino, 1924.djvu",
        "commons_url": "https://upload.wikimedia.org/wikipedia/commons/6/6e/Il_Baretti_-_Anno_I%2C_n._1%2C_Torino%2C_1924.djvu",
        "commons_page": "https://commons.wikimedia.org/wiki/File:Il_Baretti_-_Anno_I,_n._1,_Torino,_1924.djvu",
        "date": "1924-12-23",
        "year": 1924,
        "pages": [2, 3, 4],
        "cluster_id": f"{STRATUM}:il-baretti-1924-i-1",
    },
    "1925_II_1": {
        "title": "Il Baretti — Anno II, N. 1 (15 Gennaio 1925)",
        "wiki_file": "Il Baretti - Anno II, n. 1, Torino, 1925.djvu",
        "commons_url": "https://upload.wikimedia.org/wikipedia/commons/4/4b/Il_Baretti_-_Anno_II%2C_n._1%2C_Torino%2C_1925.djvu",
        "commons_page": "https://commons.wikimedia.org/wiki/File:Il_Baretti_-_Anno_II,_n._1,_Torino,_1925.djvu",
        "date": "1925-01-15",
        "year": 1925,
        "pages": [2, 3, 4],
        "cluster_id": f"{STRATUM}:il-baretti-1925-ii-1",
    },
    "1925_II_2": {
        "title": "Il Baretti — Anno II, N. 2 (31 Gennaio 1925)",
        "wiki_file": "Il Baretti - Anno II, n. 2, Torino, 1925.djvu",
        "commons_url": "https://upload.wikimedia.org/wikipedia/commons/b/b8/Il_Baretti_-_Anno_II%2C_n._2%2C_Torino%2C_1925.djvu",
        "commons_page": "https://commons.wikimedia.org/wiki/File:Il_Baretti_-_Anno_II,_n._2,_Torino,_1925.djvu",
        "date": "1925-01-31",
        "year": 1925,
        "pages": [2],
        "cluster_id": f"{STRATUM}:il-baretti-1925-ii-2",
    },
    "1926_III_1": {
        "title": "Il Baretti — Anno III, N. 1 (1 Gennaio 1926)",
        "wiki_file": "Il Baretti - Anno III, n. 1, Torino, 1926.djvu",
        "commons_url": "https://upload.wikimedia.org/wikipedia/commons/c/cb/Il_Baretti_-_Anno_III%2C_n._1%2C_Torino%2C_1926.djvu",
        "commons_page": "https://commons.wikimedia.org/wiki/File:Il_Baretti_-_Anno_III,_n._1,_Torino,_1926.djvu",
        "date": "1926-01-01",
        "year": 1926,
        "pages": [2, 3, 4, 5, 6],
        "cluster_id": f"{STRATUM}:il-baretti-1926-iii-1",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_url(url: str, dest: Path | None = None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if dest is not None:
        dest.write_bytes(data)
    return data


def extract_balanced_braces(s: str, start: int) -> int:
    depth = 0
    i = start
    n = len(s)
    while i < n:
        if s[i : i + 2] == "{{":
            depth += 1
            i += 2
        elif s[i : i + 2] == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                return i
        else:
            i += 1
    return n


def split_top_level_pipes(inner: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    sq = 0
    i = 0
    n = len(inner)
    while i < n:
        if inner[i : i + 2] == "{{":
            depth += 1
            buf.append("{{")
            i += 2
        elif inner[i : i + 2] == "}}":
            depth -= 1
            buf.append("}}")
            i += 2
        elif inner[i : i + 2] == "[[":
            sq += 1
            buf.append("[[")
            i += 2
        elif inner[i : i + 2] == "]]":
            sq -= 1
            buf.append("]]")
            i += 2
        elif inner[i] == "|" and depth == 0 and sq == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
        else:
            buf.append(inner[i])
            i += 1
    parts.append("".join(buf))
    return parts


def expand_templates(s: str) -> str:
    out: list[str] = []
    i = 0
    n = len(s)
    while i < n:
        if s[i : i + 2] == "{{":
            end = extract_balanced_braces(s, i)
            inner = s[i + 2 : end - 2]
            parts = split_top_level_pipes(inner)
            name = parts[0].strip().lower()
            pos = [p for p in parts[1:] if not re.match(r"^[a-zA-Z0-9_]+\s*=", p.strip())]
            if name in ("rule", "clear", "spazio", "br", "a capo", "column break"):
                out.append("\n")
            elif name == "rigaintestazione":
                out.append("  ".join(expand_templates(p).strip() for p in pos if p.strip()) + "\n")
            elif name == "voceindice":
                if pos:
                    out.append(expand_templates(pos[0]))
            elif name in ("wl", "autorecitato", "testocitato", "testoassente", "??", "pt", "tc"):
                if name == "wl" and len(pos) >= 2:
                    out.append(expand_templates(pos[1]))
                elif pos:
                    out.append(expand_templates(pos[0]))
            elif name in ("ct", "centrato", "blocco centrato", "a destra", "sc", "ac", "ec", "larger", "indentatura", "small", "sm"):
                out.append(" ".join(expand_templates(p) for p in pos if p.strip()))
            elif name == "indent":
                out.append("")
            else:
                raise ValueError(f"Unhandled MediaWiki template: {{{{{name}}}}}")
            i = end
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def strip_mediawiki_tables(s: str) -> str:
    out_lines: list[str] = []
    in_table = False
    for line in s.splitlines():
        st = line.strip()
        if st.startswith("{|"):
            in_table = True
            continue
        if in_table and st.startswith("|}"):
            in_table = False
            continue
        if in_table:
            if st.startswith("|-"):
                continue
            if st.startswith("|") or st.startswith("!"):
                cells = [c.strip() for c in re.split(r"\|\||!!", st[1:]) if c.strip()]
                if cells:
                    out_lines.append(" ".join(cells))
                continue
        out_lines.append(line)
    return "\n".join(out_lines)


def clean_wikitext(raw: str) -> str:
    s = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S | re.I)
    s = re.sub(r"<section\b[^>]*/?>", "", s, flags=re.I)
    refs: list[str] = []

    def _ref(m: re.Match[str]) -> str:
        refs.append(m.group(1))
        return ""

    s = re.sub(r"<ref\b[^>]*>(.*?)</ref>", _ref, s, flags=re.S | re.I)
    s = re.sub(r"<references\s*/?>", "", s, flags=re.I)
    s = re.sub(
        r"</?(poem|big|small|div|span|center|b|i|u|sup|sub|p|br)\b[^>]*>",
        lambda m: "\n" if m.group(1).lower() in ("br", "p", "div") else "",
        s,
        flags=re.I,
    )
    s = expand_templates(s)
    s = strip_mediawiki_tables(s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"'{2,5}", "", s)
    s = html.unescape(s)
    if refs:
        s += "\n\n" + "\n".join(expand_templates(r).strip() for r in refs)
    s = unicodedata.normalize("NFC", s)
    lines = [re.sub(r"[ \t]+$", "", ln) for ln in s.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    assert not re.search(r"\{\{|\}\}|\[\[|\]\]|<[a-zA-Z/][^>]*>|\{\||\|-|\|\}", text), (
        f"Leftover markup found in cleaned text"
    )
    return text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", default=os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/w52-it-baretti"))
    ap.add_argument("--stage-dir", default=os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/w52-it-baretti/stage"))
    args = ap.parse_args()

    cache_dir = Path(args.cache_dir)
    stage_dir = Path(args.stage_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    script_sha = sha256_file(Path(__file__))

    pairs: list[dict] = []
    idx = 0
    for slug, info in ISSUES.items():
        djvu = cache_dir / f"{slug}.djvu"
        if not djvu.exists():
            time.sleep(1.0)
            fetch_url(info["commons_url"], djvu)
        wiki_json = cache_dir / f"{slug}_wiki.json"
        if not wiki_json.exists():
            time.sleep(1.0)
            titles = "|".join(f"Pagina:{info['wiki_file']}/{p}" for p in info["pages"])
            api = (
                "https://it.wikisource.org/w/api.php?action=query"
                "&prop=proofread|revisions&rvprop=content|timestamp|user|ids&rvslots=main"
                f"&titles={urllib.parse.quote(titles)}&format=json"
            )
            wiki_json.write_bytes(fetch_url(api))
        wiki_data = json.loads(wiki_json.read_text(encoding="utf-8"))
        by_pnum = {
            int(p["title"].rsplit("/", 1)[1]): p
            for p in wiki_data["query"]["pages"].values()
        }
        djvu_sha = sha256_file(djvu)
        for pnum in info["pages"]:
            idx += 1
            page_id = f"{STRATUM}-{idx:02d}"
            img_name = f"{SOURCE}__{page_id}.png"
            txt_name = f"{SOURCE}__{page_id}.txt"
            cached_png = cache_dir / f"{slug}_p{pnum:02d}.png"
            if not cached_png.exists():
                tif = cache_dir / f"{slug}_p{pnum:02d}.tif"
                subprocess.run(["ddjvu", "-format=tiff", f"-page={pnum}", str(djvu), str(tif)], check=True)
                with Image.open(tif) as im:
                    im.save(cached_png)
                tif.unlink()
            out_png = pages_dir / img_name
            out_png.write_bytes(cached_png.read_bytes())

            pinfo = by_pnum[pnum]
            ql = (pinfo.get("proofread") or {}).get("quality")
            if ql != 4:
                raise RuntimeError(f"{slug} p{pnum} is ProofreadPage quality={ql}, expected 4")
            rev = pinfo["revisions"][0]
            raw = rev["slots"]["main"]["*"]
            text = clean_wikitext(raw)
            out_txt = pages_dir / txt_name
            out_txt.write_text(text, encoding="utf-8")

            with Image.open(out_png) as im:
                w, h = im.size
                mode = im.mode

            img_sha = sha256_file(out_png)
            txt_sha = sha256_file(out_txt)
            n_lines = sum(1 for ln in text.splitlines() if ln.strip())
            wiki_title = f"Pagina:{info['wiki_file']}/{pnum}"
            ref_url = "https://it.wikisource.org/wiki/" + urllib.parse.quote(wiki_title.replace(" ", "_"))
            pairs.append({
                "collection": info["cluster_id"],
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Full inner-page visible text from it.wikisource.org ProofreadPage quality=4 (SAL, double-human-proofread); "
                    "excludes <noinclude> tags and MediaWiki structural markup while preserving headers, articles, poems, "
                    "footnotes (appended), ads, and colophon verbatim (NFC-normalized). Front pages (p. 1) excluded because "
                    "flanking masthead promo sideboxes were omitted by Wikisource proofreaders."
                ),
                "doc_type": "print",
                "document_date": info["date"],
                "edition_url": info["commons_page"],
                "era": "20c Italian multi-column newspaper (1924–1926; Torino, Piero Gobetti)",
                "extraction_script_sha256": script_sha,
                "gt_origin": "external-human-unreviewed",
                "height": h,
                "image": f"pages/{img_name}",
                "image_sha256": img_sha,
                "image_url": info["commons_url"],
                "item_url": info["commons_page"],
                "kind": "20c Italian multi-column cultural/literary newspaper (4-column broadsheet)",
                "language": "Italian",
                "licence": "Public domain (scan via Erasmo.it / Wikimedia Commons); CC BY-SA 4.0 (Wikisource transcription)",
                "licence_permits_images": True,
                "mode": mode,
                "page_id": page_id,
                "publication_country": "IT",
                "publish_image": False,
                "reference_url": ref_url,
                "script": "Latn",
                "source": SOURCE,
                "source_archive_sha256": djvu_sha,
                "source_cluster_id": info["cluster_id"],
                "source_filename": img_name,
                "source_page": f"{info['wiki_file']} p.{pnum} ({rev.get('timestamp')}, user={rev.get('user')})",
                "source_work": info["title"],
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": len(text),
                "truth_lines": n_lines,
                "truth_sha256": txt_sha,
                "width": w,
                "wikisource_pageid": pinfo.get("pageid"),
                "wikisource_quality": ql,
                "wikisource_revid": rev.get("revid"),
                "wikisource_timestamp": rev.get("timestamp"),
            })

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_bytes = ("\n".join(json.dumps(r, ensure_ascii=False) for r in pairs) + "\n").encode("utf-8")
    pairs_path.write_bytes(pairs_bytes)

    digest_items = []
    for r in pairs:
        digest_items.append(f"{r['image']}:{r['image_sha256']}")
        digest_items.append(f"{r['truth']}:{r['truth_sha256']}")
    draw_sha = sha256_bytes(("\n".join(digest_items) + "\n").encode("utf-8"))

    total_chars = sum(r["truth_chars"] for r in pairs)
    total_lines = sum(r["truth_lines"] for r in pairs)
    print(f"Built {len(pairs)} pages in {stage_dir}")
    print(f"Total chars: {total_chars:,} | Non-empty lines/paragraphs: {total_lines:,}")
    print(f"draw_sha256: {draw_sha}")
    for r in pairs:
        print(f"  {r['page_id']}: {r['width']}x{r['height']} {r['mode']} | q={r['wikisource_quality']} | {r['truth_chars']:5d} chars | {r['truth_lines']:3d} lines")


if __name__ == "__main__":
    main()
