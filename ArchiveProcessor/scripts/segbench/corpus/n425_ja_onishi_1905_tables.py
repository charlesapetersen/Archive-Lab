#!/usr/bin/env python3
"""Deterministic extractor & stager for N425: Onishi Hajime 1905 bilingual philosophy glossary tables.

Source:
  Ōnishi Hajime (大西祝), *大西博士全集 第4卷 / 西洋哲學史 下卷*
  (*Collected Works of Dr. Ōnishi, Vol. 4: History of Western Philosophy, Vol. 2*),
  Tokyo, Keiseisha Shoten (警醒社書店), 1905.
  Appendix: *西洋哲學史下卷用語和原對譯表* / *上卷用語和原對譯表*
  (Bilingual Japanese–Original Philosophical Terminology Equivalent Tables:
  Japanese kyūjitai kanji + hiragana + katakana paired with Latin, German,
  French, English, and Polytonic Ancient Greek equivalents).
  Wikimedia Commons (Public Domain):
    `File:Onishihakushizenshu04.djvu`
    706 pp., 2144x3424, 28,759,436 B,
    SHA-1 `24554a3b42783e9ddd7ab074642ca269a341445e`,
    SHA-256 `dae52551b17bf9ffaa06f551b8c6f9880da8d4bec36139586151337e65c3c351`,
    publish_image=false.

Ground truth:
  Japanese Wikisource ProofreadPage q=3 (human-proofread) 2-column bilingual
  correspondence table pages (`Page:Onishihakushizenshu04.djvu/670..693`).

Second Japanese (Jpan) historical printed tabular cluster for
tier4:tables-ledgers (ArchiveOCR-Index Cat 3), distinct genre from N331
(1889 Meiji Kanpō vertical electoral district apportionment table).
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import unicodedata
from pathlib import Path

from PIL import Image

CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-acq3-onishi-1905"
    )
)
WS_DIR = CACHE_DIR / "wiki"
WS_META_PATH = CACHE_DIR / "ws_meta.json"
PAGES_DIR = CACHE_DIR / "pages"
STAGE_DIR = CACHE_DIR / "stage_N425"
DJVU_PATH = CACHE_DIR / "Onishihakushizenshu04.djvu"

STRATUM = "N425"
SOURCE_KEY = "ja-onishi-1905-tables"
SOURCE_DJVU_SHA256 = "dae52551b17bf9ffaa06f551b8c6f9880da8d4bec36139586151337e65c3c351"
SOURCE_DJVU_SHA1 = "24554a3b42783e9ddd7ab074642ca269a341445e"
IMAGE_URL = "https://upload.wikimedia.org/wikipedia/commons/6/60/Onishihakushizenshu04.djvu"
ITEM_URL = "https://ja.wikisource.org/wiki/Index:Onishihakushizenshu04.djvu"
REFERENCE_URL = "https://commons.wikimedia.org/wiki/File:Onishihakushizenshu04.djvu"

# 12 visually inspected, unclipped, q=3 (human-proofread) bilingual glossary table pages
# (DjVu page, printed Japanese folio, description).
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (670, "二五", "Vol. 2 glossary table (ri/ru/re/ro): Japanese vs. English/Latin/German"),
    (671, "二四", "Vol. 2 glossary table: Japanese vs. English/Latin/German"),
    (673, "二二", "Vol. 2 glossary table (ha/hi/fu): Japanese vs. German/English/Latin/French"),
    (675, "二〇", "Vol. 2 glossary table: Japanese vs. German/English/Latin"),
    (677, "一八", "Vol. 2 glossary table: Japanese vs. Latin/German/English/French"),
    (678, "一七", "Vol. 2 glossary table (shi/se): Japanese vs. Latin/English/French/German"),
    (679, "一六", "Vol. 2 glossary table: Japanese vs. Latin/German/English"),
    (681, "一四", "Vol. 2 glossary table: Japanese vs. Latin/German/English"),
    (682, "一三", "Vol. 2 glossary table: Japanese vs. Latin/German/English"),
    (683, "一二", "Vol. 2 glossary table: Japanese vs. Latin/German/English"),
    (689, "六", "Vol. 1 glossary table (se/so/ta): Japanese vs. Polytonic Greek/Latin/English"),
    (693, "二", "Vol. 1 glossary table (e/o/ka/ki): Japanese vs. Polytonic Greek/Latin"),
]

# Visually verified scan-vs-wikisource corrections (documented verbatim).
VERIFIED_CORRECTIONS: dict[int, list[tuple[str, str, str]]] = {
    670: [
        (
            "principium rationis sufficientia.",
            "principium rationis Sufficientis.",
            "Image prints capital 'S' and genitive ending '-is' (Sufficientis.); Wikisource had 'sufficientia.'.",
        ),
    ],
    673: [
        (
            "recessary.",
            "necessary.",
            "Image prints 'necessary.' (with initial 'n'); Wikisource OCR had 'recessary.'.",
        ),
        (
            "aesthetisches Idea.",
            "aesthetisches Idee.",
            "Image prints 'aesthetisches Idee.' (broken 'e'); Wikisource had 'Idea.'.",
        ),
    ],
    678: [
        (
            "psychologia rationalia.",
            "psychologia rationalis.",
            "Image prints 'psychologia rationalis.' (ending in 's'); Wikisource had 'rationalia.'.",
        ),
    ],
    689: [
        (
            "κάθαρσις.",
            "κάταρσις.",
            "Image prints 'κάταρσις.' (tau, no theta); Wikisource normalized to 'κάθαρσις.'.",
        ),
        (
            "擅制攻治",
            "擅制政治",
            "Image prints '擅制政治' (政, not 攻); Wikisource OCR had '攻'.",
        ),
        (
            "ὕγη.",
            "ὕλη.",
            "Image prints 'ὕλη.' (lambda λ, not gamma γ); Wikisource OCR had 'γ'.",
        ),
    ],
    693: [
        (
            "χάος.",
            "κάος.",
            "Image prints 'κάος.' (kappa κ); Wikisource normalized to 'χάος.'.",
        ),
        (
            "ὀλιγαρχία.",
            "ὀριγαρχία.",
            "Image prints 'ὀριγαρχία.' (rho ρ, original 1905 typesetter form); Wikisource normalized to 'ὀλιγαρχία.'.",
        ),
        (
            "species intelligibiles.",
            "species intelligibles.",
            "Image prints 'species intelligibles.'; Wikisource normalized to 'intelligibiles.'.",
        ),
    ],
}

CONVENTION = (
    "ja.wikisource ProofreadPage q=3 (human-proofread) 2-column bilingual "
    "philosophical terminology equivalent tables from Onishi Hajime's Collected "
    "Works vol. 4 (1905, Keiseisha Shoten, Tokyo). Preserves pre-reform Meiji "
    "kyujitai kanji, historical kana, ditto marks (〃), Latin/German/French/English "
    "orthography, and polytonic Ancient Greek diacritics. {{lang|code|text}} "
    "unwrapped to text; {{rule|...}} horizontal divider rows omitted; HTML "
    "entities decoded; Unicode NFC-normalized. Vertical running title "
    "(西洋哲學史下卷用語和原對譯表), printed folio number, and verso show-through "
    "are excluded from the table-body ground truth. Structured cell/row/span "
    "sidecar saved alongside as tables.json."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_inline(s: str) -> str:
    # Unwrap {{lang|code|text}} -> text (handle nested rarely)
    s = re.sub(r"\{\{\s*lang\s*\|[^|}]+\|([^}]+)\}\}", r"\1", s, flags=re.I)
    # Remove {{rule|...}} decorative divider templates
    s = re.sub(r"\{\{\s*rule(?:\|[^}]*)?\}\}", "", s, flags=re.I)
    s = html.unescape(s)
    # Strip any remaining simple HTML tags like <i>...</i> or <small>...</small>
    s = re.sub(r"</?(?:i|b|em|strong|small|span|div|br)\b[^>]*>", " ", s, flags=re.I)
    s = s.replace("\u3000", " ").strip()
    s = re.sub(r"\s+", " ", s)
    return unicodedata.normalize("NFC", s)


def parse_wikitable(wikitext: str) -> list[list[dict]]:
    def _noinc_sub(m: re.Match) -> str:
        inner = m.group(1)
        inner = re.sub(r"<pagequality\b[^>]*/?>", "", inner, flags=re.I)
        return inner if ("{|" in inner or "|}" in inner) else ""

    text = re.sub(r"<noinclude>(.*?)</noinclude>", _noinc_sub, wikitext, flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"^\s*\{\|[^\n]*\n?", "", text, flags=re.M)
    text = re.sub(r"\|\}\s*$", "", text, flags=re.M)

    rows: list[list[dict]] = []
    current: list[dict] = []

    def flush_row() -> None:
        nonlocal current
        if current:
            rows.append(current)
            current = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("|-"):
            flush_row()
            continue
        if line.startswith("|") or line.startswith("!"):
            is_header = line.startswith("!")
            sep = "!!" if is_header else "||"
            content = line[1:]
            # Protect pipes inside {{...}} before splitting cells on ||
            depth = 0
            parts: list[str] = []
            buf: list[str] = []
            i = 0
            while i < len(content):
                if content[i : i + 2] == "{{":
                    depth += 1
                    buf.append("{{")
                    i += 2
                elif content[i : i + 2] == "}}":
                    depth = max(0, depth - 1)
                    buf.append("}}")
                    i += 2
                elif depth == 0 and content[i : i + len(sep)] == sep:
                    parts.append("".join(buf))
                    buf = []
                    i += len(sep)
                else:
                    buf.append(content[i])
                    i += 1
            parts.append("".join(buf))

            for part in parts:
                part = part.strip()
                attrs = ""
                cell_text = part
                # Split attribute prefix on first top-level '|' (outside {{...}})
                d = 0
                split_idx = -1
                j = 0
                while j < len(part):
                    if part[j : j + 2] == "{{":
                        d += 1
                        j += 2
                    elif part[j : j + 2] == "}}":
                        d = max(0, d - 1)
                        j += 2
                    elif d == 0 and part[j] == "|":
                        split_idx = j
                        break
                    else:
                        j += 1
                if split_idx != -1:
                    left = part[:split_idx]
                    right = part[split_idx + 1 :]
                    if re.search(
                        r"\b(?:rowspan|colspan|style|align|valign|class|width)\s*=",
                        left,
                        flags=re.I,
                    ):
                        attrs = left
                        cell_text = right
                rs_m = re.search(r'rowspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                cs_m = re.search(r'colspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                cleaned = clean_inline(cell_text)
                current.append(
                    {
                        "text": cleaned,
                        "header": is_header,
                        "rowspan": int(rs_m.group(1)) if rs_m else 1,
                        "colspan": int(cs_m.group(1)) if cs_m else 1,
                    }
                )
    flush_row()
    return [r for r in rows if any(c["text"] for c in r)]


def apply_corrections(djvu_page: int, text: str) -> str:
    for old, new, _reason in VERIFIED_CORRECTIONS.get(djvu_page, []):
        if old != new and old in text:
            text = text.replace(old, new)
    return text


def build() -> None:
    if not DJVU_PATH.exists():
        raise FileNotFoundError(f"Missing DjVu: {DJVU_PATH}")
    actual_sha = sha256_file(DJVU_PATH)
    if actual_sha != SOURCE_DJVU_SHA256:
        raise ValueError(f"DjVu SHA-256 mismatch: {actual_sha} != {SOURCE_DJVU_SHA256}")

    ws_meta = json.loads(WS_META_PATH.read_text(encoding="utf-8")) if WS_META_PATH.exists() else {}

    out_pages = STAGE_DIR / "pages"
    out_pages.mkdir(parents=True, exist_ok=True)

    manifest_rows: list[dict] = []
    tables_sidecar: dict = {
        "stratum": STRATUM,
        "source": SOURCE_KEY,
        "language": "Japanese",
        "script": "Jpan",
        "document_date": "1905",
        "source_djvu_sha256": SOURCE_DJVU_SHA256,
        "pages": [],
    }

    total_rows = 0
    total_cells = 0
    total_lines = 0
    total_chars = 0

    for djvu_page, printed_folio, desc in SELECTED_PAGES:
        wiki_path = WS_DIR / f"p{djvu_page}.wiki"
        img_src = PAGES_DIR / f"onishi-{djvu_page}.png"
        if not wiki_path.exists() or not img_src.exists():
            raise FileNotFoundError(f"Missing input for p{djvu_page}: {wiki_path} / {img_src}")

        wikitext = wiki_path.read_text(encoding="utf-8")
        if 'level="3"' not in wikitext and 'level="4"' not in wikitext:
            raise ValueError(f"Page p{djvu_page} is not proofread q=3/q=4!")

        wikitext = apply_corrections(djvu_page, wikitext)
        rows = parse_wikitable(wikitext)
        lines = [" | ".join(c["text"] for c in r) for r in rows]
        truth_text = "\n".join(lines) + "\n"
        truth_bytes = truth_text.encode("utf-8")

        pid = f"p{djvu_page}"
        img_name = f"{SOURCE_KEY}__{pid}.png"
        txt_name = f"{SOURCE_KEY}__{pid}.txt"
        img_dst = out_pages / img_name
        txt_dst = out_pages / txt_name

        shutil.copy2(img_src, img_dst)
        txt_dst.write_bytes(truth_bytes)

        with Image.open(img_dst) as im:
            w, h = im.size

        img_sha = sha256_file(img_dst)
        txt_sha = sha256_bytes(truth_bytes)
        n_cells = sum(len(r) for r in rows)

        total_rows += len(rows)
        total_cells += n_cells
        total_lines += len(lines)
        total_chars += len(truth_text)

        pm = ws_meta.get(str(djvu_page), {})
        tables_sidecar["pages"].append(
            {
                "page_id": pid,
                "source_page": djvu_page,
                "printed_folio": printed_folio,
                "description": desc,
                "row_count": len(rows),
                "cell_count": n_cells,
                "rows": rows,
            }
        )

        manifest_rows.append(
            {
                "collection": "Japanese Wikisource / Wikimedia Commons (Ōnishi Hajime, 大西博士全集 第4卷 / 西洋哲學史 下卷, 1905)",
                "commons_file": "Onishihakushizenshu04.djvu",
                "contamination": "Publicly hosted DjVu on Wikimedia Commons and proofread text on ja.wikisource.org. Pinned CHURRO-DS overlap audit required before freeze.",
                "convention": CONVENTION,
                "data_source": "Ōnishi Hajime (大西祝), 西洋哲學史 下卷 用語和原對譯表 (Tokyo, Keiseisha Shoten, 1905, Public Domain). Extracted deterministically by n425_ja_onishi_1905_tables.py from ja.wikisource.org ProofreadPage q=3.",
                "document_date": "1905 (Meiji 38)",
                "document_type": "print",
                "era": "Meiji-period scholarly letterpress (1905)",
                "era_bucket": "1900_1949",
                "height": h,
                "image": f"pages/{img_name}",
                "image_sha256": img_sha,
                "image_url": IMAGE_URL,
                "item_url": ITEM_URL,
                "kind": "2-column bilingual Meiji Japanese–European/Greek philosophical terminology equivalent table",
                "language": "Japanese",
                "licence": "Public domain (PD-old; ja.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "page_id": pid,
                "publication_city": "Tokyo",
                "publication_country": "Japan",
                "publish_image": False,
                "reference_url": REFERENCE_URL,
                "script": "Jpan",
                "source": SOURCE_KEY,
                "source_page": djvu_page,
                "source_pdf_sha256": SOURCE_DJVU_SHA256,
                "source_reference": f"Onishihakushizenshu04.djvu, DjVu p. {djvu_page} (printed folio {printed_folio}): {desc}",
                "stratum": STRATUM,
                "table_count": 1,
                "table_rows_total": len(rows),
                "track": "tables-ledgers",
                "truth": f"pages/{txt_name}",
                "truth_chars": len(truth_text),
                "truth_lines": len(lines),
                "truth_sha256": txt_sha,
                "width": w,
                "ws_qlevel": pm.get("qlevel", 3),
                "ws_revid": pm.get("revid"),
                "ws_user": pm.get("user"),
            }
        )

    tables_path = STAGE_DIR / "tables.json"
    tables_path.write_text(
        json.dumps(tables_sidecar, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    tables_sha = sha256_file(tables_path)

    manifest_path = STAGE_DIR / "manifest.jsonl"
    pairs_path = STAGE_DIR / "source-pairs.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for row in manifest_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    shutil.copy2(manifest_path, pairs_path)

    print(f"Staged {len(manifest_rows)} pages for {STRATUM} ({SOURCE_KEY}) -> {STAGE_DIR}")
    print(f"  total_rows={total_rows}, total_cells={total_cells}, total_lines={total_lines}, total_chars={total_chars}")
    print(f"  tables.json SHA-256: {tables_sha}")
    print(f"  manifest.jsonl: {manifest_path}")


if __name__ == "__main__":
    build()
