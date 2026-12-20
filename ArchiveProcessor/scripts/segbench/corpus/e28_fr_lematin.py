#!/usr/bin/env python3
"""Stage and prepare E28: 1912 French daily newspaper (*Le Matin*, Paris).

Source: French Wikisource (fr.wikisource.org), Catégorie:Page validée
(ProofreadPage quality level 4, verified >=2 distinct human contributors per page)
and Wikimedia Commons DjVu scan of RetroNews / BnF Gallica clippings
(ARK bpt6k570319c, Public domain).

Work: Antoine Wylm (Joseph Maxwell), *L'Amant de la momie* (roman-feuilleton
published in *Le Matin*, Paris, 24 October – 6 December 1912).
Fills the French newspaper / degraded newsprint depth gap (`1900_present` × `newspaper`).
Distinct from E4a (1789/1904 book print), E19 (WWI soldiers' wills MS), and
E24 (archival typescripts).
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

STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-depth-e28-fr-lematin"
RAW = STAGE / "raw"
PAGES = STAGE / "pages"
TRUTH = STAGE / "truth"
DJVU_NAME = "Wylm - L'Amant de la momie, paru dans Le Matin, 24-10-1912 au 06-12-1912.djvu"
DJVU_PATH = RAW / "Wylm_Le_Matin_1912.djvu"
DJVU_URL = "https://upload.wikimedia.org/wikipedia/commons/b/b2/Wylm_-_L%27Amant_de_la_momie%2C_paru_dans_Le_Matin%2C_24-10-1912_au_06-12-1912.djvu"
COMMONS_ITEM_URL = "https://commons.wikimedia.org/wiki/File:Wylm_-_L'Amant_de_la_momie,_paru_dans_Le_Matin,_24-10-1912_au_06-12-1912.djvu"

HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0 (https://github.com/ArchiveSuite; archival OCR benchmark)"}
TARGET_PAGES = 40
TARGET_WIDTH = 1000
BOT_EXACT = {"MediaWiki default", "Bot", "Maintenance script"}

CONTAMINATION_NOTE = (
    "Verified against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py: 107 shards / 99,491 rows, "
    "18,275 French records; 0/2,800 passage hits [48-char, stride 20], 0/99,491 exact image SHA-256 hits, "
    "0/780 intra-draw matches [0 borderline], 0 manifest duplicates, 0/93,600 held-out dev/test perceptual "
    "matches [0 borderline]. Note: 5 metadata_identifier_hits in newseye-fre (Le_Matin_0569308_T0000002 etc.) "
    "and 1,804 text_identifier_hits (publication title/common words) refer to other issues of Le Matin "
    "present in CHURRO-DS/newseye-fre, not this feuilleton. 1912 French daily newspaper clippings "
    "(Le Matin, Paris, RetroNews / BnF Gallica bpt6k570319c) drawn from French Wikisource Page validée "
    "(ProofreadPage quality level 4, 2–4 distinct human contributors per page) with pinned "
    "Special:PermanentLink revisions. Bench images stay outside the published repo (publish_image: false). "
    "Exclude CHURRO-3B/CHURRO-DS-trained, newseye-fre/Le Matin-trained, and French Wikisource-trained models "
    "from independent E28 comparisons. General model training exposure is unknown."
)
CONVENTION = (
    "Single-column newsprint clipping scan from the Parisian daily newspaper Le Matin "
    "(24 October – 6 December 1912, Antoine Wylm / Joseph Maxwell, L'Amant de la momie, "
    "via RetroNews / BnF Gallica bpt6k570319c). Read the printed body prose in reading order "
    "as double-validated on French Wikisource (ProofreadPage quality level 4 / Page validée, "
    ">=2 distinct human contributors per page). Rejoin intra-page line-wrap hyphens per "
    "fr.wikisource ProofreadPage convention; preserve French diacritics, guillemets ('« »'), "
    "dialogue em-dashes ('—'), and trailing end-of-page hyphens (continuations are on the "
    "following page). Omit ProofreadPage chrome (<noinclude>, <references/>, <nowiki/>), "
    "NFC-normalized."
)
LICENCE = (
    "Page scans: Wikimedia Commons / BnF Gallica RetroNews (bpt6k570319c, Public domain). "
    "Transcriptions: French Wikisource (fr.wikisource.org, ProofreadPage quality level 4 / "
    "Page validée), CC BY-SA 4.0."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_bot(username: str) -> bool:
    u = username.strip()
    if not u or u in BOT_EXACT:
        return True
    low = u.lower()
    return low.endswith("bot") or "-bot" in low or "_bot" in low or " bot" in low


def post_json(params: dict) -> dict:
    params = dict(params, format="json")
    data = urllib.parse.urlencode(params).encode("utf-8")
    for attempt in range(4):
        try:
            req = urllib.request.Request("https://fr.wikisource.org/w/api.php", data=data, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")


def ensure_djvu() -> str:
    RAW.mkdir(parents=True, exist_ok=True)
    if not DJVU_PATH.exists():
        req = urllib.request.Request(DJVU_URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=180) as r:
            DJVU_PATH.write_bytes(r.read())
    return sha256_bytes(DJVU_PATH.read_bytes())


def list_q4_pages() -> list[int]:
    q4_nums: list[int] = []
    cont: dict = {}
    while True:
        params = {
            "action": "query",
            "list": "search",
            "srnamespace": "104",
            "srsearch": 'incategory:"Page validée" intitle:"Wylm - L\'Amant de la momie"',
            "srlimit": "500",
        }
        params.update(cont)
        d = post_json(params)
        for hit in d.get("query", {}).get("search", []):
            title = hit["title"]
            if title.startswith(f"Page:{DJVU_NAME}/"):
                suffix = title.rsplit("/", 1)[1]
                if suffix.isdigit():
                    q4_nums.append(int(suffix))
        if "continue" in d:
            cont = d["continue"]
            time.sleep(0.2)
        else:
            break
    return sorted(set(q4_nums))


def clean_wikitext(raw: str) -> tuple[str | None, str | None]:
    # Strip <noinclude>...</noinclude>
    text = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    # Strip <nowiki/> or <nowiki />
    text = re.sub(r"<nowiki\s*/>", "", text, flags=re.IGNORECASE)
    # Reject pages with templates, wikilinks, HTML/XML tags (other than simple <i>/</i> or <br/>? Actually keep clean only!)
    if "{{" in text or "}}" in text:
        return None, "has_template"
    if "[[" in text or "]]" in text:
        return None, "has_wikilink"
    if "<ref" in text.lower() or "<poem" in text.lower() or "<table" in text.lower() or "<div" in text.lower():
        return None, "has_complex_tag"
    # Reject any remaining HTML tags except harmless '' italics? Check for < or >
    if re.search(r"</?[a-zA-Z][^>]*>", text):
        return None, "has_html_tag"
    # Strip MediaWiki italic/bold quotes if any? Better reject bold/italic markup so GT matches clean prose
    if "'''" in text or "''" in text:
        # Remove paired '' italic markers only if they are clean? Wait: safer to reject so zero markup noise
        return None, "has_wiki_italics"
    # Normalize Unicode NFC and line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = unicodedata.normalize("NFC", text)
    # Collapse trailing spaces on lines and >2 consecutive newlines
    lines = [ln.rstrip() for ln in text.split("\n")]
    out_lines: list[str] = []
    blank_run = 0
    for ln in lines:
        if not ln.strip():
            blank_run += 1
            if blank_run <= 1 and out_lines:
                out_lines.append("")
        else:
            blank_run = 0
            out_lines.append(ln.strip())
    while out_lines and not out_lines[-1]:
        out_lines.pop()
    cleaned = "\n".join(out_lines)
    # Reject control/PUA/replacement chars
    for ch in cleaned:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF) or (cp < 0x20 and ch != "\n"):
            return None, "has_bad_char"
    # Body prose length check (typical full newsprint column is ~1800-2400 chars)
    if len(cleaned) < 1200 or len(cleaned) > 3500:
        return None, "bad_length"
    # Reject pages with unusually short/title headings or lots of non-Latin
    alpha = [c for c in cleaned if c.isalpha()]
    if not alpha:
        return None, "no_alpha"
    non_latin = [c for c in alpha if "LATIN" not in unicodedata.name(c, "")]
    if non_latin:
        return None, f"non_latin:{non_latin[0]}"
    return cleaned, None


def fetch_page_and_check(pnum: int) -> dict | None:
    title = f"Page:{DJVU_NAME}/{pnum}"
    # First check quality & latest content
    d = post_json({
        "action": "query",
        "titles": title,
        "prop": "revisions",
        "rvprop": "ids|user|timestamp|content",
        "rvlimit": "50",
        "rvslots": "main",
    })
    pages = list(d.get("query", {}).get("pages", {}).values())
    if not pages or "missing" in pages[0]:
        return None
    revs = pages[0].get("revisions", [])
    if not revs:
        return None
    latest = revs[0]
    raw = latest.get("slots", {}).get("main", {}).get("*", "")
    if 'pagequality level="4"' not in raw:
        return {"rejected": "not_q4"}
    humans = sorted({r.get("user", "") for r in revs if not is_bot(r.get("user", ""))})
    if len(humans) < 2:
        return None
    cleaned, err = clean_wikitext(raw)
    if err:
        return {"rejected": err}
    return {
        "page_num": pnum,
        "revid": latest["revid"],
        "timestamp": latest["timestamp"],
        "humans": humans,
        "text": cleaned,
    }


def render_page_jpg(pnum: int, out_path: Path) -> tuple[int, int, str]:
    PAGES.mkdir(parents=True, exist_ok=True)
    # Render to ppm via ddjvu at target width, preserve exact aspect ratio
    tmp_ppm = out_path.with_suffix(".ppm")
    subprocess.run(
        ["ddjvu", "-format=ppm", f"-page={pnum}", f"-size={TARGET_WIDTH}x4000", str(DJVU_PATH), str(tmp_ppm)],
        check=True,
    )
    with Image.open(tmp_ppm) as im:
        im = im.convert("RGB")
        w, h = im.size
        im.save(out_path, format="JPEG", quality=92, optimize=True)
    tmp_ppm.unlink(missing_ok=True)
    return w, h, sha256_bytes(out_path.read_bytes())


def main() -> None:
    STAGE.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    PAGES.mkdir(parents=True, exist_ok=True)
    TRUTH.mkdir(parents=True, exist_ok=True)

    djvu_sha = ensure_djvu()
    print(f"DjVu ready: sha256={djvu_sha} ({DJVU_PATH.stat().st_size} bytes)")

    q4_nums = list_q4_pages()
    # Skip front matter (< 10) and very end (> 260)
    body_candidates = [n for n in q4_nums if 10 <= n <= 260]
    print(f"Found {len(q4_nums)} q4 pages total; {len(body_candidates)} in body range 10..260")

    # Evenly sample 80 candidates across the 6-week newspaper run to select 40 spotless pages
    n_sample = min(80, len(body_candidates))
    step = len(body_candidates) / float(n_sample)
    sampled = sorted({body_candidates[int(i * step)] for i in range(n_sample)})

    accepted: list[dict] = []
    rejected: dict[str, int] = {}
    for n in sampled:
        if len(accepted) >= TARGET_PAGES:
            break
        res = fetch_page_and_check(n)
        time.sleep(0.2)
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
        print(f"Only got {len(accepted)} from initial sample; scanning remaining candidates...")
        seen = set(sampled)
        for n in body_candidates:
            if len(accepted) >= TARGET_PAGES:
                break
            if n in seen:
                continue
            res = fetch_page_and_check(n)
            time.sleep(0.2)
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
        pid = f"fr-lematin-1912-p{pnum:03d}"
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
            "stratum": "E28",
            "track": "depth",
            "page_id": pid,
            "source": "fr-wikisource-lematin-1912",
            "collection": "Le Matin (Paris, 24 Oct – 6 Dec 1912), Antoine Wylm, L'Amant de la momie (RetroNews / BnF Gallica bpt6k570319c)",
            "language": "French",
            "script": "Latn",
            "era": "20th century (1912, Parisian daily newspaper)",
            "document_date": "1912",
            "document_type": "newspaper",
            "kind": "Newspaper / gazette (1912 newsprint column clippings)",
            "publication_city": "Paris",
            "publication_country": "France",
            "source_page": pnum,
            "source_djvu_sha256": djvu_sha,
            "source_reference": f"Page:{DJVU_NAME}/{pnum}@{rec['revid']}",
            "reference_revision": rec["revid"],
            "reference_quality": 4,
            "reference_url": f"https://fr.wikisource.org/wiki/Special:PermanentLink/{rec['revid']}",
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
            "stratum": "E28",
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
        "stratum": "E28",
        "track": "depth",
        "tier": 1,
        "language": "French",
        "script": "Latn",
        "period": "1900_present",
        "document_type": "newspaper",
        "work": "Le Matin (Paris, 24 Oct – 6 Dec 1912), Antoine Wylm, L'Amant de la momie (RetroNews / BnF Gallica bpt6k570319c)",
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
            "All 40 pages verified ProofreadPage quality level 4 (Page validée) on fr.wikisource.org "
            "with >=2 distinct human contributors (bots excluded). Original line breaks and trailing "
            "end-of-page hyphens preserved verbatim per fr.wikisource convention."
        ),
    }
    (STAGE / "gt_review.json").write_text(json.dumps(gt_review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nDONE! {len(source_pairs)} pages, {total_chars} chars, {total_lines} lines")
    print(f"source-pairs.jsonl sha256: {gt_review['source_pairs_sha256']}")
    print(f"human contributors: {sorted(all_humans)}")
    print(f"rejected: {rejected}")


if __name__ == "__main__":
    main()
