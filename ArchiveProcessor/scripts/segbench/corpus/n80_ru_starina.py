#!/usr/bin/env python3
"""Stage and prepare N80: 1870 Russian historical periodical (Russkaya Starina, Vol. 1).

Source: Russian Wikisource (ru.wikisource.org), Категорія/Категория:Проверена
(ProofreadPage quality level 4, verified >=2 distinct human contributors per page,
bots excluded) and Wikimedia Commons PDF scan (Public domain, 600 dpi JBIG2).

Work: *Русская старина* (*Russkaya Starina*), Vol. 1, nos. 1–6 (ed. Mikhail Semevsky,
St. Petersburg, 1870; 2nd ed.).
Fills the Russian 19th-century historical periodical/journal depth gap
(`1750_1900` × `periodical/journal`, pre-reform Cyrillic orthography with footnotes
and occasional inline Latin/Greek scholarly citations). Distinct from N2 (early 1700s
MS) and E7 (1893 printed book *Sovremennaya zhritsa Izidy*).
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

STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-depth-n80-ru-starina"
RAW = STAGE / "raw"
PAGES = STAGE / "pages"
TRUTH = STAGE / "truth"
PDF_NAME = "1870, Russkaya starina, Vol 1. №1-6.pdf"
PDF_PATH = RAW / "1870_Russkaya_starina_Vol1_1-6.pdf"
PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/8/86/"
    "1870%2C_Russkaya_starina%2C_Vol_1._%E2%84%961-6.pdf"
)
COMMONS_ITEM_URL = (
    "https://commons.wikimedia.org/wiki/File:"
    "1870,_Russkaya_starina,_Vol_1._%E2%84%961-6.pdf"
)
EDITION_URL = (
    "https://ru.wikisource.org/wiki/"
    "%D0%98%D0%BD%D0%B4%D0%B5%D0%BA%D1%81:1870,_Russkaya_starina,_Vol_1._%E2%84%961-6.pdf"
)

HEADERS = {"User-Agent": "ArchiveSuite-Bench/1.0 (https://github.com/ArchiveSuite; archival OCR benchmark)"}
TARGET_DPI = 220
BOT_EXACT = {"MediaWiki default", "Bot", "Maintenance script"}

# Body pages verified in Категория:Проверена (excludes front matter p001–p004,
# stub p310, and back-of-volume index p594–p596).
BODY_PAGES = list(range(5, 33)) + [63]

CONTAMINATION_NOTE = (
    "Pending pinned CHURRO-DS audit update; 1870 Russian historical periodical "
    "(Russkaya Starina, Vol. 1, nos. 1–6, St. Petersburg, ed. Mikhail Semevsky) drawn from "
    "Russian Wikisource Категория:Проверена (ProofreadPage quality level 4, >=2 distinct human "
    "contributors per page, bots excluded) with pinned Special:PermanentLink revisions. Bench "
    "images stay outside the published repo (publish_image: false). Exclude CHURRO-3B/CHURRO-DS-trained "
    "and Russian Wikisource-trained models from independent N80 comparisons. General model training "
    "exposure is unknown."
)
CONVENTION = (
    "Pre-reform Russian historical periodical page scan from *Русская старина* (*Russkaya Starina*), "
    "Vol. 1, nos. 1–6 (St. Petersburg, 1870; 2nd ed.). Read the printed body prose in reading order "
    "followed by any page-bottom footnotes, as double-validated on Russian Wikisource (ProofreadPage "
    "quality level 4 / Проверена, >=2 distinct human contributors per page). Preserves authentic "
    "1870 pre-reform Russian Cyrillic orthography (ѣ, і, ъ, ѳ, ѵ), stress marks where printed, "
    "Russian quotes (« » / „ “), Roman numerals (e.g. XVIII, I), and occasional inline Latin or "
    "Greek scholarly citations (e.g. scapha, σκάφη). Uses the first (historical/pre-reform) branch "
    "of {{ВАР|old|new}} templates and rejoins intra-page line-wrap hyphens per ru.wikisource "
    "ProofreadPage convention; omits running heads, folios, signatures, Google Books watermark, and "
    "ProofreadPage chrome (<noinclude>). NFC-normalized."
)
LICENCE = (
    "Page scans: Google Books via Wikimedia Commons (Public domain). "
    "Transcriptions: Russian Wikisource (ru.wikisource.org, ProofreadPage quality level 4 / "
    "Проверена), CC BY-SA 4.0."
)

_ROMAN_PAIRS = [
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
    (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
]


def int_to_roman(n: int) -> str:
    out = []
    for val, sym in _ROMAN_PAIRS:
        while n >= val:
            out.append(sym)
            n -= val
    return "".join(out)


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
            req = urllib.request.Request("https://ru.wikisource.org/w/api.php", data=data, headers=HEADERS)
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
        req = urllib.request.Request(PDF_URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=180) as r:
            PDF_PATH.write_bytes(r.read())
    return sha256_bytes(PDF_PATH.read_bytes())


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


def _expand_templates(text: str) -> str:
    # Iteratively expand innermost/balanced {{...}} templates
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
                    repl = _render_template(name, args)
                    out.append(repl)
                    i = j
                    changed = True
                    continue
            out.append(text[i])
            i += 1
        text = "".join(out)
        if not changed or "{{" not in text:
            break
    return text


def _render_template(name: str, args: list[str]) -> str:
    if name in ("вар", "var"):
        # First branch is the authentic 1870 pre-reform spelling matching the scan.
        return args[0].strip() if args else ""
    if name in ("перенос", "перенос2"):
        a = args[0].strip() if len(args) >= 1 else ""
        b = args[1].strip() if len(args) >= 2 else ""
        return a + b
    if name in ("razr", "razr2", "right2", "nobr", "sc", "smallcaps", "u", "i", "b"):
        return args[0] if args else ""
    if name == "ё":
        return "е"
    if name == "акут":
        return "\u0301"
    if name == "гравис":
        return "\u0300"
    if name == "r":
        raw = args[0].strip() if args else ""
        if raw.isdigit():
            return int_to_roman(int(raw))
        return raw.upper()
    if name == "---":
        return "—"
    if name == "=":
        return "="
    if name in ("опечатка2", "опечатка"):
        # Diplomatic: printed text is the first argument.
        return args[0] if args else ""
    if name in ("колонтитул", "оглавление", "pagequality"):
        return ""
    if name in ("*", "буллит", "bullet"):
        return "·"
    if args:
        return args[0]
    return ""


def clean_wikitext(raw: str) -> tuple[str | None, str | None]:
    # Strip <noinclude>...</noinclude>, <section .../>, comments, magic words
    s = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S | re.I)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<section\b[^>]*/?>", "", s, flags=re.I)
    s = s.replace("__NOEDITSECTION__", "").replace("__NOTOC__", "")
    s = re.sub(r"<references\s*/?>", "", s, flags=re.I)
    s = re.sub(r"<nowiki\s*/?>", "", s, flags=re.I)

    # Expand templates first so {{ВАР}} wrapping <ref> cleanly selects the old-spelling ref
    s = _expand_templates(s)

    # Collect <ref>...</ref> footnotes in reading order (placed at bottom of page)
    footnotes: list[str] = []

    def _grab_ref(m: re.Match[str]) -> str:
        inner = m.group(1).strip()
        if inner:
            footnotes.append(inner)
        return ""

    s = re.sub(r"<ref\b[^>]*>(.*?)</ref>", _grab_ref, s, flags=re.S | re.I)
    s = re.sub(r"<ref\b[^>]*/?>", "", s, flags=re.I)

    # Remove presentational HTML tags while preserving line breaks
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</?(?:div|p|center|span|small|big|font|sup|sub|blockquote|table|tr|td|th|poem)\b[^>]*>", "", s, flags=re.I)

    # Wiki links [[Target|Label]] -> Label, [[Target]] -> Target
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    # Bold / italic wiki markup
    s = s.replace("'''", "").replace("''", "")
    # Horizontal rules
    s = re.sub(r"^----+\s*$", "", s, flags=re.M)
    # HTML entities
    s = html.unescape(s)
    # Replace non-breaking spaces with regular space
    s = s.replace("\u00a0", " ")

    # Append collected footnotes cleanly
    if footnotes:
        fn_cleaned = []
        for fn in footnotes:
            fn = re.sub(r"</?(?:div|p|center|span|small|big|font|sup|sub)\b[^>]*>", "", fn, flags=re.I)
            fn = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", fn)
            fn = fn.replace("'''", "").replace("''", "")
            fn = html.unescape(fn).replace("\u00a0", " ").strip()
            if fn:
                fn_cleaned.append(fn)
        if fn_cleaned:
            s = s.rstrip() + "\n\n" + "\n".join(fn_cleaned)

    s = unicodedata.normalize("NFC", s)

    # Normalize whitespace and blank lines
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

    # Integrity checks
    if "{{" in cleaned or "}}" in cleaned:
        return None, f"leftover_template:{cleaned[max(0, cleaned.find('{{')-10):cleaned.find('{{')+30]}"
    for ch in cleaned:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF) or (cp < 0x20 and ch != "\n"):
            return None, f"has_bad_char:U+{cp:04X}"
    if len(cleaned) < 1000 or len(cleaned) > 5000:
        return None, f"bad_length:{len(cleaned)}"

    alpha = [c for c in cleaned if c.isalpha()]
    if not alpha:
        return None, "no_alpha"
    allowed = {"CYRILLIC", "LATIN", "GREEK"}
    cyr = 0
    for c in alpha:
        nm = unicodedata.name(c, "")
        fam = nm.split()[0] if nm else ""
        if fam not in allowed:
            return None, f"unexpected_script:{c}({nm})"
        if fam == "CYRILLIC":
            cyr += 1
    if cyr / len(alpha) < 0.85:
        return None, f"too_little_cyrillic:{cyr/len(alpha):.2f}"
    return cleaned, None


def fetch_page_and_check(pnum: int) -> dict | None:
    title = f"Страница:{PDF_NAME}/{pnum}"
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
        ["pdftoppm", "-jpeg", "-jpegopt", "quality=92", "-r", str(TARGET_DPI),
         "-f", str(pnum), "-l", str(pnum), "-singlefile", str(PDF_PATH), str(stem)],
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

    accepted: list[dict] = []
    rejected: dict[str, int] = {}
    for pnum in BODY_PAGES:
        res = fetch_page_and_check(pnum)
        time.sleep(0.12)
        if res is None:
            rejected["missing"] = rejected.get("missing", 0) + 1
            continue
        if "rejected" in res:
            r = res["rejected"]
            rejected[r] = rejected.get(r, 0) + 1
            print(f"  [SKIP] p{pnum:03d}: {r}")
            continue
        accepted.append(res)
        print(f"  [{len(accepted):2d}] p{pnum:03d} rev={res['revid']} chars={len(res['text'])} humans={len(res['humans'])}")

    accepted.sort(key=lambda r: r["page_num"])
    assert len(accepted) >= 20, f"Expected >=20 pages, got {len(accepted)}; rejected={rejected}"

    source_pairs = []
    draw_rows = []
    all_humans = set()
    total_chars = 0
    total_lines = 0

    for rec in accepted:
        pnum = rec["page_num"]
        pid = f"ru-starina-1870-p{pnum:03d}"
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
            "stratum": "N80",
            "track": "depth",
            "page_id": pid,
            "source": "ru-wikisource-starina-1870",
            "collection": "Русская старина (Russkaya Starina), Vol. 1, nos. 1–6 (St. Petersburg, 1870)",
            "language": "Russian",
            "script": "Cyrl",
            "era": "19th century (1870, St. Petersburg historical periodical, pre-reform orthography)",
            "document_date": "1870",
            "document_type": "periodical/journal",
            "kind": "Historical periodical/journal (1870 pre-reform Russian Cyrillic)",
            "publication_city": "Saint Petersburg",
            "publication_country": "Russian Empire",
            "source_page": pnum,
            "source_pdf_page": pnum,
            "source_pdf_sha256": pdf_sha,
            "source_reference": f"Страница:{PDF_NAME}/{pnum}@{rec['revid']}",
            "reference_revision": rec["revid"],
            "reference_quality": 4,
            "reference_url": f"https://ru.wikisource.org/wiki/Special:PermanentLink/{rec['revid']}",
            "reference_frame": "ru.wikisource.org ProofreadPage q4",
            "reference_xml_sha256": "",
            "edition_url": EDITION_URL,
            "work_url": "https://ru.wikisource.org/wiki/%D0%A0%D1%83%D1%81%D1%81%D0%BA%D0%B0%D1%8F_%D1%81%D1%82%D0%B0%D1%80%D0%B8%D0%BD%D0%B0",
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
            "stratum": "N80",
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
        "stratum": "N80",
        "track": "depth",
        "tier": 1,
        "language": "Russian",
        "script": "Cyrl",
        "period": "1750_1900",
        "document_type": "periodical/journal",
        "work": "Русская старина (Russkaya Starina), Vol. 1, nos. 1–6 (St. Petersburg, 1870; 2nd ed.)",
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
            f"All {len(source_pairs)} pages verified ProofreadPage quality level 4 (Проверена) on "
            "ru.wikisource.org with >=2 distinct human contributors (bots excluded)."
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
