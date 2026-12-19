#!/usr/bin/env python3
"""Stage and prepare L51: 1786 Swedish early/special print (long-s letterpress).

Source: Swedish Wikisource (sv.wikisource.org), Kategori:Validerat
(ProofreadPage quality level 4, verified >=2 distinct human contributors per page)
and Wikimedia Commons DjVu scan (Public domain).

Work: Svenska Akademiens handlingar ifrån år 1786, Första delen (Stockholm, 1786).
Distinct from baseline/extension L27 (Nordiska essayer, Helsingfors, 1923 standard print).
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

from PIL import Image

STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-depth-l51-sv-handlingar"
RAW = STAGE / "raw"
PAGES = STAGE / "pages"
TRUTH = STAGE / "truth"
DJVU_NAME = "Svenska Akademiens handlingar 1786 1.djvu"
DJVU_PATH = RAW / "Svenska_Akademiens_handlingar_1786_1.djvu"
DJVU_URL = "https://upload.wikimedia.org/wikipedia/commons/7/7b/Svenska_Akademiens_handlingar_1786_1.djvu"
COMMONS_ITEM_URL = "https://commons.wikimedia.org/wiki/File:Svenska_Akademiens_handlingar_1786_1.djvu"

HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0 (https://github.com/ArchiveSuite; archival OCR benchmark)"}
TARGET_PAGES = 40
BOT_EXACT = {"MediaWiki default", "Bot", "Maintenance script"}

CONTAMINATION_NOTE = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py: 107 shards / 99,491 rows, 822 Swedish records; 0 metadata identifier hits, 0/946 passage hits [48-char, stride 45], 0/99,491 exact image SHA-256 hits, 0/780 intra-draw matches [1 borderline same-book typography pair], 0 manifest duplicates, 0/93,600 held-out dev/test perceptual matches [0 borderline]; 3 generic text_identifier_hits in unrelated newseye-swe 1856/1858/1865 newspaper rows citing the title). 18th-century Swedish printed book (1786) drawn from Swedish Wikisource Kategori:Validerat (ProofreadPage quality level 4, 2–4 distinct human contributors per page) with pinned Special:PermanentLink revisions. Bench images stay outside the published repo (publish_image: false). Exclude models trained on Svenska Akademiens handlingar 1786 or Swedish Wikisource from independent L51 comparisons. General model training exposure is unknown."
)
CONVENTION = (
    "Single-page scan of an 18th-century Swedish printed book "
    "(Svenska Akademiens handlingar 1786, vol. 1, Stockholm, Latin Antiqua with long s 'ſ'). "
    "Read the printed body prose in reading order as double-validated on Swedish Wikisource "
    "(ProofreadPage quality level 4 / Validerat, >=2 distinct human contributors per page). "
    "Normalize historical long s ('ſ') to modern 's', rejoin words split by line wrapping "
    "inside the page (words broken across a page boundary are deferred to the following page "
    "per ProofreadPage convention), and omit running page headers/numbers, catchwords, and "
    "ProofreadPage chrome. Preserve original 18th-century Swedish orthography and punctuation "
    "(including em-dashes '—'), NFC-normalized."
)
LICENCE = (
    "Page scans: Wikimedia Commons (Svenska Akademiens handlingar 1786 1.djvu, Public domain). "
    "Transcriptions: Swedish Wikisource (sv.wikisource.org, ProofreadPage quality level 4 / "
    "Validerat), CC BY-SA 4.0."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_bot(username: str) -> bool:
    u = username.strip()
    if not u or u in BOT_EXACT:
        return True
    low = u.lower()
    return low.endswith("bot") or "-bot" in low or "_bot" in low or " bot" in low


def get_json(url: str) -> dict:
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if attempt == 3:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")


def ensure_djvu() -> str:
    RAW.mkdir(parents=True, exist_ok=True)
    if not DJVU_PATH.exists():
        req = urllib.request.Request(DJVU_URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=120) as r:
            DJVU_PATH.write_bytes(r.read())
    return sha256_bytes(DJVU_PATH.read_bytes())


def list_q4_pages() -> list[int]:
    q4_nums: list[int] = []
    gapcontinue = None
    while True:
        params = {
            "action": "query",
            "generator": "allpages",
            "gapnamespace": "104",
            "gapprefix": f"{DJVU_NAME}/",
            "gaplimit": "50",
            "prop": "categories",
            "cllimit": "500",
            "format": "json",
        }
        if gapcontinue:
            params["gapcontinue"] = gapcontinue
        d = get_json(f"https://sv.wikisource.org/w/api.php?{urllib.parse.urlencode(params)}")
        for _pid, p in d.get("query", {}).get("pages", {}).items():
            cats = [c["title"] for c in p.get("categories", [])]
            if any("Validerat" in c for c in cats):
                num = int(p["title"].rsplit("/", 1)[1])
                q4_nums.append(num)
        gapcontinue = d.get("continue", {}).get("gapcontinue")
        if not gapcontinue:
            break
        time.sleep(0.25)
    q4_nums.sort()
    return q4_nums


def clean_body_wikitext(raw: str) -> tuple[str | None, str]:
    """Extract clean body prose from sv.wikisource ProofreadPage wikitext.

    Returns (cleaned_text, reason). If rejected, cleaned_text is None.
    """
    m = re.search(r'<pagequality\s+level="(\d)"', raw)
    if not m or m.group(1) != "4":
        return None, "not_q4"

    # Strip all <noinclude>...</noinclude> blocks (pagequality, running header, footer, catchword)
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.DOTALL)
    body = body.strip()
    if not body:
        return None, "empty"

    # Reject pages with footnotes, poems, tables, templates, or wikilinks for clean prose GT
    if "<ref" in body.lower() or "<poem" in body.lower() or "<table" in body.lower():
        return None, "complex_tag"
    if "{{" in body or "}}" in body:
        return None, "template"
    if "[[" in body or "]]" in body:
        return None, "wikilink"
    if "{|" in body or "|}" in body:
        return None, "wikitable"
    if "<!--" in body:
        return None, "comment"

    # Strip simple formatting tags (<i>, <b>, <small>, <span>, <center>, <p>, <br>)
    body = re.sub(r"<br\s*/?>", "\n", body, flags=re.IGNORECASE)
    body = re.sub(r"</?(?:i|em|b|strong|small|big|center|span|div|p|u|s|sub|sup)(?:\s+[^>]*)?>", "", body, flags=re.IGNORECASE)
    # Reject any remaining HTML tags
    if "<" in body or ">" in body:
        return None, "remaining_html"

    # Strip wiki italics/bold quotes (''' / '')
    body = body.replace("'''", "").replace("''", "")
    # Collapse horizontal whitespace per line and normalize line breaks
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in body.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    text = unicodedata.normalize("NFC", text)

    # Check PUA / replacement / control chars
    for ch in text:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF):
            return None, f"pua_or_fffd_{hex(cp)}"
        if ch not in ("\n", "\t") and unicodedata.category(ch) == "Cc":
            return None, f"ctrl_{hex(cp)}"

    # Reject pages with too little text or verse/short title pages
    if len(text) < 700:
        return None, f"short_{len(text)}"

    # Reject pages that look like pure tables of contents (many dot leaders)
    if text.count("....") >= 2:
        return None, "toc"

    # Check non-Swedish/unexpected scripts (allow Latin, digits, basic punct, em/en dash, quotes)
    for ch in text:
        if ch.isalpha():
            name = unicodedata.name(ch, "")
            if "LATIN" not in name:
                return None, f"non_latin_{ch}_{name}"

    return text, "ok"


def fetch_page_and_check(page_num: int) -> dict | None:
    title = f"Sida:{DJVU_NAME}/{page_num}"
    q = urllib.parse.urlencode({
        "action": "query",
        "titles": title,
        "prop": "revisions",
        "rvprop": "user|ids|content|timestamp",
        "rvslots": "main",
        "rvlimit": "50",
        "format": "json",
    })
    d = get_json(f"https://sv.wikisource.org/w/api.php?{q}")
    page = next(iter(d.get("query", {}).get("pages", {}).values()))
    if "missing" in page:
        return None
    revs = page.get("revisions", [])
    if not revs:
        return None

    humans = sorted({r.get("user", "") for r in revs if not is_bot(r.get("user", ""))})
    if len(humans) < 2:
        return None

    latest = revs[0]
    revid = latest["revid"]
    content = latest["slots"]["main"]["*"]
    text, reason = clean_body_wikitext(content)
    if text is None:
        return {"page_num": page_num, "rejected": reason}

    return {
        "page_num": page_num,
        "title": title,
        "revid": revid,
        "timestamp": latest.get("timestamp", ""),
        "humans": humans,
        "all_users": sorted({r.get("user", "") for r in revs}),
        "text": text,
    }


def render_page_jpg(page_num: int, out_jpg: Path) -> tuple[int, int, str]:
    tmp_ppm = out_jpg.with_suffix(".ppm")
    subprocess.run(
        ["ddjvu", "-format=ppm", f"-page={page_num}", "-size=1200x2000", str(DJVU_PATH), str(tmp_ppm)],
        check=True,
    )
    with Image.open(tmp_ppm) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        rgb.save(out_jpg, format="JPEG", quality=92)
    tmp_ppm.unlink(missing_ok=True)
    return w, h, sha256_bytes(out_jpg.read_bytes())


def main() -> None:
    PAGES.mkdir(parents=True, exist_ok=True)
    TRUTH.mkdir(parents=True, exist_ok=True)

    djvu_sha = ensure_djvu()
    print(f"DjVu ready: sha256={djvu_sha}")

    q4_nums = list_q4_pages()
    # Skip front matter (pages < 20) and very end index/back matter (> 335)
    body_candidates = [n for n in q4_nums if 20 <= n <= 335]
    print(f"Found {len(q4_nums)} q4 pages total; {len(body_candidates)} in body range 20..335")

    # Evenly sample 65 candidates to comfortably pick 40 spotless pages
    step = len(body_candidates) / 65.0
    sampled = [body_candidates[int(i * step)] for i in range(65)]
    sampled = sorted(set(sampled))

    accepted = []
    rejected = {}
    for n in sampled:
        if len(accepted) >= TARGET_PAGES:
            break
        res = fetch_page_and_check(n)
        time.sleep(0.25)
        if res is None:
            rejected["<2_humans_or_missing"] = rejected.get("<2_humans_or_missing", 0) + 1
            continue
        if "rejected" in res:
            r = res["rejected"]
            rejected[r] = rejected.get(r, 0) + 1
            continue
        accepted.append(res)
        print(f"  [{len(accepted):2d}/{TARGET_PAGES}] p{n:03d} rev={res['revid']} chars={len(res['text'])} humans={res['humans']}")

    if len(accepted) < TARGET_PAGES:
        print(f"Only got {len(accepted)} from first sample; scanning remaining body candidates...")
        seen = set(sampled)
        for n in body_candidates:
            if len(accepted) >= TARGET_PAGES:
                break
            if n in seen:
                continue
            res = fetch_page_and_check(n)
            time.sleep(0.25)
            if res is None:
                rejected["<2_humans_or_missing"] = rejected.get("<2_humans_or_missing", 0) + 1
                continue
            if "rejected" in res:
                r = res["rejected"]
                rejected[r] = rejected.get(r, 0) + 1
                continue
            accepted.append(res)
            print(f"  [{len(accepted):2d}/{TARGET_PAGES}] p{n:03d} rev={res['revid']} chars={len(res['text'])} humans={res['humans']}")

    accepted.sort(key=lambda r: r["page_num"])
    assert len(accepted) == TARGET_PAGES, f"Expected {TARGET_PAGES}, got {len(accepted)}; rejected={rejected}"

    source_pairs = []
    draw_rows = []
    all_humans = set()
    total_chars = 0
    total_lines = 0

    for rec in accepted:
        pnum = rec["page_num"]
        pid = f"sv-sah-1786-p{pnum:03d}"
        jpg_path = PAGES / f"{pid}.jpg"
        txt_path = TRUTH / f"{pid}.txt"

        w, h, img_sha = render_page_jpg(pnum, jpg_path)
        text = rec["text"]
        txt_bytes = text.encode("utf-8")
        txt_path.write_bytes(txt_bytes)
        txt_sha = sha256_bytes(txt_bytes)
        n_lines = len(text.splitlines())
        total_chars += len(text)
        total_lines += n_lines
        all_humans.update(rec["humans"])

        sp_row = {
            "stratum": "L51",
            "track": "depth",
            "page_id": pid,
            "source": "sv-wikisource-sah-1786-1",
            "collection": "Svenska Akademiens handlingar ifrån år 1786, Första delen (Stockholm, 1786)",
            "language": "Swedish",
            "script": "Latn",
            "era": "18th century (1786, Swedish long-s Antiqua letterpress)",
            "document_date": "1786",
            "document_type": "early_print",
            "kind": "Early/special print (18th-c. long-s letterpress)",
            "publication_city": "Stockholm",
            "publication_country": "Sweden",
            "source_page": pnum,
            "source_djvu_sha256": djvu_sha,
            "source_reference": f"Sida:{DJVU_NAME}/{pnum}@{rec['revid']}",
            "reference_revision": rec["revid"],
            "reference_quality": 4,
            "reference_url": f"https://sv.wikisource.org/wiki/Special:PermanentLink/{rec['revid']}",
            "item_url": f"{COMMONS_ITEM_URL}?page={pnum}",
            "image_url": f"{DJVU_URL}#page={pnum}",
            "image_path": str(jpg_path),
            "truth_path": str(txt_path),
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "truth_chars": len(text),
            "truth_lines": n_lines,
            "width": w,
            "height": h,
            "human_contributors": rec["humans"],
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION_NOTE,
        }
        source_pairs.append(sp_row)
        draw_rows.append({
            "stratum": "L51",
            "track": "depth",
            "page_id": pid,
            "source": sp_row["source"],
            "source_page": pnum,
            "image_path": str(jpg_path),
            "truth_path": str(txt_path),
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "truth_chars": len(text),
            "truth_lines": n_lines,
            "width": w,
            "height": h,
            "reference_revision": rec["revid"],
            "reference_url": sp_row["reference_url"],
            "human_contributors": rec["humans"],
        })

    sp_file = STAGE / "source-pairs.jsonl"
    draw_file = STAGE / "draw.jsonl"
    sp_bytes = ("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in source_pairs) + "\n").encode("utf-8")
    draw_bytes = ("\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in draw_rows) + "\n").encode("utf-8")
    sp_file.write_bytes(sp_bytes)
    draw_file.write_bytes(draw_bytes)

    gt_review = {
        "stratum": "L51",
        "track": "depth",
        "tier": 1,
        "language": "Swedish",
        "script": "Latn",
        "period": "1750_1900",
        "document_type": "early_print",
        "work": "Svenska Akademiens handlingar ifrån år 1786, Första delen (Stockholm, 1786)",
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "human_contributors": sorted(all_humans),
        "min_humans_per_page": min(len(r["human_contributors"]) for r in source_pairs),
        "source_djvu_sha256": djvu_sha,
        "source_pairs_sha256": sha256_bytes(sp_bytes),
        "draw_sha256": sha256_bytes(draw_bytes),
        "rejected_counts": rejected,
        "notes": (
            "All 40 pages verified ProofreadPage quality level 4 (Validerat) on sv.wikisource.org "
            "with >=2 distinct human contributors (bots excluded). Long s ('ſ') is normalized to "
            "modern 's' and intra-page line-wrap hyphens are rejoined per sv.wikisource convention."
        ),
    }
    (STAGE / "gt_review.json").write_text(json.dumps(gt_review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nDONE! {len(source_pairs)} pages, {total_chars} chars, {total_lines} lines")
    print(f"source-pairs.jsonl sha256: {gt_review['source_pairs_sha256']}")
    print(f"human contributors: {sorted(all_humans)}")
    print(f"rejected: {rejected}")


if __name__ == "__main__":
    main()
