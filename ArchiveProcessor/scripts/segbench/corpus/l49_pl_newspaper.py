#!/usr/bin/env python3
"""Stage and prepare L49: 1990–1991 Polish daily newspaper (Dziennik Dolnośląski).

Source: Polish Wikisource (pl.wikisource.org), Category:Uwierzytelniona
(ProofreadPage quality level 4, verified >=2 distinct human contributors per page)
and Wikimedia Commons DjVu scans (CC BY-SA 3.0).

Selects the 21 double-validated q4 pages with ZERO illegible-text markers
(excluding the 7 pages of 1990 nr 0 containing {{nieczytelny}} / illegible refs).
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup
from PIL import Image

STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-depth-l49-pl-newspaper"
RAW = STAGE / "raw"
PAGES = STAGE / "pages"
TRUTH = STAGE / "truth"
HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0 (https://github.com/ArchiveSuite; archival OCR benchmark)"}

ISSUES = [
    {
        "slug": "dd-1990-00",
        "djvu_title": "Dziennik Dolnośląski, 1990, nr 0 (31 sierpnia).djvu",
        "collection": "Dziennik Dolnośląski, 1990, nr 0 (31 sierpnia)",
        "date": "1990-08-31",
        "era": "1990–1991 (Polish post-communist daily newspaper)",
        "commons_url": "https://commons.wikimedia.org/wiki/File:Dziennik_Dolno%C5%9Bl%C4%85ski%2C_1990%2C_nr_0_%2831_sierpnia%29.djvu",
    },
    {
        "slug": "dd-1990-01",
        "djvu_title": "Dziennik Dolnośląski, 1990, nr 1 (24 września).djvu",
        "collection": "Dziennik Dolnośląski, 1990, nr 1 (24 września)",
        "date": "1990-09-24",
        "era": "1990–1991 (Polish post-communist daily newspaper)",
        "commons_url": "https://commons.wikimedia.org/wiki/File:Dziennik_Dolno%C5%9Bl%C4%85ski%2C_1990%2C_nr_1_%2824_wrze%C5%9Bnia%29.djvu",
    },
    {
        "slug": "dd-1991-079a",
        "djvu_title": "Dziennik Dolnośląski, 1991, nr 79A (17 stycznia).djvu",
        "collection": "Dziennik Dolnośląski, 1991, nr 79A (17 stycznia)",
        "date": "1991-01-17",
        "era": "1990–1991 (Polish post-communist daily newspaper)",
        "commons_url": "https://commons.wikimedia.org/wiki/File:Dziennik_Dolno%C5%9Bl%C4%85ski%2C_1991%2C_nr_79A_%2817_stycznia%29.djvu",
    },
    {
        "slug": "dd-1991-114",
        "djvu_title": "Dziennik Dolnośląski, 1991, nr 114 (7 marca).djvu",
        "collection": "Dziennik Dolnośląski, 1991, nr 114 (7 marca)",
        "date": "1991-03-07",
        "era": "1990–1991 (Polish post-communist daily newspaper)",
        "commons_url": "https://commons.wikimedia.org/wiki/File:Dziennik_Dolno%C5%9Bl%C4%85ski%2C_1991%2C_nr_114_%287_marca%29.djvu",
    },
]
BOTS = {"AkBot", "MediaWiki default", "Bot", "Maintenance script"}

CONTAMINATION_NOTE = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69 via "
    "churro_audit_stream.py: 107 shards / 99,491 rows, 2,781 Polish records; 0 metadata "
    "identifier hits, 0/3,299 passage hits [48-char, stride 45], 0/99,491 exact image SHA-256 "
    "hits, 0/190 intra-draw matches, 0 manifest duplicates, 0/46,800 held-out dev/test "
    "perceptual matches [0 borderline]; 15 generic text_identifier_hits in unrelated impact "
    "rows matching Wrocław/wroclaw). Post-communist Polish daily newspaper drawn from Polish "
    "Wikisource Category:Uwierzytelniona (ProofreadPage quality level 4, 3–6 distinct human "
    "contributors per page) with pinned Special:PermanentLink revisions. Bench images stay "
    "outside the published repo (publish_image: false). Exclude models trained on these "
    "Dziennik Dolnośląski issues or Polish Wikisource from independent L49 comparisons. "
    "General model training exposure is unknown."
)
CONVENTION = (
    "Single-page scan of a historical Polish multi-column daily newspaper (Dziennik Dolnośląski, "
    "1990–1991, Wrocław, Latin script). Read all printed text on the page verbatim in reading order "
    "as double-validated on Polish Wikisource (ProofreadPage quality level 4 / Uwierzytelniona, "
    ">=3 distinct human contributors per page). Exclude ProofreadPage header/footer chrome and "
    "Wiki editorial markup. Preserve original Polish orthography, punctuation (—, –, „”), and "
    "diacritics, NFC-normalized."
)
LICENCE = (
    "Page scans: Wikimedia Commons (Dziennik Dolnośląski DjVu archive, CC BY-SA 3.0). "
    "Transcriptions: Polish Wikisource (pl.wikisource.org, ProofreadPage quality level 4 / "
    "Uwierzytelniona), CC BY-SA 4.0."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def download_if_missing(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 10_000:
        return
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r:
        dest.write_bytes(r.read())


def extract_clean_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    body = soup.find("div", class_="mw-parser-output")
    if body is None:
        return ""
    for sel in (
        ".prp-page-qualityheader",
        ".mw-editsection",
        "style",
        "script",
        ".ws-noexport",
        ".noprint",
        "ol.references",
        ".mw-references-wrap",
        "sup.reference",
    ):
        for el in body.select(sel):
            el.decompose()
    raw = body.get_text("\n")
    lines: list[str] = []
    for line in raw.splitlines():
        cleaned = re.sub(r"[ \t\u00a0]+", " ", line).strip()
        if cleaned:
            lines.append(cleaned)
    text = unicodedata.normalize("NFC", "\n".join(lines)) + "\n"
    return text


def render_djvu_page(djvu_path: Path, page_num: int, out_jpg: Path) -> tuple[int, int]:
    if out_jpg.exists() and out_jpg.stat().st_size > 10_000:
        with Image.open(out_jpg) as im:
            return im.size
    ppm = out_jpg.with_suffix(".ppm")
    subprocess.run(
        [
            "ddjvu",
            "-format=ppm",
            f"-page={page_num}",
            "-size=1600x2400",
            str(djvu_path),
            str(ppm),
        ],
        check=True,
    )
    with Image.open(ppm) as im:
        rgb = im.convert("RGB")
        rgb.save(out_jpg, format="JPEG", quality=92)
        size = rgb.size
    ppm.unlink(missing_ok=True)
    return size


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    PAGES.mkdir(parents=True, exist_ok=True)
    TRUTH.mkdir(parents=True, exist_ok=True)

    # 1. Ensure all 4 DjVu files and record Commons image URLs.
    issue_by_title = {item["djvu_title"]: item for item in ISSUES}
    commons_info: dict[str, dict] = {}
    for item in ISSUES:
        api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(
            {
                "action": "query",
                "titles": f"File:{item['djvu_title']}",
                "prop": "imageinfo",
                "iiprop": "url|size|sha1",
                "format": "json",
            }
        )
        p = next(iter(get_json(api)["query"]["pages"].values()))
        ii = p["imageinfo"][0]
        commons_info[item["djvu_title"]] = ii
        download_if_missing(ii["url"], RAW / f"{item['slug']}.djvu")
        time.sleep(0.2)

    # 2. List all q4 pages for Dziennik Dolnośląski.
    api_cat = "https://pl.wikisource.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": "Category:Uwierzytelniona",
            "cmstartsortkeyprefix": "Dziennik Dolno",
            "cmlimit": 100,
            "format": "json",
        }
    )
    titles = sorted(
        m["title"]
        for m in get_json(api_cat)["query"]["categorymembers"]
        if "Dziennik Dolno" in m["title"]
    )

    draw_rows: list[dict] = []
    source_pairs: list[dict] = []
    review_pages: list[dict] = []
    skipped: list[dict] = []

    for title in titles:
        api_rev = "https://pl.wikisource.org/w/api.php?" + urllib.parse.urlencode(
            {
                "action": "query",
                "titles": title,
                "prop": "revisions",
                "rvprop": "ids|user|timestamp|content",
                "rvlimit": "max",
                "rvslots": "main",
                "format": "json",
            }
        )
        p = next(iter(get_json(api_rev)["query"]["pages"].values()))
        revs = p.get("revisions") or []
        latest = revs[0]
        revid = latest["revid"]
        wikitext = latest["slots"]["main"]["*"]

        m_q = re.search(r'<pagequality\s+level="(\d+)"\s+user="([^"]*)"', wikitext)
        lvl = m_q.group(1) if m_q else ""
        quser = m_q.group(2) if m_q else ""
        humans = sorted(
            {
                r.get("user", "")
                for r in revs
                if r.get("user", "")
                and r.get("user", "") not in BOTS
                and not r.get("user", "").lower().endswith("bot")
            }
        )
        if quser and quser not in humans and quser not in BOTS:
            humans.append(quser)
            humans.sort()

        if lvl != "4" or len(humans) < 2:
            skipped.append({"title": title, "reason": f"lvl={lvl}, humans={len(humans)}"})
            continue

        if re.search(r"nieczytel|illegible|\{\{nieczytel", wikitext, re.I):
            skipped.append({"title": title, "reason": "contains illegible-text marker"})
            continue

        base, page_str = title.rsplit("/", 1)
        djvu_title = base.split(":", 1)[1]
        page_num = int(page_str)
        issue = issue_by_title[djvu_title]
        page_id = f"{issue['slug']}-p{page_num:02d}"

        # Exclude landscape double-page centerfold spread (keeps uniform single-page portrait scans).
        if page_id == "dd-1991-079a-p02":
            skipped.append({"title": title, "reason": "landscape double-page spread (centerfold)"})
            continue

        # Fetch rendered HTML at pinned revid.
        api_parse = "https://pl.wikisource.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "parse", "oldid": revid, "prop": "text", "format": "json"}
        )
        html = get_json(api_parse)["parse"]["text"]["*"]
        text = extract_clean_text(html)
        if len(text.strip()) < 200:
            skipped.append({"title": title, "reason": f"short text ({len(text.strip())} chars)"})
            continue

        img_path = PAGES / f"{page_id}.jpg"
        truth_path = TRUTH / f"{page_id}.txt"
        width, height = render_djvu_page(RAW / f"{issue['slug']}.djvu", page_num, img_path)
        truth_bytes = text.encode("utf-8")
        truth_path.write_bytes(truth_bytes)

        img_bytes = img_path.read_bytes()
        img_sha = sha256_bytes(img_bytes)
        truth_sha = sha256_bytes(truth_bytes)
        ref_url = f"https://pl.wikisource.org/wiki/Special:PermanentLink/{revid}"

        meta = {
            "source": "pl-wikisource-dziennik-dolnoslaski-1990-1991",
            "page_id": page_id,
            "stratum": "L49",
            "track": "depth",
            "collection": issue["collection"],
            "language": "Polish",
            "script": "Latn",
            "era": issue["era"],
            "kind": "Multi-column daily newspaper",
            "document_type": "newspaper",
            "document_date": issue["date"],
            "publication_city": "Wrocław",
            "publication_country": "Poland",
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "over_cap": False,
            "item_url": issue["commons_url"],
            "image_url": commons_info[djvu_title]["url"],
            "reference_url": ref_url,
            "source_reference": f"{title}@{revid}",
            "source_page": page_num,
            "width": width,
            "height": height,
            "image_sha256": img_sha,
            "truth_sha256": truth_sha,
            "truth_chars": len(text.rstrip("\n")),
            "truth_lines": len([l for l in text.splitlines() if l.strip()]),
            "convention": CONVENTION,
            "contamination": CONTAMINATION_NOTE,
            "image": str(img_path),
            "truth": str(truth_path),
        }
        (PAGES / f"{page_id}.json").write_text(
            json.dumps(
                {
                    "page_id": page_id,
                    "title": title,
                    "revid": revid,
                    "quality_level": 4,
                    "quality_user": quser,
                    "human_contributors": humans,
                    "image_sha256": img_sha,
                    "truth_sha256": truth_sha,
                    "width": width,
                    "height": height,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        draw_rows.append(meta)
        source_pairs.append(
            {
                "page_id": page_id,
                "source_reference": meta["source_reference"],
                "reference_url": ref_url,
                "human_contributors": humans,
                "truth_chars": meta["truth_chars"],
                "truth_lines": meta["truth_lines"],
            }
        )
        review_pages.append(
            {
                "page_id": page_id,
                "issue": issue["slug"],
                "page_num": page_num,
                "revid": revid,
                "quality_level": 4,
                "quality_user": quser,
                "human_contributors": humans,
                "chars": meta["truth_chars"],
                "lines": meta["truth_lines"],
                "width": width,
                "height": height,
            }
        )
        print(f"  staged {page_id:20s} {width}x{height}  {meta['truth_chars']:5d} chars  {meta['truth_lines']:3d} lines  humans={len(humans)}")
        time.sleep(0.15)

    draw_path = STAGE / "draw.jsonl"
    draw_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in draw_rows) + "\n",
        encoding="utf-8",
    )
    (STAGE / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )
    gt_review = {
        "stratum": "L49",
        "track": "depth",
        "tier": "Tier 1",
        "language": "Polish",
        "iso_639_3": "pol",
        "script": "Latn",
        "period": "1900_present",
        "document_type": "newspaper",
        "collection": "Dziennik Dolnośląski (1990–1991, Wrocław)",
        "source": "pl.wikisource.org Category:Uwierzytelniona (q4) + Wikimedia Commons DjVu (CC BY-SA 3.0)",
        "pages_staged": len(draw_rows),
        "pages_skipped": skipped,
        "total_chars": sum(r["truth_chars"] for r in draw_rows),
        "total_lines": sum(r["truth_lines"] for r in draw_rows),
        "pages": review_pages,
    }
    (STAGE / "gt_review.json").write_text(
        json.dumps(gt_review, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\nDONE: staged {len(draw_rows)} pages, skipped {len(skipped)}, total chars={gt_review['total_chars']}, total lines={gt_review['total_lines']}")
    for s in skipped:
        print(f"  SKIPPED: {s['title']} ({s['reason']})")


if __name__ == "__main__":
    main()
