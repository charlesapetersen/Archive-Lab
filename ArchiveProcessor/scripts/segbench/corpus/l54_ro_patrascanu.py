#!/usr/bin/env python3
"""Stage and prepare L54: 1945 Romanian historical monograph (*Sub trei dictaturi*).

Source: Romanian Wikisource (ro.wikisource.org), Category:Validat
(ProofreadPage quality level 4, verified >=2 distinct human contributors per page,
bots excluded) and Wikimedia Commons PDF scan (Public domain).

Work: Lucrețiu Pătrășcanu, *Sub trei dictaturi* (Bucharest: Editura Forum, 1945).
Fills the **Romanian** depth gap (0 active strata prior to L54):
`1900_present` × `standard print` (historical/political monograph, pre-1953
Romanian orthography with `â`/`î`, `ș`/`ț` comma-below Unicode, `dela`/`pentrucă`/
`subt`, Romanian quotation marks `„…”`).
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

STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-depth-l54-ro-patrascanu"
RAW = STAGE / "raw"
PAGES = STAGE / "pages"
TRUTH = STAGE / "truth"
PDF_NAME = "Sub trei dictaturi (Lucrețiu Pătrășcanu, 1945).pdf"
PDF_PATH = RAW / "Sub_trei_dictaturi_1945.pdf"
PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/e/e0/"
    "Sub_trei_dictaturi_%28Lucre%C8%9Biu_P%C4%83tr%C4%83%C8%99canu%2C_1945%29.pdf"
)
COMMONS_ITEM_URL = (
    "https://commons.wikimedia.org/wiki/File:"
    "Sub_trei_dictaturi_(Lucre%C8%9Biu_P%C4%83tr%C4%83%C8%99canu,_1945).pdf"
)
EDITION_URL = (
    "https://ro.wikisource.org/wiki/"
    "Index:Sub_trei_dictaturi_(Lucre%C8%9Biu_P%C4%83tr%C4%83%C8%99canu,_1945).pdf"
)
WORK_URL = "https://ro.wikisource.org/wiki/Sub_trei_dictaturi"

HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival OCR benchmark)"}
TARGET_DPI = 220
TARGET_PAGES = 40
BOT_EXACT = {"MediaWiki default", "Bot", "Maintenance script"}

CONTAMINATION_NOTE = (
    "Pending pinned CHURRO-DS audit update; 1945 Romanian historical monograph "
    "(Lucrețiu Pătrășcanu, Sub trei dictaturi, Bucharest, Editura Forum, 1945) drawn from "
    "Romanian Wikisource Category:Validat (ProofreadPage quality level 4, >=2 distinct human "
    "contributors per page, bots excluded) with pinned Special:PermanentLink revisions. Bench "
    "images stay outside the published repo (publish_image: false). Exclude CHURRO-3B/CHURRO-DS-trained "
    "and Romanian Wikisource-trained models from independent L54 comparisons. General model training "
    "exposure is unknown."
)
CONVENTION = (
    "Mid-20th-century Romanian printed monograph page scan from Lucrețiu Pătrășcanu, "
    "*Sub trei dictaturi* (Bucharest: Editura Forum, 1945). Read the printed body prose in "
    "reading order followed by any page-bottom footnotes, as double-validated on Romanian "
    "Wikisource (ProofreadPage quality level 4 / Validat, >=2 distinct human contributors per "
    "page). Preserves authentic 1945 pre-reform Romanian orthography (e.g. dela, pentrucă, subt, "
    "â/î, printr’unul), comma-below Unicode diacritics (ș U+0219, ț U+021B, Ș U+0218, Ț U+021A, "
    "ă, â, î), and Romanian quotation marks („ ”). Omits running heads, folios, and ProofreadPage "
    "chrome (<noinclude>). NFC-normalized."
)
LICENCE = (
    "Page scans: Wikimedia Commons (Public domain). "
    "Transcriptions: Romanian Wikisource (ro.wikisource.org, ProofreadPage quality level 4 / "
    "Validat), CC BY-SA 4.0."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_bot(username: str) -> bool:
    u = username.strip()
    if not u or u in BOT_EXACT:
        return True
    low = u.lower()
    return low.endswith("bot") or "bot " in low or low == "commonsdelinker"


def post_json(params: dict[str, str]) -> dict:
    params = dict(params, format="json")
    data = urllib.parse.urlencode(params).encode("utf-8")
    for attempt in range(4):
        try:
            req = urllib.request.Request("https://ro.wikisource.org/w/api.php", data=data, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("unreachable")


def ensure_pdf() -> str:
    RAW.mkdir(parents=True, exist_ok=True)
    if not PDF_PATH.exists():
        print(f"Downloading PDF -> {PDF_PATH} ...")
        req = urllib.request.Request(PDF_URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=180) as r:
            PDF_PATH.write_bytes(r.read())
    return sha256_bytes(PDF_PATH.read_bytes())


def list_q4_pages() -> list[int]:
    prefix = f"Pagină:{PDF_NAME}/"
    nums: list[int] = []
    cont: dict[str, str] = {}
    while True:
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": "Category:Validat",
            "cmlimit": "500",
        }
        params.update(cont)
        d = post_json(params)
        for m in d.get("query", {}).get("categorymembers", []):
            title = m["title"]
            if title.startswith(prefix):
                tail = title[len(prefix):]
                if tail.isdigit():
                    nums.append(int(tail))
        if "continue" in d:
            cont = d["continue"]
        else:
            break
    # Keep body pages only (exclude covers/front-matter p1..p6 and back covers p260..p264)
    return sorted(n for n in set(nums) if 7 <= n <= 258)


def _split_top_level(s: str, sep: str = "|") -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth_br = 0
    depth_sq = 0
    i = 0
    while i < len(s):
        two = s[i:i + 2]
        if two == "{{":
            depth_br += 1
            buf.append(two)
            i += 2
            continue
        if two == "}}" and depth_br > 0:
            depth_br -= 1
            buf.append(two)
            i += 2
            continue
        if two == "[[":
            depth_sq += 1
            buf.append(two)
            i += 2
            continue
        if two == "]]" and depth_sq > 0:
            depth_sq -= 1
            buf.append(two)
            i += 2
            continue
        if s[i] == sep and depth_br == 0 and depth_sq == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(s[i])
        i += 1
    parts.append("".join(buf))
    return parts


def _render_template(name: str, args: list[str]) -> str:
    if name in ("dhr", "br", "linie", "rule", "pagequality"):
        return ""
    if name in ("c", "center", "centrat", "mai mare", "larger", "mare", "mic", "smaller", "small",
                "sc", "majuscule", "smallcaps", "dreapta", "right", "stânga", "left", "bloc",
                "block", "nobr", "nowrap", "i", "b", "u", "spațiat", "sp", "ls", "rezumat"):
        # For templates with named params, take positional value
        pos = [a for a in args if not re.match(r"^\s*(?:align|style|class|width|size|em)\s*=", a, re.I)]
        return pos[0] if pos else ""
    if name in ("cratimă", "hyphen", "cratima", "d1", "hws", "hwe", "s", "l1", "l2"):
        return args[0].strip() if args else ""
    if name in ("=",):
        return "="
    if name in ("---", "—"):
        return "—"
    if name in ("--", "–"):
        return "–"
    if name in ("*", "bullet"):
        return "·"
    if name in ("„", "“", "”"):
        return name
    if name == "sic":
        return args[0] if args else ""
    if args:
        return args[0]
    return ""


def _expand_templates(text: str) -> str:
    for _ in range(12):
        out: list[str] = []
        i = 0
        changed = False
        while i < len(text):
            if text[i:i + 2] == "{{":
                depth = 1
                j = i + 2
                while j < len(text) and depth > 0:
                    if text[j:j + 2] == "{{":
                        depth += 1
                        j += 2
                    elif text[j:j + 2] == "}}":
                        depth -= 1
                        j += 2
                    else:
                        j += 1
                if depth == 0:
                    inner = text[i + 2:j - 2]
                    parts = _split_top_level(inner)
                    name = parts[0].strip().lower()
                    args = parts[1:]
                    out.append(_render_template(name, args))
                    i = j
                    changed = True
                    continue
            out.append(text[i])
            i += 1
        text = "".join(out)
        if not changed or "{{" not in text:
            break
    return text


def clean_wikitext(raw: str) -> tuple[str | None, str | None]:
    s = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S | re.I)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<section\b[^>]*/?>", "", s, flags=re.I)
    s = s.replace("__NOEDITSECTION__", "").replace("__NOTOC__", "")
    s = re.sub(r"<references\s*/?>", "", s, flags=re.I)
    s = re.sub(r"<nowiki\s*/?>", "", s, flags=re.I)

    s = _expand_templates(s)

    footnotes: list[str] = []

    def _grab_ref(m: re.Match[str]) -> str:
        inner = m.group(1).strip()
        if inner:
            footnotes.append(inner)
        return ""

    s = re.sub(r"<ref\b[^>]*>(.*?)</ref>", _grab_ref, s, flags=re.S | re.I)
    s = re.sub(r"<ref\b[^>]*/?>", "", s, flags=re.I)

    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(
        r"</?(?:div|p|center|span|small|big|font|sup|sub|blockquote|table|tr|td|th|poem|u|i|b|s|em|strong)\b[^>]*>",
        "",
        s,
        flags=re.I,
    )
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    s = s.replace("'''", "").replace("''", "")
    s = re.sub(r"^----+\s*$", "", s, flags=re.M)
    s = html.unescape(s).replace("\u00a0", " ")

    if footnotes:
        fn_cleaned = []
        for fn in footnotes:
            fn = re.sub(r"</?(?:div|p|center|span|small|big|font|sup|sub|u|i|b|em|strong)\b[^>]*>", "", fn, flags=re.I)
            fn = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", fn)
            fn = fn.replace("'''", "").replace("''", "")
            fn = html.unescape(fn).replace("\u00a0", " ").strip()
            if fn:
                fn_cleaned.append(fn)
        if fn_cleaned:
            s = s.rstrip() + "\n\n" + "\n".join(fn_cleaned)

    s = unicodedata.normalize("NFC", s)

    out_lines: list[str] = []
    blank_run = 0
    for ln in s.splitlines():
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if not ln:
            blank_run += 1
            if blank_run == 1 and out_lines:
                out_lines.append("")
        else:
            blank_run = 0
            out_lines.append(ln)
    while out_lines and not out_lines[-1]:
        out_lines.pop()
    cleaned = "\n".join(out_lines)

    if any(tok in cleaned for tok in ("{", "}", "|", "[", "]", "<", ">", "__toc", "wst-", "colspan", "rowspan", "class=", "style=")):
        return None, "leftover_markup"
    for ch in cleaned:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF) or (cp < 0x20 and ch != "\n"):
            return None, f"has_bad_char:U+{cp:04X}"
    if len(cleaned) < 1200 or len(cleaned) > 3500:
        return None, f"bad_length:{len(cleaned)}"

    alpha = [c for c in cleaned if c.isalpha()]
    if not alpha:
        return None, "no_alpha"
    lat = 0
    for c in alpha:
        nm = unicodedata.name(c, "")
        fam = nm.split()[0] if nm else ""
        if fam != "LATIN":
            return None, f"unexpected_script:{c}({nm})"
        lat += 1
    if lat / len(alpha) < 0.99:
        return None, f"too_little_latin:{lat/len(alpha):.2f}"
    # Reject legacy cedilla ş/ţ if present
    if any(ch in cleaned for ch in ("ş", "Ş", "ţ", "Ţ")):
        return None, "legacy_cedilla"
    return cleaned, None


def fetch_page_and_check(pnum: int) -> dict | None:
    title = f"Pagină:{PDF_NAME}/{pnum}"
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
        return {"rejected": "<2_humans"}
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
    stem = out_path.with_suffix("")
    subprocess.run(
        [
            "pdftoppm", "-jpeg", "-jpegopt", "quality=92", "-r", str(TARGET_DPI),
            "-f", str(pnum), "-l", str(pnum), "-singlefile", str(PDF_PATH), str(stem),
        ],
        check=True,
    )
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

    candidates = list_q4_pages()
    print(f"Found {len(candidates)} candidate q4 body pages ({candidates[0]}..{candidates[-1]})")

    accepted: list[dict] = []
    rejected: dict[str, int] = {}
    for pnum in candidates:
        res = fetch_page_and_check(pnum)
        time.sleep(0.08)
        if res is None:
            rejected["missing"] = rejected.get("missing", 0) + 1
            continue
        if "rejected" in res:
            r = res["rejected"]
            key = r.split(":", 1)[0]
            rejected[key] = rejected.get(key, 0) + 1
            print(f"  [SKIP] p{pnum:03d}: {r}")
            continue
        accepted.append(res)

    print(f"Qualifying clean q4 body pages: {len(accepted)} (rejected={rejected})")
    assert len(accepted) >= TARGET_PAGES, f"Need >={TARGET_PAGES}, got {len(accepted)}"

    # Pick TARGET_PAGES evenly spaced across the book
    accepted.sort(key=lambda r: r["page_num"])
    if len(accepted) > TARGET_PAGES:
        step = (len(accepted) - 1) / (TARGET_PAGES - 1)
        chosen = [accepted[round(i * step)] for i in range(TARGET_PAGES)]
    else:
        chosen = accepted
    assert len({r["page_num"] for r in chosen}) == TARGET_PAGES

    source_pairs = []
    draw_rows = []
    all_humans = set()
    total_chars = 0
    total_lines = 0
    keep_pids = {f"ro-patrascanu-1945-p{r['page_num']:03d}" for r in chosen}
    for old_f in list(PAGES.glob("*.jpg")) + list(TRUTH.glob("*.txt")):
        if old_f.stem not in keep_pids:
            old_f.unlink()

    for idx, rec in enumerate(chosen, 1):
        pnum = rec["page_num"]
        pid = f"ro-patrascanu-1945-p{pnum:03d}"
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

        print(f"  [{idx:2d}/{TARGET_PAGES}] p{pnum:03d} rev={rec['revid']} {w}x{h} chars={len(text)} lines={n_lines} humans={len(rec['humans'])}")

        sp_row = {
            "stratum": "L54",
            "track": "depth",
            "page_id": pid,
            "source": "ro-wikisource-patrascanu-1945",
            "collection": "Sub trei dictaturi (Lucrețiu Pătrășcanu, Bucharest: Editura Forum, 1945)",
            "language": "Romanian",
            "script": "Latn",
            "era": "Mid-20th century (1945, Bucharest printed historical monograph, pre-1953 orthography)",
            "document_date": "1945",
            "document_type": "standard_print",
            "kind": "Historical/political monograph (1945 Romanian printed book, pre-1953 orthography)",
            "publication_city": "Bucharest",
            "publication_country": "Romania",
            "source_page": pnum,
            "source_pdf_page": pnum,
            "source_pdf_sha256": pdf_sha,
            "source_reference": f"Pagină:{PDF_NAME}/{pnum}@{rec['revid']}",
            "reference_revision": rec["revid"],
            "reference_quality": 4,
            "reference_url": f"https://ro.wikisource.org/wiki/Special:PermanentLink/{rec['revid']}",
            "reference_frame": "ro.wikisource.org ProofreadPage q4",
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
            "stratum": "L54",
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
        "stratum": "L54",
        "track": "depth",
        "tier": 1,
        "language": "Romanian",
        "script": "Latn",
        "period": "1900_present",
        "document_type": "standard_print",
        "work": "Sub trei dictaturi (Lucrețiu Pătrășcanu, Bucharest: Editura Forum, 1945)",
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
            f"All {len(source_pairs)} pages verified ProofreadPage quality level 4 (Validat) on "
            "ro.wikisource.org with >=2 distinct human contributors (bots excluded). Evenly spaced "
            f"from {len(accepted)} qualifying clean body pages."
        ),
    }
    (STAGE / "gt_review.json").write_text(json.dumps(gt_review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nDONE! {len(source_pairs)} pages, {total_chars} chars, {total_lines} lines")
    print(f"draw.jsonl sha256: {gt_review['draw_sha256']}")
    print(f"source-pairs.jsonl sha256: {gt_review['source_pairs_sha256']}")
    print(f"human contributors ({len(all_humans)}): {sorted(all_humans)}")
    print(f"rejected: {rejected}")


if __name__ == "__main__":
    main()
