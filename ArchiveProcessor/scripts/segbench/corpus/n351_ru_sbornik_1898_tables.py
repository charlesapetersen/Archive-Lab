#!/usr/bin/env python3
"""Stage N351: Russian 1898 pre-reform Cyrillic military tabular schedules.

Source:
  Mikhail Gazenkampf (ed.),
  *Sbornik materialov po russko-turetskoi voine 1877-78 gg. Vypusk 2.*
  (St. Petersburg, 1898; Public Domain on Wikimedia Commons).
  Commons file:
    File:Сборник материалов по русско-турецкой войне 1877-78 гг. Вып. 2. (1898).djvu
    (4765 x 7420 px, 458 pp., SHA-1 b980e1554bfce07847eec8d76b110c01a04b41bf)
  Human-proofread (q=3) pre-reform Cyrillic structured wikitable transcriptions on
  Russian Wikisource (`ru.wikisource.org`, ProofreadPage namespace 104).

12 visually inspected, unclipped, upright pages (DjVu pp. 10, 39, 62, 83, 84, 85,
109, 128, 156, 176, 195, 414) containing military order-of-battle, billeting,
troop-movement schedules, Danube flotilla rosters, household-count quartering
tables, and foreign war correspondents listings. Features nested curly-brace
rowspans (`{`/`}`), dot leaders (`. . .`), ditto marks (`„`), pre-reform Cyrillic
orthography (`ѣ`, `і`, `ѳ`, `ъ`), Roman numerals, and mixed Cyrillic+Latin proper
names (p. 176). First `Cyrl` cluster for `tier4:tables-ledgers` (ArchiveOCR-Index
Cat 3).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

STRATUM = "N351"
SOURCE = "ru-sbornik-1898-tables"
SELECTED_PAGES = [10, 39, 62, 83, 84, 85, 109, 128, 156, 176, 195, 414]
DJVU_SHA256 = "463480afdc05ddc10bec82f31f4427baf60ae0f007a621d55c419a8da78a2053"
DJVU_SHA1 = "b980e1554bfce07847eec8d76b110c01a04b41bf"
COMMONS_FILE = "Сборник материалов по русско-турецкой войне 1877-78 гг. Вып. 2. (1898).djvu"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/a/a3/"
    "%D0%A1%D0%B1%D0%BE%D1%80%D0%BD%D0%B8%D0%BA_%D0%BC%D0%B0%D1%82%D0%B5%D1%80%D0%B8%D0%B0%D0%BB%D0%BE%D0%B2_"
    "%D0%BF%D0%BE_%D1%80%D1%83%D1%81%D1%81%D0%BA%D0%BE-%D1%82%D1%83%D1%80%D0%B5%D1%86%D0%BA%D0%BE%D0%B9_"
    "%D0%B2%D0%BE%D0%B9%D0%BD%D0%B5_1877-78_%D0%B3%D0%B3._%D0%92%D1%8B%D0%BF._2._%281898%29.djvu"
)
WORK_URL = (
    "https://ru.wikisource.org/wiki/"
    "Индекс:Сборник_материалов_по_русско-турецкой_войне_1877-78_гг._Вып._2._(1898).djvu"
)
DEFAULT_RAW = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1-sbornik-1898"
)
DEFAULT_STAGE = DEFAULT_RAW / "stage"

# Diplomatic fixes for verified ru.wikisource proofreader copy-paste errors
# confirmed directly against the 1898 DjVu scans.
DIPLOMATIC_FIXES: dict[int, list[tuple[str, str]]] = {
    10: [
        (
            "6-й саперн. баталіонъ | с. Унгени.\n"
            "Кавказская казачья дивизія:\n"
            "3-й желѣзнодор. батал.",
            "Кавказская казачья дивизія:",
        ),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _split_top_level_pipes(s: str) -> list[str]:
    """Split a template body on top-level '|' ignoring nested {{...}} and [[...]]."""
    parts: list[str] = []
    buf: list[str] = []
    depth_brace = 0
    depth_bracket = 0
    i = 0
    n = len(s)
    while i < n:
        ch = s[i : i + 2]
        if ch == "{{":
            depth_brace += 1
            buf.append(ch)
            i += 2
            continue
        if ch == "}}" and depth_brace > 0:
            depth_brace -= 1
            buf.append(ch)
            i += 2
            continue
        if ch == "[[":
            depth_bracket += 1
            buf.append(ch)
            i += 2
            continue
        if ch == "]]" and depth_bracket > 0:
            depth_bracket -= 1
            buf.append(ch)
            i += 2
            continue
        if s[i] == "|" and depth_brace == 0 and depth_bracket == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(s[i])
        i += 1
    parts.append("".join(buf))
    return parts


def unwrap_var_pre_reform(text: str) -> str:
    """Replace every {{ВАР|pre_reform|modern}} with its pre-reform branch."""
    out: list[str] = []
    pos = 0
    marker = "{{ВАР"
    while True:
        idx = text.find(marker, pos)
        if idx == -1:
            out.append(text[pos:])
            break
        # Verify the char after {{ВАР is '|' or whitespace
        after = text[idx + len(marker) : idx + len(marker) + 1]
        if after not in ("|", "\n", " ", "\t"):
            out.append(text[pos : idx + len(marker)])
            pos = idx + len(marker)
            continue
        out.append(text[pos:idx])
        # Find matching }}
        depth = 0
        j = idx
        n = len(text)
        while j < n:
            if text[j : j + 2] == "{{":
                depth += 1
                j += 2
            elif text[j : j + 2] == "}}":
                depth -= 1
                j += 2
                if depth == 0:
                    break
            else:
                j += 1
        inner = text[idx + len(marker) : j - 2].lstrip()
        if inner.startswith("|"):
            inner = inner[1:]
        args = _split_top_level_pipes(inner)
        pre_reform = args[0] if args else ""
        # Unescape MediaWiki table escape templates used inside {{ВАР|...}}
        pre_reform = pre_reform.replace("{{!}}", "|").replace("{{=}}", "=")
        out.append(pre_reform)
        pos = j
    return "".join(out)


def clean_inline(text: str) -> str:
    """Resolve ru.wikisource inline templates and markup diplomatically."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S | re.I)
    text = re.sub(r"<section\b[^>]*/?>", "", text, flags=re.I)
    text = re.sub(r"__NOEDITSECTION__", "", text)
    # Footnote tags <ref>...</ref> -> keep inline marker suppressed in cell/prose
    # (we preserve footnote text separately below or inline as parenthetical)
    text = re.sub(r"<ref\b[^>]*>(.*?)</ref>", lambda m: f" ({clean_inline(m.group(1))})", text, flags=re.S | re.I)
    text = re.sub(r"<ref\b[^>]*/\s*>", "", text, flags=re.I)
    # Internal wikilinks [[target|label]] -> label, [[target]] -> target
    text = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    # Line breaks inside cells -> space
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    # Formatting HTML tags
    text = re.sub(
        r"</?(?:small|tt|big|b|i|u|sup|sub|span|div|center|font|nowiki)\b[^>]*>",
        "",
        text,
        flags=re.I,
    )
    # {{Ditto|expanded|символ=„}} -> „ (printed ditto mark)
    text = re.sub(r"\{\{Ditto\|[^{}]*символ=([^|{}]+)[^{}]*\}\}", r"\1", text)
    text = re.sub(r"\{\{Ditto\|[^{}]*\}\}", "„", text)
    # {{опечатка2|printed|corrected}} -> printed (diplomatic)
    text = re.sub(r"\{\{опечатка2\|([^{}|]+)\|[^{}]*\}\}", r"\1", text)
    # {{перенос|a|b}} / {{перенос2|a|b}} -> ab (joined word across break)
    text = re.sub(r"\{\{перенос2?\|([^{}|]+)\|([^{}|]+)\}\}", r"\1\2", text)
    # {{ДефисН}} -> '-' (non-breaking hyphen), {{fsp}}/{{нп}} -> ' ' (figure / non-breaking space)
    text = re.sub(r"\{\{ДефисН\}\}", "-", text)
    text = re.sub(r"\{\{(?:fsp|нп)\}\}", " ", text)
    # {{roman|N}} -> Roman numerals matching the 1898 printed page
    def _int_to_roman(m: re.Match[str]) -> str:
        val = m.group(1).strip()
        if not val.isdigit():
            return val
        n = int(val)
        pairs = (
            (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
            (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
            (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
        )
        out = []
        for k, sym in pairs:
            while n >= k:
                out.append(sym)
                n -= k
        return "".join(out)
    text = re.sub(r"\{\{roman\|([^{}|]+)\}\}", _int_to_roman, text, flags=re.I)
    # Layout/brace/anchor spacer templates -> empty
    text = re.sub(
        r"\{\{(?:отточка2|rbrace|lbrace|якорь|поле слева|Поле слева)(?:\|[^{}]*)?\}\}",
        "",
        text,
        flags=re.I,
    )
    # Wrapper templates keeping text
    for _ in range(5):
        prev = text
        text = re.sub(
            r"\{\{(?:lang\|[^{}|]+\|([^{}]*)|(?:roman|sc|razr|выступ|center|right|left|smaller)\|([^{}]*))\}\}",
            lambda m: m.group(1) if m.group(1) is not None else m.group(2),
            text,
            flags=re.S,
        )
        if text == prev:
            break
    # Strip wiki bold/italic markers
    text = text.replace("'''", "").replace("''", "")
    # Unescape HTML entities & normalize whitespace
    text = html.unescape(text).replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def parse_wikitable(block: str) -> tuple[str | None, list[list[dict]]]:
    """Parse a single MediaWiki {| ... |} block into (caption, rows of cells)."""
    body = block.strip()
    if body.startswith("{|"):
        body = body[2:]
    if body.endswith("|}"):
        body = body[:-2]
    if "\n" in body:
        first_line, rest = body.split("\n", 1)
        if not first_line.strip().startswith(("|", "!")):
            body = rest
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)

    caption = None
    m_cap = re.match(r"^\s*\|\+\s*(.+)$", body, flags=re.M)
    if m_cap:
        caption = clean_inline(m_cap.group(1))
        body = body[: m_cap.start()] + body[m_cap.end() :]

    rows: list[list[dict]] = []
    current: list[dict] = []

    def flush_row() -> None:
        nonlocal current
        if current:
            rows.append(current)
            current = []

    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("|-"):
            flush_row()
            continue
        if line.startswith("|") or line.startswith("!"):
            is_header = line.startswith("!")
            content = line[1:]
            parts = re.split(r"!!|\|\|", content) if is_header else content.split("||")
            for part in parts:
                part = part.strip()
                attrs = ""
                cell_raw = part
                # Split single attribute separator '|' outside {{...}}
                depth = 0
                split_idx = -1
                i = 0
                while i < len(part):
                    if part[i : i + 2] == "{{":
                        depth += 1
                        i += 2
                        continue
                    if part[i : i + 2] == "}}" and depth > 0:
                        depth -= 1
                        i += 2
                        continue
                    if part[i] == "|" and depth == 0:
                        split_idx = i
                        break
                    i += 1
                if split_idx != -1:
                    cand = part[:split_idx].strip()
                    if re.search(r"\b(?:colspan|rowspan|align|valign|width|style|class)\s*=", cand, re.I):
                        attrs = cand
                        cell_raw = part[split_idx + 1 :]
                rs = 1
                cs = 1
                m_rs = re.search(r'rowspan\s*=\s*"?(\d+)"?', attrs, re.I)
                if m_rs:
                    rs = int(m_rs.group(1))
                m_cs = re.search(r'colspan\s*=\s*"?(\d+)"?', attrs, re.I)
                if m_cs:
                    cs = int(m_cs.group(1))
                txt = clean_inline(cell_raw)
                # Record brace indicator if present in raw cell
                brace = None
                if "{{rbrace" in cell_raw:
                    brace = "rbrace"
                elif "{{lbrace" in cell_raw:
                    brace = "lbrace"
                # Skip pure decorative spacer/brace cells in text output? Keep structured metadata
                current.append(
                    {
                        "text": txt,
                        "rowspan": rs,
                        "colspan": cs,
                        "header": is_header,
                        **({"brace": brace} if brace else {}),
                    }
                )
        elif current:
            extra = clean_inline(line)
            if extra:
                current[-1]["text"] = (current[-1]["text"] + " " + extra).strip()
    flush_row()
    return caption, rows


def convert_page(wikitext: str, page_num: int) -> tuple[str, list[dict]]:
    """Extract clean diplomatic text + structured tables.json metadata for one page."""
    # Unwrap <noinclude> header
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S | re.I)
    text = re.sub(r"__NOEDITSECTION__", "", text)
    text = unwrap_var_pre_reform(text)
    # Strip leading empty braces/whitespace
    text = text.strip()

    out_lines: list[str] = []
    tables_meta: list[dict] = []
    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", text, flags=re.S):
        before = text[pos : m.start()].strip()
        if before:
            for ln in before.splitlines():
                cl = clean_inline(ln)
                if cl:
                    out_lines.append(cl)
        caption, rows = parse_wikitable(m.group(0))
        if caption:
            out_lines.append(caption)
        for row in rows:
            # Join non-empty non-brace cells with ' | '
            vals = [c["text"] for c in row if c["text"]]
            if vals:
                out_lines.append(" | ".join(vals))
        tables_meta.append(
            {
                "table_index": len(tables_meta),
                "caption": caption,
                "row_count": len(rows),
                "rows": rows,
            }
        )
        pos = m.end()
    after = text[pos:].strip()
    if after:
        for ln in after.splitlines():
            cl = clean_inline(ln)
            if cl:
                out_lines.append(cl)

    # Strip standalone horizontal rule lines ("----")
    out_lines = [ln for ln in out_lines if not re.fullmatch(r"-{4,}", ln)]

    truth = "\n".join(out_lines)
    truth = unicodedata.normalize("NFC", truth)

    # Apply documented diplomatic fixes for verified proofreader copy-paste errors
    for old, new in DIPLOMATIC_FIXES.get(page_num, []):
        assert old in truth, f"Diplomatic fix target not found on p.{page_num}: {old!r}"
        truth = truth.replace(old, new, 1)

    return truth, tables_meta


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    djvu_path = raw_dir / "sbornik_1898.djvu"
    rev_path = raw_dir / "sbornik_1898_revisions.json"
    assert djvu_path.exists(), f"Missing {djvu_path}"
    assert rev_path.exists(), f"Missing {rev_path}"

    actual_sha256 = sha256_bytes(djvu_path.read_bytes())
    assert actual_sha256 == DJVU_SHA256, f"DjVu SHA-256 mismatch: {actual_sha256}"

    rev_data = json.loads(rev_path.read_text(encoding="utf-8"))
    by_page: dict[int, dict] = {}
    for pg in rev_data["query"]["pages"]:
        pno = int(pg["title"].rsplit("/", 1)[1])
        rev = pg["revisions"][0]
        by_page[pno] = {
            "title": pg["title"],
            "revid": rev["revid"],
            "user": rev["user"],
            "timestamp": rev["timestamp"],
            "content": rev["slots"]["main"]["content"],
        }

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = stage_dir / "_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    all_tables: dict[str, list[dict]] = {}

    for p in SELECTED_PAGES:
        meta = by_page[p]
        wikitext = meta["content"]
        m_q = re.search(r'pagequality level="(\d)"(?:\s+user="([^"]*)")?', wikitext)
        assert m_q, f"Missing pagequality tag on p.{p}"
        qlevel = int(m_q.group(1))
        proofreader = m_q.group(2) or meta["user"]
        assert qlevel >= 3, f"Expected q>=3 on p.{p}, got q={qlevel}"

        tif_path = tmp_dir / f"p{p:03d}.tif"
        subprocess.run(
            ["ddjvu", "-format=tiff", f"-page={p}", "-size=2000x3200", str(djvu_path), str(tif_path)],
            check=True,
        )
        img = Image.open(tif_path).convert("RGB")
        page_id = f"{STRATUM}-p{p:03d}"
        jpg_path = pages_dir / f"{page_id}.jpg"
        txt_path = pages_dir / f"{page_id}.txt"
        img.save(jpg_path, format="JPEG", quality=92, optimize=False)
        img_bytes = jpg_path.read_bytes()
        tif_path.unlink()

        truth_text, tables_meta = convert_page(wikitext, p)

        # Assert zero leaked wiki/XML artifacts
        for bad in (
            "{{",
            "}}",
            "<ref",
            "<noinclude",
            "<pagequality",
            "<section",
            "<small",
            "class=",
            "style=",
            "rowspan",
            "colspan",
            "&#x",
            "'''",
            "{|",
            "|}",
            "||",
            "!!",
            "[[",
            "]]",
        ):
            assert bad not in truth_text, (
                f"Leaked markup {bad!r} on page {p}:\n{truth_text[:600]}"
            )
        assert len(tables_meta) >= 1, f"No wikitable parsed on page {p}"

        txt_path.write_text(truth_text, encoding="utf-8")
        txt_bytes = txt_path.read_bytes()
        all_tables[page_id] = tables_meta

        rows.append(
            {
                "collection": "Russian Wikisource / Wikimedia Commons",
                "commons_file": COMMONS_FILE,
                "convention": (
                    "Russian Wikisource ProofreadPage q=3 pre-reform Cyrillic diplomatic "
                    "transcription (pre-reform branch of {{ВАР|pre|mod}}; table cells "
                    "joined with ' | '; {{Ditto|...|символ=„}} rendered as '„'; "
                    "{{опечатка2|printed|corr}} kept as printed; decorative brace/spacer "
                    "templates stripped in text GT and brace side recorded in tables.json; "
                    "NFC-normalized). Verified diplomatic fix on p. 10 removes two stray "
                    "copy-paste lines absent from the 1898 scan."
                ),
                "source_djvu_sha256": DJVU_SHA256,
                "data_source": (
                    "Mikhail Gazenkampf (ed.), Sbornik materialov po russko-turetskoi "
                    "voine 1877-78 gg. Vyp. 2 (St. Petersburg, 1898; Public Domain on "
                    "Wikimedia Commons). Ground truth extracted deterministically by "
                    "n351_ru_sbornik_1898_tables.py from Russian Wikisource ProofreadPage "
                    f"q={qlevel} (proofreader: {proofreader}, rev {meta['revid']})."
                ),
                "document_date": "1898",
                "document_type": (
                    "Printed Imperial Russian military order-of-battle, billeting, "
                    "troop-movement schedule, flotilla roster, and correspondents tables "
                    "(pre-reform Cyrillic with nested curly braces, dot leaders, ditto "
                    "marks, Roman numerals, mixed Cyrillic/Latin names on p. 176)"
                ),
                "era": "1898 print edition (19th-century Imperial Russian pre-reform Cyrillic)",
                "era_bucket": "1850_1899",
                "height": img.height,
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": COMMONS_URL,
                "item_url": WORK_URL,
                "kind": "19th-century printed military tabular schedules (pre-reform Russian Cyrillic, 1898)",
                "language": "Russian",
                "licence": "Public Domain (1898 publication; ru.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "page_id": page_id,
                "pdf_page": p,
                "printed_page": p - 3,
                "publication_city": "St. Petersburg",
                "publication_country": "Russian Empire",
                "publish_image": False,
                "reference_url": f"https://ru.wikisource.org/wiki/{meta['title'].replace(' ', '_')}",
                "script": "Cyrl",
                "source": SOURCE,
                "source_filename": f"File:{COMMONS_FILE}#page={p}",
                "stratum": STRATUM,
                "table_count": len(tables_meta),
                "table_rows_total": sum(t["row_count"] for t in tables_meta),
                "track": "tables-ledgers",
                "truth_chars": len(truth_text),
                "truth_lines": len(truth_text.splitlines()),
                "truth_sha256": sha256_bytes(txt_bytes),
                "width": img.width,
                "work_url": WORK_URL,
                "ws_proofreader": proofreader,
                "ws_qlevel": qlevel,
                "ws_revid": meta["revid"],
                "ws_user": meta["user"],
            }
        )

    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    (stage_dir / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    (stage_dir / "tables.json").write_text(
        json.dumps(all_tables, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    total_tables = sum(r["table_count"] for r in rows)
    total_rows = sum(r["table_rows_total"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(
        f"Staged {len(rows)} pages -> {stage_dir} "
        f"(tables={total_tables}, rows={total_rows}, chars={total_chars}, lines={total_lines})"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
