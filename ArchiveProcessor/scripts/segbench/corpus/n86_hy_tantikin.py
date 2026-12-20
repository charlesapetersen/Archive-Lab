#!/usr/bin/env python3
"""Stage and prepare N86: 1889 Armenian printed cookbook/domestic manual (*Տանտիկին և խոհանոց*).

Source: Armenian Wikisource (hy.wikisource.org), Կատեգորիա:Հաստատված
(ProofreadPage quality level 4, verified >=2 distinct human contributors per page,
bots excluded) and Wikimedia Commons DjVu scan (CC BY-SA 4.0).

Work: Hakob Melik-Bakhtamyan (Հակոբ Մելիք-Բախտամյան), *Տանտիկին և խոհանոց*
(*Housewife and Cuisine*, Part I; Tiflis / Tbilisi: printing house of Hovhannes
Martirosyants, 1889).
Fills the Armenian `1750_1900` depth gap (previously only N16, 1907 poetry print
from Nakhichevan-on-Don). Preserves authentic 1889 pre-reform classical Armenian
orthography, Armenian punctuation, vulgar fractions, and occasional inline
pre-reform Russian culinary glosses printed in parentheses.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-depth-n86-hy-tantikin"
RAW = STAGE / "raw"
PAGES = STAGE / "pages"
TRUTH = STAGE / "truth"
DJVU_NAME = "Տանտիկին և խոհանոց (Housewife and cuisine).djvu"
DJVU_PATH = RAW / "Tantikin_ev_khohanots_1889.djvu"
DJVU_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/8/85/"
    "%D5%8F%D5%A1%D5%B6%D5%BF%D5%AB%D5%AF%D5%AB%D5%B6_%D6%87_%D5%AD%D5%B8%D5%B0%D5%A1%D5%B6%D5%B8%D6%81_"
    "%28Housewife_and_cuisine%29.djvu"
)
COMMONS_ITEM_URL = (
    "https://commons.wikimedia.org/wiki/File:"
    "%D5%8F%D5%A1%D5%B6%D5%BF%D5%AB%D5%AF%D5%AB%D5%B6_%D6%87_%D5%AD%D5%B8%D5%B0%D5%A1%D5%B6%D5%B8%D6%81_"
    "(Housewife_and_cuisine).djvu"
)
EDITION_URL = (
    "https://hy.wikisource.org/wiki/"
    "%D4%BB%D5%B6%D5%A4%D5%A5%D6%84%D5%BD:"
    "%D5%8F%D5%A1%D5%B6%D5%BF%D5%AB%D5%AF%D5%AB%D5%B6_%D6%87_%D5%AD%D5%B8%D5%B0%D5%A1%D5%B6%D5%B8%D6%81_"
    "(Housewife_and_cuisine).djvu"
)
WORK_URL = (
    "https://hy.wikisource.org/wiki/"
    "%D5%8F%D5%A1%D5%B6%D5%BF%D5%AB%D5%AF%D5%AB%D5%B6_%D6%87_%D5%AD%D5%B8%D5%B0%D5%A1%D5%B6%D5%B8%D6%81"
)

HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival OCR benchmark)"}
TARGET_PAGES = 40
TARGET_WIDTH = 1200
BOT_EXACT = {"MediaWiki default", "Bot", "Maintenance script"}

CONTAMINATION_NOTE = (
    "Pending pinned CHURRO-DS audit update; 1889 Armenian printed cookbook/domestic manual "
    "(Hakob Melik-Bakhtamyan, Tantikin ev khohanots, Part I, Tiflis: H. Martirosyants Press, 1889) "
    "drawn from Armenian Wikisource Կատեգորիա:Հաստատված (ProofreadPage quality level 4, >=2 distinct "
    "human contributors per page, bots excluded) with pinned Special:PermanentLink revisions. Bench "
    "images stay outside the published repo (publish_image: false). Exclude CHURRO-3B/CHURRO-DS-trained "
    "and Armenian Wikisource-trained models from independent N86 comparisons. General model training "
    "exposure is unknown."
)
CONVENTION = (
    "Late-19th-century Armenian printed cookbook and domestic manual page scan from Hakob "
    "Melik-Bakhtamyan, *Տանտիկին և խոհանոց* (*Housewife and Cuisine*, Part I; Tiflis / Tbilisi: "
    "H. Martirosyants Press, 1889). Read the printed body text (recipe headings, ingredient lines, "
    "and body prose) in reading order, as double-validated on Armenian Wikisource (ProofreadPage "
    "quality level 4 / Հաստատված, >=2 distinct human contributors per page). Preserves authentic "
    "1889 classical Armenian orthography (e.g. մէջ, յետոյ, վերայ, ալիւր, պէտք, մօտ), Armenian "
    "punctuation (։, ՝, ՛, ՜), vulgar fractions (¼, ½, ¾), em-dashes, and occasional inline "
    "pre-reform Russian culinary glosses printed in parentheses. Unwraps display-only ProofreadPage "
    "center/big/bold/italic markup; omits running heads, folios, and <noinclude> chrome. NFC-normalized."
)
LICENCE = (
    "Page scans: Wikimedia Commons (CC BY-SA 4.0). "
    "Transcriptions: Armenian Wikisource (hy.wikisource.org, ProofreadPage quality level 4 / "
    "Հաստատված), CC BY-SA 4.0."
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
            req = urllib.request.Request("https://hy.wikisource.org/w/api.php", data=data, headers=HEADERS)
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
    prefix = f"Էջ:{DJVU_NAME}/"
    while True:
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": "Կատեգորիա:Հաստատված",
            "cmnamespace": "104",
            "cmlimit": "500",
            "cmprop": "title",
            "cmstartsortkeyprefix": "Տանտիկին և խոհանոց",
        }
        params.update(cont)
        d = post_json(params)
        items = d.get("query", {}).get("categorymembers", [])
        stopped = False
        for m in items:
            t = m["title"]
            if t.startswith(prefix):
                suf = t.rsplit("/", 1)[1]
                if suf.isdigit():
                    q4_nums.append(int(suf))
            else:
                stopped = True
                break
        if stopped or "continue" not in d:
            break
        cont = d["continue"]
        time.sleep(0.3)
    return sorted(set(q4_nums))


def clean_wikitext(raw: str) -> tuple[str | None, str | None]:
    text = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<nowiki\s*/>", "", text, flags=re.IGNORECASE)
    # Reject pages with complex tags/tables/refs/poems/links before unwrapping display markup
    low = text.lower()
    if any(tok in low for tok in ("<ref", "<poem", "<table", "<div", "{|", "|}", "[[", "]]")):
        return None, "has_complex_markup"
    # Unwrap simple Armenian Wikisource centering template {{Կենտրոն|...}}
    for _ in range(4):
        new_text = re.sub(r"\{\{\s*Կենտրոն\s*\|\s*([^{}]*?)\s*\}\}", r"\1", text)
        if new_text == text:
            break
        text = new_text
    if "{{" in text or "}}" in text:
        return None, "has_template"
    # Unwrap simple presentational inline tags <big>, <small>, <center>, <b>, <i>
    text = re.sub(r"</?(?:big|small|center|b|i)\s*>", "", text, flags=re.IGNORECASE)
    if re.search(r"</?[a-zA-Z][^>]*>", text):
        return None, "has_html_tag"
    # Strip wiki bold/italic apostrophe markers (''' and '')
    text = text.replace("'''", "").replace("''", "")
    text = html.unescape(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = unicodedata.normalize("NFC", text)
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
            # Collapse internal runs of multiple spaces (common typo in wikisource)
            ln_clean = re.sub(r" {2,}", " ", ln.strip())
            out_lines.append(ln_clean)
    while out_lines and not out_lines[-1]:
        out_lines.pop()
    cleaned = "\n".join(out_lines)
    for ch in cleaned:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF) or (cp < 0x20 and ch != "\n"):
            return None, "has_bad_char"
    if len(cleaned) < 600 or len(cleaned) > 4000:
        return None, "bad_length"
    alpha = [c for c in cleaned if c.isalpha()]
    if not alpha:
        return None, "no_alpha"
    armn = sum(1 for c in alpha if "ARMENIAN" in unicodedata.name(c, ""))
    cyrl = sum(1 for c in alpha if "CYRILLIC" in unicodedata.name(c, ""))
    lat = sum(1 for c in alpha if "LATIN" in unicodedata.name(c, ""))
    if armn + cyrl + lat != len(alpha):
        bad = next(
            c for c in alpha
            if not any(s in unicodedata.name(c, "") for s in ("ARMENIAN", "CYRILLIC", "LATIN"))
        )
        return None, f"unexpected_script:{bad}"
    if armn / len(alpha) < 0.85:
        return None, "too_little_armenian"
    return cleaned, None


def fetch_page_and_check(pnum: int) -> dict | None:
    title = f"Էջ:{DJVU_NAME}/{pnum}"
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
    # Body pages start around DjVu p.12 (preface ends ~p.11) through p.167
    body_candidates = [n for n in q4_nums if 12 <= n <= 167]
    print(f"Found {len(q4_nums)} q4 pages total; {len(body_candidates)} in body range 12..167")

    # Evenly sample 60 candidates across the full body span so the final 40 span the book
    n_sample = min(len(body_candidates), 60)
    step = len(body_candidates) / float(n_sample)
    sampled = sorted({body_candidates[int(i * step)] for i in range(n_sample)})

    accepted: list[dict] = []
    rejected: dict[str, int] = {}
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
        printed_p = pnum - 3  # p120 carries printed folio 117
        pid = f"hy-tantikin-1889-p{pnum:03d}"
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
            "stratum": "N86",
            "track": "depth",
            "page_id": pid,
            "source": "hy-wikisource-tantikin-1889",
            "collection": "Hakob Melik-Bakhtamyan, Տանտիկին և խոհանոց (Tiflis: H. Martirosyants Press, 1889)",
            "language": "Armenian",
            "script": "Armn",
            "era": "Late 19th century (1889, Tiflis printed cookbook/domestic manual, classical orthography)",
            "document_date": "1889",
            "document_type": "standard_print",
            "kind": "Cookbook/domestic manual (1889 Eastern Armenian printed book, classical orthography)",
            "publication_city": "Tbilisi",
            "publication_country": "Russian Empire (Georgia)",
            "printed_folio": str(printed_p),
            "source_page": pnum,
            "source_pdf_page": pnum,
            "source_pdf_sha256": djvu_sha,
            "source_djvu_sha256": djvu_sha,
            "source_reference": f"Էջ:{DJVU_NAME}/{pnum}@{rec['revid']}",
            "reference_revision": rec["revid"],
            "reference_quality": 4,
            "reference_url": f"https://hy.wikisource.org/wiki/Special:PermanentLink/{rec['revid']}",
            "reference_frame": "hy.wikisource.org ProofreadPage q4",
            "reference_xml_sha256": "",
            "edition_url": EDITION_URL,
            "work_url": WORK_URL,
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
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION_NOTE,
        }
        source_pairs.append(sp_row)
        draw_rows.append({
            "stratum": "N86",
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
        "stratum": "N86",
        "track": "depth",
        "tier": 1,
        "language": "Armenian",
        "script": "Armn",
        "period": "1750_1900",
        "document_type": "standard_print",
        "work": "Hakob Melik-Bakhtamyan, Տանտիկին և խոհանոց (Housewife and Cuisine, Part I; Tiflis: H. Martirosyants Press, 1889)",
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
            "All 40 pages verified ProofreadPage quality level 4 (Հաստատված) on "
            "hy.wikisource.org with >=2 distinct human contributors (bots excluded)."
        ),
    }
    (STAGE / "gt_review.json").write_text(json.dumps(gt_review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nDONE! {len(source_pairs)} pages, {total_chars} chars, {total_lines} lines")
    print(f"source-pairs.jsonl sha256: {gt_review['source_pairs_sha256']}")
    print(f"draw.jsonl sha256: {gt_review['draw_sha256']}")
    print(f"human contributors: {sorted(all_humans)}")
    print(f"rejected: {rejected}")


if __name__ == "__main__":
    main()
