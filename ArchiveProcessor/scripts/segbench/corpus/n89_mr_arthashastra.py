#!/usr/bin/env python3
"""Stage and prepare N89: 1910 Marathi economics textbook (*अर्थशास्त्राचीं मूलतत्वें*).

Source: Marathi Wikisource (mr.wikisource.org), वर्ग:प्रमाणित
(ProofreadPage quality level 4, verified >=2 distinct human contributors per page,
bots excluded) and Wikimedia Commons PDF scan (Public domain).

Work: Govind Chimnaji Bhate (गोविंद चिमणाजी भाटे, d. 1946),
*अर्थशास्त्राचीं मूलतत्वें* (*Arthashastrachi Mulatatwe* / Principles of Economics,
1910). Fills the zero-strata Marathi (Devanagari) gap in Track 2 (`W52.bench-expand-depth`).
Preserves authentic 1910 Marathi orthography (including final anusvara conventions
such as `अर्थशास्त्राचीं`, `होणें`, `आहेत`) and Devanagari digits (`१८९८`, etc.).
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

STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-depth-n89-mr-arthashastra"
RAW = STAGE / "raw"
PAGES = STAGE / "pages"
TRUTH = STAGE / "truth"

PREFIX_NAME = "Arth shastrachi multatve cropped.pdf"
PDF_PATH = RAW / "Arthashastrachi_Mulatatwe_1910.pdf"
PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/a/ab/"
    "%E0%A4%85%E0%A4%B0%E0%A5%8D%E0%A4%A5%E0%A4%B6%E0%A4%BE%E0%A4%B8%E0%A5%8D%E0%A4%A4%E0%A5%8D%E0%A4%B0%E0%A4%BE%E0%A4%9A%E0%A5%80%E0%A4%82_"
    "%E0%A4%AE%E0%A5%81%E0%A4%B2%E0%A4%A4%E0%A4%A4%E0%A5%8D%E0%A4%B5%E0%A5%87%E0%A4%82_"
    "%28Arthashastrachi_Mulatatwe%29.pdf"
)
COMMONS_ITEM_URL = (
    "https://commons.wikimedia.org/wiki/File:"
    "%E0%A4%85%E0%A4%B0%E0%A5%8D%E0%A4%A5%E0%A4%B6%E0%A4%BE%E0%A4%B8%E0%A5%8D%E0%A4%A4%E0%A5%8D%E0%A4%B0%E0%A4%BE%E0%A4%9A%E0%A5%80%E0%A4%82_"
    "%E0%A4%AE%E0%A5%81%E0%A4%B2%E0%A4%A4%E0%A4%A4%E0%A5%8D%E0%A4%B5%E0%A5%87%E0%A4%82_"
    "(Arthashastrachi_Mulatatwe).pdf"
)
EDITION_URL = (
    "https://mr.wikisource.org/wiki/"
    "%E0%A4%85%E0%A4%A8%E0%A5%81%E0%A4%95%E0%A5%8D%E0%A4%B0%E0%A4%AE%E0%A4%A3%E0%A4%BF%E0%A4%95%E0%A4%BE:"
    "Arth_shastrachi_multatve_cropped.pdf"
)
WORK_URL = (
    "https://mr.wikisource.org/wiki/"
    "%E0%A4%85%E0%A4%B0%E0%A5%8D%E0%A4%A5%E0%A4%B6%E0%A4%BE%E0%A4%B8%E0%A5%8D%E0%A4%A4%E0%A5%8D%E0%A4%B0%E0%A4%BE%E0%A4%9A%E0%A5%80_"
    "%E0%A4%AE%E0%A5%82%E0%A4%B2%E0%A4%A4%E0%A4%A4%E0%A5%8D%E0%A4%B5%E0%A5%87"
)

EXPECTED_PDF_SIZE = 161258537
HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival OCR benchmark)"}
TARGET_PAGES = 40
TARGET_WIDTH = 1200
BOT_EXACT = {"MediaWiki default", "Bot", "Maintenance script"}

CONTAMINATION_NOTE = (
    "Pending pinned CHURRO-DS audit update; 1910 Marathi economics textbook "
    "(Govind Chimnaji Bhate, Arthashastrachi Mulatatwe, 1910) drawn from Marathi Wikisource "
    "वर्ग:प्रमाणित (ProofreadPage quality level 4, >=2 distinct human contributors per page, "
    "bots excluded) with pinned Special:PermanentLink revisions. Bench images stay outside "
    "the published repo (publish_image: false). Exclude CHURRO-3B/CHURRO-DS-trained and "
    "Marathi Wikisource-trained models from independent N89 comparisons. General model "
    "training exposure is unknown."
)
CONVENTION = (
    "Early-20th-century Marathi printed economics textbook page scan from Govind Chimnaji "
    "Bhate, *अर्थशास्त्राचीं मूलतत्वें* (*Arthashastrachi Mulatatwe*, 1910). Read the printed "
    "Devanagari body text (headings and body prose) in reading order, as double-validated on "
    "Marathi Wikisource (ProofreadPage quality level 4 / प्रमाणित, >=2 distinct human "
    "contributors per page). Preserves authentic 1910 Marathi orthography (including historical "
    "final anusvara conventions) and Devanagari digits. Unwraps display-only ProofreadPage "
    "center/larger/bold/italic markup and line breaks; omits running heads, folios, and "
    "<noinclude> chrome. NFC-normalized."
)
LICENCE = (
    "Page scans: Wikimedia Commons (Public domain in India, author d. 1946). "
    "Transcriptions: Marathi Wikisource (mr.wikisource.org, ProofreadPage quality level 4 / "
    "प्रमाणित), CC BY-SA 4.0."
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
    for attempt in range(5):
        try:
            req = urllib.request.Request("https://mr.wikisource.org/w/api.php", data=data, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")


def ensure_pdf() -> str:
    RAW.mkdir(parents=True, exist_ok=True)
    if PDF_PATH.exists() and PDF_PATH.stat().st_size == EXPECTED_PDF_SIZE:
        return sha256_bytes(PDF_PATH.read_bytes())
    tmp = PDF_PATH.with_suffix(".pdf.part")
    # Preserve any partial download from an earlier interrupted run
    if PDF_PATH.exists() and not tmp.exists():
        PDF_PATH.replace(tmp)
    for attempt in range(12):
        have = tmp.stat().st_size if tmp.exists() else 0
        if have == EXPECTED_PDF_SIZE:
            break
        if have > EXPECTED_PDF_SIZE:
            tmp.unlink()
            have = 0
        hdrs = dict(HEADERS)
        if have > 0:
            hdrs["Range"] = f"bytes={have}-"
        print(f"Downloading PDF attempt {attempt + 1}: starting at byte {have:,}/{EXPECTED_PDF_SIZE:,}...")
        try:
            req = urllib.request.Request(PDF_URL, headers=hdrs)
            with urllib.request.urlopen(req, timeout=180) as r:
                status = getattr(r, "status", 200)
                mode = "ab" if (have > 0 and status == 206) else "wb"
                if mode == "wb":
                    have = 0
                with open(tmp, mode) as f:
                    while True:
                        chunk = r.read(512 * 1024)
                        if not chunk:
                            break
                        f.write(chunk)
                        have += len(chunk)
            if have == EXPECTED_PDF_SIZE:
                break
        except Exception as e:
            print(f"  chunk interrupted at {have:,}: {e}")
            time.sleep(2.0 * min(attempt + 1, 5))
    final_size = tmp.stat().st_size if tmp.exists() else 0
    assert final_size == EXPECTED_PDF_SIZE, f"PDF size mismatch: got {final_size}, expected {EXPECTED_PDF_SIZE}"
    tmp.replace(PDF_PATH)
    # Sanity-check PDF structure
    subprocess.run(["pdfinfo", str(PDF_PATH)], check=True, stdout=subprocess.DEVNULL)
    return sha256_bytes(PDF_PATH.read_bytes())


def list_q4_pages() -> list[int]:
    q4_nums: list[int] = []
    cont: dict = {}
    prefix = f"पान:{PREFIX_NAME}/"
    while True:
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": "वर्ग:प्रमाणित",
            "cmnamespace": "104",
            "cmlimit": "500",
            "cmprop": "title",
            "cmstartsortkeyprefix": PREFIX_NAME,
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
    text = text.replace("\ufeff", "").replace("\u200b", "")
    # Reject pages with complex tags/tables/refs/poems/links/image crops
    low = text.lower()
    if any(tok in low for tok in ("<ref", "<poem", "<table", "<div", "{|", "|}", "[[", "]]", "css image crop", "nop")):
        return None, "has_complex_markup"
    # Strip simple paragraph-indent {{gap}} / {{gap|...}} templates
    text = re.sub(r"\{\{\s*gap(?:\|[^{}]*)?\}\}", "", text, flags=re.IGNORECASE)
    # Unwrap simple display templates {{center|...}}, {{x-larger|...}}, etc.
    for _ in range(5):
        new_text = re.sub(
            r"\{\{\s*(?:center|c|larger|x-larger|xx-larger|xxx-larger|xxxx-larger|smaller|right|left)\s*\|\s*([^{}]*?)\s*\}\}",
            r"\1",
            text,
            flags=re.IGNORECASE,
        )
        if new_text == text:
            break
        text = new_text
    if "{{" in text or "}}" in text:
        return None, "has_template"
    # Convert <br> tags to newlines, unwrap presentational inline tags
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</?(?:big|small|center|b|i|u|sup|sub|span)\b[^>]*>", "", text, flags=re.IGNORECASE)
    if re.search(r"</?[a-zA-Z][^>]*>", text):
        return None, "has_html_tag"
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
            ln_clean = re.sub(r" {2,}", " ", ln.strip())
            out_lines.append(ln_clean)
    while out_lines and not out_lines[-1]:
        out_lines.pop()
    cleaned = "\n".join(out_lines)
    for ch in cleaned:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF) or (cp < 0x20 and ch != "\n"):
            return None, "has_bad_char"
    if len(cleaned) < 600 or len(cleaned) > 4500:
        return None, "bad_length"
    alpha = [c for c in cleaned if c.isalpha()]
    if not alpha:
        return None, "no_alpha"
    deva = sum(1 for c in alpha if "DEVANAGARI" in unicodedata.name(c, ""))
    lat = sum(1 for c in alpha if "LATIN" in unicodedata.name(c, ""))
    if deva + lat != len(alpha):
        bad = next(
            c for c in alpha
            if not any(s in unicodedata.name(c, "") for s in ("DEVANAGARI", "LATIN"))
        )
        return None, f"unexpected_script:{bad!r}"
    if deva / len(alpha) < 0.85:
        return None, "too_little_devanagari"
    return cleaned, None


def fetch_page_and_check(pnum: int) -> dict | None:
    title = f"पान:{PREFIX_NAME}/{pnum}"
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
    tmp_prefix = out_path.with_suffix("")
    subprocess.run(
        [
            "pdftoppm",
            "-jpeg",
            "-jpegopt", "quality=92",
            "-scale-to-x", str(TARGET_WIDTH),
            "-scale-to-y", "-1",
            "-f", str(pnum),
            "-l", str(pnum),
            "-singlefile",
            str(PDF_PATH),
            str(tmp_prefix),
        ],
        check=True,
    )
    rendered = tmp_prefix.with_suffix(".jpg")
    if rendered != out_path:
        rendered.replace(out_path)
    with Image.open(out_path) as im:
        w, h = im.size
    return w, h, sha256_bytes(out_path.read_bytes())


def main() -> None:
    STAGE.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    PAGES.mkdir(parents=True, exist_ok=True)
    TRUTH.mkdir(parents=True, exist_ok=True)

    pdf_sha = ensure_pdf()
    print(f"PDF ready: sha256={pdf_sha} ({PDF_PATH.stat().st_size} bytes)")

    q4_nums = list_q4_pages()
    # Body pages start at PDF p.13 (printed p.1); exclude front/back matter (<13 or >540)
    body_candidates = [n for n in q4_nums if 14 <= n <= 500]
    print(f"Found {len(q4_nums)} q4 pages total; {len(body_candidates)} in body range 14..500")

    n_sample = min(len(body_candidates), 55)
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
        pid = f"mr-arthashastra-1910-p{pnum:03d}"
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
            "stratum": "N89",
            "track": "depth",
            "page_id": pid,
            "source": "mr-wikisource-arthashastra-1910",
            "collection": "Govind Chimnaji Bhate, अर्थशास्त्राचीं मूलतत्वें (Arthashastrachi Mulatatwe, 1910)",
            "language": "Marathi",
            "script": "Deva",
            "era": "Early 20th century (1910, Marathi printed economics textbook)",
            "document_date": "1910",
            "document_type": "standard_print",
            "kind": "Economics textbook (1910 Marathi printed book, historical orthography)",
            "publication_city": "Pune",
            "publication_country": "British India (Maharashtra)",
            "source_page": pnum,
            "source_pdf_page": pnum,
            "source_pdf_sha256": pdf_sha,
            "source_reference": f"पान:{PREFIX_NAME}/{pnum}@{rec['revid']}",
            "reference_revision": rec["revid"],
            "reference_quality": 4,
            "reference_url": f"https://mr.wikisource.org/wiki/Special:PermanentLink/{rec['revid']}",
            "reference_frame": "mr.wikisource.org ProofreadPage q4",
            "reference_xml_sha256": "",
            "edition_url": EDITION_URL,
            "work_url": WORK_URL,
            "item_url": f"{COMMONS_ITEM_URL}?page={pnum}",
            "image_url": f"{PDF_URL}#page={pnum}",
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
            "stratum": "N89",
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
        "stratum": "N89",
        "track": "depth",
        "tier": 1,
        "language": "Marathi",
        "script": "Deva",
        "period": "1900_present",
        "document_type": "standard_print",
        "work": "Govind Chimnaji Bhate, अर्थशास्त्राचीं मूलतत्वें (Arthashastrachi Mulatatwe, 1910)",
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "human_contributors": sorted(all_humans),
        "min_humans_per_page": min(len(r["human_contributors"]) for r in source_pairs),
        "source_pdf_sha256": pdf_sha,
        "source_pairs_sha256": sha256_bytes(sp_bytes),
        "draw_sha256": sha256_bytes(draw_bytes),
        "rejected_counts": rejected,
        "notes": (
            "All 40 pages verified ProofreadPage quality level 4 (प्रमाणित) on "
            "mr.wikisource.org with >=2 distinct human contributors (bots excluded)."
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
