#!/usr/bin/env python3
"""Stage and prepare N79: 1937 Ukrainian printed memoir (Lviv, pre-Soviet orthography).

Source: Ukrainian Wikisource (uk.wikisource.org), Категорія:Перевірені сторінки
(ProofreadPage quality level 4, verified >=2 distinct human contributors per page,
bots excluded) and Wikimedia Commons DjVu scan (Public domain).

Work: Antin Kravs (Антін Кравс), *За українську справу. Спомини про III. корпус
У.Г.А. після переходу за Збруч* (Lviv: Видавнича кооператива «Червона калина», 1937).
Fills the Ukrainian standard-print depth gap (`1900_present` × `standard print`).
Distinct from N60 (1919–1935 archival Ukrainian handwritten/mixed documents from ЦДАВО).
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

STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-depth-n79-uk-kravs"
RAW = STAGE / "raw"
PAGES = STAGE / "pages"
TRUTH = STAGE / "truth"
DJVU_NAME = "Антін Кравс. За українську справу. Спомини про ІІІ. корпус У.Г.А. після переходу за Збруч (1937).djvu"
DJVU_PATH = RAW / "Kravs_1937.djvu"
DJVU_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/1/18/"
    "%D0%90%D0%BD%D1%82%D1%96%D0%BD_%D0%9A%D1%80%D0%B0%D0%B2%D1%81._%D0%97%D0%B0_"
    "%D1%83%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D1%81%D1%8C%D0%BA%D1%83_%D1%81%D0%BF%D1%80%D0%B0%D0%B2%D1%83._"
    "%D0%A1%D0%BF%D0%BE%D0%BC%D0%B8%D0%BD%D0%B8_%D0%BF%D1%80%D0%BE_%D0%86%D0%86%D0%86._"
    "%D0%BA%D0%BE%D1%80%D0%BF%D1%83%D1%81_%D0%A3.%D0%93.%D0%90._%D0%BF%D1%96%D1%81%D0%BB%D1%8F_"
    "%D0%BF%D0%B5%D1%80%D0%B5%D1%85%D0%BE%D0%B4%D1%83_%D0%B7%D0%B0_%D0%97%D0%B1%D1%80%D1%83%D1%87_%281937%29.djvu"
)
COMMONS_ITEM_URL = (
    "https://commons.wikimedia.org/wiki/File:"
    "%D0%90%D0%BD%D1%82%D1%96%D0%BD_%D0%9A%D1%80%D0%B0%D0%B2%D1%81._%D0%97%D0%B0_"
    "%D1%83%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D1%81%D1%8C%D0%BA%D1%83_%D1%81%D0%BF%D1%80%D0%B0%D0%B2%D1%83._"
    "%D0%A1%D0%BF%D0%BE%D0%BC%D0%B8%D0%BD%D0%B8_%D0%BF%D1%80%D0%BE_%D0%86%D0%86%D0%86._"
    "%D0%BA%D0%BE%D1%80%D0%BF%D1%83%D1%81_%D0%A3.%D0%93.%D0%90._%D0%BF%D1%96%D1%81%D0%BB%D1%8F_"
    "%D0%BF%D0%B5%D1%80%D0%B5%D1%85%D0%BE%D0%B4%D1%83_%D0%B7%D0%B0_%D0%97%D0%B1%D1%80%D1%83%D1%87_(1937).djvu"
)

HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0 (https://github.com/ArchiveSuite; archival OCR benchmark)"}
TARGET_PAGES = 40
TARGET_WIDTH = 1200
BOT_EXACT = {"MediaWiki default", "Bot", "Maintenance script"}

CONTAMINATION_NOTE = (
    "Pending pinned CHURRO-DS audit update; 1937 Ukrainian printed memoir "
    "(Antin Kravs, Lviv, Chervona Kalyna) drawn from Ukrainian Wikisource "
    "Перевірені сторінки (ProofreadPage quality level 4, >=2 distinct human contributors per page, "
    "bots excluded) with pinned Special:PermanentLink revisions. Bench images stay outside the "
    "published repo (publish_image: false). Exclude CHURRO-3B/CHURRO-DS-trained and Ukrainian "
    "Wikisource-trained models from independent N79 comparisons. General model training exposure is unknown."
)
CONVENTION = (
    "Standard printed Ukrainian book page scan from Antin Kravs, *За українську справу. "
    "Спомини про III. корпус У.Г.А. після переходу за Збруч* (Lviv: Видавнича кооператива "
    "«Червона калина», 1937). Read the printed body prose in reading order as double-validated "
    "on Ukrainian Wikisource (ProofreadPage quality level 4 / Перевірені сторінки, >=2 distinct "
    "human contributors per page). Preserves authentic 1937 Western Ukrainian orthography "
    "(e.g. ґ, лє, ль, -и в род. відм. like 'приявности'), Ukrainian quotes ('« »'), dialogue/clause "
    "em-dashes, and occasional Roman numerals (e.g. 'III.', 'V.'). Rejoins intra-page line-wrap "
    "hyphens per uk.wikisource ProofreadPage convention; omits ProofreadPage chrome (<noinclude>, "
    "<nowiki/>), NFC-normalized."
)
LICENCE = (
    "Page scans: Wikimedia Commons (Public domain). "
    "Transcriptions: Ukrainian Wikisource (uk.wikisource.org, ProofreadPage quality level 4 / "
    "Перевірені сторінки), CC BY-SA 4.0."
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
            req = urllib.request.Request("https://uk.wikisource.org/w/api.php", data=data, headers=HEADERS)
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
    prefix = f"Сторінка:{DJVU_NAME}/"
    while True:
        params = {
            "action": "query",
            "list": "search",
            "srnamespace": "104",
            "srsearch": f'incategory:"Перевірені сторінки" intitle:"Антін Кравс. За українську справу"',
            "srlimit": "500",
        }
        params.update(cont)
        d = post_json(params)
        for hit in d.get("query", {}).get("search", []):
            title = hit["title"]
            if title.startswith(prefix):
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
    text = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<nowiki\s*/>", "", text, flags=re.IGNORECASE)
    text = html.unescape(text)
    if "{{" in text or "}}" in text:
        return None, "has_template"
    if "[[" in text or "]]" in text:
        return None, "has_wikilink"
    if "<ref" in text.lower() or "<poem" in text.lower() or "<table" in text.lower() or "<div" in text.lower():
        return None, "has_complex_tag"
    if re.search(r"</?[a-zA-Z][^>]*>", text):
        return None, "has_html_tag"
    if "'''" in text or "''" in text:
        return None, "has_wiki_italics"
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
            out_lines.append(ln.strip())
    while out_lines and not out_lines[-1]:
        out_lines.pop()
    cleaned = "\n".join(out_lines)
    for ch in cleaned:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF) or (cp < 0x20 and ch != "\n"):
            return None, "has_bad_char"
    if len(cleaned) < 1000 or len(cleaned) > 3500:
        return None, "bad_length"
    alpha = [c for c in cleaned if c.isalpha()]
    if not alpha:
        return None, "no_alpha"
    cyr = sum(1 for c in alpha if "CYRILLIC" in unicodedata.name(c, ""))
    lat = sum(1 for c in alpha if "LATIN" in unicodedata.name(c, ""))
    if cyr + lat != len(alpha):
        bad = next(c for c in alpha if "CYRILLIC" not in unicodedata.name(c, "") and "LATIN" not in unicodedata.name(c, ""))
        return None, f"unexpected_script:{bad}"
    if cyr / len(alpha) < 0.90:
        return None, "too_little_cyrillic"
    return cleaned, None


def fetch_page_and_check(pnum: int) -> dict | None:
    title = f"Сторінка:{DJVU_NAME}/{pnum}"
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
    # Body pages start at DjVu p.9 (printed p.5) and end before p.104 (errata)
    body_candidates = [n for n in q4_nums if 11 <= n <= 103]
    print(f"Found {len(q4_nums)} q4 pages total; {len(body_candidates)} in body range 11..103")

    n_sample = min(len(body_candidates), 80)
    step = len(body_candidates) / float(n_sample)
    sampled = sorted({body_candidates[int(i * step)] for i in range(n_sample)})

    accepted: list[dict] = []
    rejected: dict[str, int] = {}
    for n in sampled:
        if len(accepted) >= TARGET_PAGES:
            break
        res = fetch_page_and_check(n)
        time.sleep(0.15)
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
            time.sleep(0.15)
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
        printed_p = pnum - 4  # Index pagelist: 9=5
        pid = f"uk-kravs-1937-p{pnum:03d}"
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
            "stratum": "N79",
            "track": "depth",
            "page_id": pid,
            "source": "uk-wikisource-kravs-1937",
            "collection": "Antin Kravs, За українську справу (Lviv: Chervona Kalyna, 1937)",
            "language": "Ukrainian",
            "script": "Cyrl",
            "era": "20th century (1937, Lviv printed memoir, pre-Soviet orthography)",
            "document_date": "1937",
            "document_type": "standard print",
            "kind": "Standard print (1937 Ukrainian historical memoir, pre-Soviet orthography)",
            "publication_city": "Lviv",
            "publication_country": "Poland",
            "printed_folio": str(printed_p),
            "source_page": pnum,
            "source_pdf_page": pnum,
            "source_pdf_sha256": djvu_sha,
            "source_djvu_sha256": djvu_sha,
            "source_reference": f"Сторінка:{DJVU_NAME}/{pnum}@{rec['revid']}",
            "reference_revision": rec["revid"],
            "reference_quality": 4,
            "reference_url": f"https://uk.wikisource.org/wiki/Special:PermanentLink/{rec['revid']}",
            "reference_frame": "uk.wikisource.org ProofreadPage q4",
            "reference_xml_sha256": "",
            "edition_url": "https://uk.wikisource.org/wiki/%D0%86%D0%BD%D0%B4%D0%B5%D0%BA%D1%81:%D0%90%D0%BD%D1%82%D1%96%D0%BD_%D0%9A%D1%80%D0%B0%D0%B2%D1%81._%D0%97%D0%B0_%D1%83%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D1%81%D1%8C%D0%BA%D1%83_%D1%81%D0%BF%D1%80%D0%B0%D0%B2%D1%83._%D0%A1%D0%BF%D0%BE%D0%BC%D0%B8%D0%BD%D0%B8_%D0%BF%D1%80%D0%BE_%D0%86%D0%86%D0%86._%D0%BA%D0%BE%D1%80%D0%BF%D1%83%D1%81_%D0%A3.%D0%93.%D0%90._%D0%BF%D1%96%D1%81%D0%BB%D1%8F_%D0%BF%D0%B5%D1%80%D0%B5%D1%85%D0%BE%D0%B4%D1%83_%D0%B7%D0%B0_%D0%97%D0%B1%D1%80%D1%83%D1%87_(1937).djvu",
            "work_url": "https://uk.wikisource.org/wiki/%D0%97%D0%B0_%D1%83%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D1%81%D1%8C%D0%BA%D1%83_%D1%81%D0%BF%D1%80%D0%B0%D0%B2%D1%83",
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
            "stratum": "N79",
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
        "stratum": "N79",
        "track": "depth",
        "tier": 1,
        "language": "Ukrainian",
        "script": "Cyrl",
        "period": "1900_present",
        "document_type": "standard print",
        "work": "Antin Kravs, За українську справу. Спомини про III. корпус У.Г.А. після переходу за Збруч (Lviv: Chervona Kalyna, 1937)",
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
            "All 40 pages verified ProofreadPage quality level 4 (Перевірені сторінки) on "
            "uk.wikisource.org with >=2 distinct human contributors (bots excluded)."
        ),
    }
    (STAGE / "gt_review.json").write_text(json.dumps(gt_review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nDONE! {len(source_pairs)} pages, {total_chars} chars, {total_lines} lines")
    print(f"source-pairs.jsonl sha256: {gt_review['source_pairs_sha256']}")
    print(f"human contributors: {sorted(all_humans)}")
    print(f"rejected: {rejected}")


if __name__ == "__main__":
    main()
