#!/usr/bin/env python3
"""Stage N347: German 1861/1863 Fraktur statistical tables (Kreis Heinsberg).

Source:
  Wilhelm Leopold Janßen,
  *Statistik des Kreises Heinsberg. Nach der Aufnahme de 1861.*
  Heinsberg: Gedruckt von F. G. Tilgenkamp, 1863 (stamped "Regierung zu Aachen").
  Public Domain on Wikimedia Commons:
    File:Statistik des Kreises Heinsberg.pdf
  Double-validated (q=4) human-proofread structured wikitable transcriptions on
  German Wikisource:
    https://de.wikisource.org/wiki/Index:Statistik_des_Kreises_Heinsberg.pdf

12 visually inspected, unclipped, upright Fraktur statistical table pages
(PDF pp. 5, 7, 8, 17, 18, 19, 22, 27, 28, 30, 32, 40) covering 12 distinct
administrative domains: population census (by age, marital status, confession),
births & marriages matrix, mortality (by age, gender, season, cause of death),
artisans/trades, postal operations, roads/infrastructure, churches & clergy,
schools/education, civil & police courts, military conscription, and direct
taxes/provincial levies. Multi-level colspan/rowspan headers, rotated 90°
vertical Fraktur column headers, dot leaders, ditto marks, braced rows, and
Prussian currency (Thlr. Sgr. Pfg.). Second Latn cluster for
tier4:tables-ledgers (ArchiveOCR-Index Cat 3) alongside N335 (French 1829).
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

STRATUM = "N347"
SOURCE = "de-heinsberg-1863"
SELECTED_PAGES = [5, 7, 8, 17, 18, 19, 22, 27, 28, 30, 32, 40]
PDF_SHA256 = "d17236f54984f93f78e7c4f0a284253ad91ae428f2116d7801d300ca5980f893"
PDF_SHA1 = "82f79caaf693dbe8e77b95e895ae16058552b277"
COMMONS_FILE = "Statistik des Kreises Heinsberg.pdf"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/d/d7/"
    "Statistik_des_Kreises_Heinsberg.pdf"
)
WORK_URL = "https://de.wikisource.org/wiki/Index:Statistik_des_Kreises_Heinsberg.pdf"
DEFAULT_RAW = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-2-heinsberg-1863"
)
DEFAULT_STAGE = DEFAULT_RAW / "stage"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_inline(text: str) -> str:
    """Resolve German Wikisource inline templates and markup diplomatically."""
    # HTML comments
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    # Section tags (including typo 'beginn=')
    text = re.sub(r"<section\b[^>]*/?>", "", text, flags=re.I)
    # Decorative math braces
    text = re.sub(r"<math\b[^>]*>.*?</math>", "", text, flags=re.S | re.I)
    # Editorial errata refs (not printed on page)
    text = re.sub(r"<ref\b[^>]*>.*?</ref>", "", text, flags=re.S | re.I)
    text = re.sub(r"<ref\b[^>]*/\s*>", "", text, flags=re.I)
    # Formatting tags
    text = re.sub(r"</?(?:small|tt|big|b|i|u|sup|sub|span|div|center)\b[^>]*>", "", text, flags=re.I)
    # Line breaks inside cells -> space
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    # Wikisource zero-width/phantom spacer, layout, and anchor templates
    text = re.sub(r"\{\{(?:0|Linie)(?:\|[^{}]*)?\}\}", "", text)
    text = re.sub(r"\{\{(?:PRZU|idt2?|nop)\}\}", "", text)
    text = re.sub(r"\{\{Anker\|[^{}]*\}\}", "", text)
    # Fractions: {{Bruch|1|3}} -> 1/3
    text = re.sub(r"\{\{Bruch\|([^{}|]+)\|([^{}|]+)\}\}", r"\1/\2", text)
    # Headline: {{Headline|140|0.2|text}} -> text
    text = re.sub(r"\{\{Headline\|[^|{}]*\|[^|{}]*\|([^{}]*)\}\}", r"\1", text, flags=re.S)
    # Alignment wrapper templates keeping inner text
    for _ in range(5):
        prev = text
        text = re.sub(
            r"\{\{(?:left|right|center|c|smaller|larger|fine)\|([^{}]*)\}\}",
            r"\1",
            text,
            flags=re.S,
        )
        if text == prev:
            break
    # Strip wiki bold/italic markers
    text = text.replace("'''", "").replace("''", "")
    # Unescape HTML entities and normalize NBSP
    text = html.unescape(text).replace("\u00a0", " ")
    # Collapse horizontal whitespace
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _normalize_continuation_tables(text: str) -> str:
    """Wrap continuation table lines (starting with '|-' before '{|') in '{|...|}'."""
    first_open = text.find("{|")
    first_close = text.find("|}")
    if first_close != -1 and (first_open == -1 or first_close < first_open):
        text = "{|\n" + text
    last_open = text.rfind("{|")
    last_close = text.rfind("|}")
    if last_open != -1 and last_open > last_close:
        text = text + "\n|}"
    return text


def parse_wikitable(block: str) -> tuple[str | None, list[list[dict]]]:
    """Parse a single MediaWiki {| ... |} block into (caption, rows of cells)."""
    body = block.strip()
    if body.startswith("{|"):
        body = body[2:]
    if body.endswith("|}"):
        body = body[:-2]
    # Drop table attributes on first line
    if "\n" in body:
        first_line, rest = body.split("\n", 1)
        if not first_line.strip().startswith(("|", "!")):
            body = rest
    # Strip comments / section tags before row splitting
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"<section\b[^>]*/?>", "", body, flags=re.I)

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
            content = line[1:]
            if line.startswith("!"):
                parts = re.split(r"!!|\|\|", content)
            else:
                parts = content.split("||")
            for part in parts:
                part = part.strip()
                attrs = ""
                cell_text = part
                # Split attribute prefix `colspan="2" | text` (single pipe)
                if "|" in part:
                    left, right = part.split("|", 1)
                    if re.search(
                        r"\b(?:rowspan|colspan|style|align|valign|class|width|cellpadding|cellspacing|border)\s*=",
                        left,
                        flags=re.I,
                    ):
                        attrs = left
                        cell_text = right
                # Skip stray table-level attribute lines like `| cellpadding="5"`
                if not cell_text.strip() and re.search(
                    r"\b(?:cellpadding|cellspacing|border|align|valign|style|class|width)\s*=",
                    part,
                    flags=re.I,
                ) and "|" not in part:
                    continue
                rs_m = re.search(r'rowspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                cs_m = re.search(r'colspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                current.append(
                    {
                        "text": clean_inline(cell_text),
                        "rowspan": int(rs_m.group(1)) if rs_m else 1,
                        "colspan": int(cs_m.group(1)) if cs_m else 1,
                    }
                )
        elif current:
            # Multi-line cell continuation
            extra = clean_inline(line)
            if extra:
                prev = current[-1]["text"]
                current[-1]["text"] = f"{prev} {extra}".strip() if prev else extra
    flush_row()
    # Drop empty leading attribute-only rows
    rows = [r for r in rows if any(c["text"] for c in r)]
    return caption, rows


def wikitable_to_text(block: str) -> tuple[str, dict]:
    caption, rows = parse_wikitable(block)
    lines: list[str] = []
    if caption:
        lines.append(caption)
    for row in rows:
        cells = [c["text"] for c in row]
        if not any(cells):
            continue
        lines.append(" | ".join(cells))
    meta = {"caption": caption, "row_count": len(rows), "rows": rows}
    return "\n".join(lines), meta


def convert_page(wikitext: str) -> tuple[str, list[dict]]:
    """Convert ProofreadPage wikitext to diplomatic plain text + structured tables."""
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<ref\b[^>]*>.*?</ref>", "", text, flags=re.S | re.I)
    text = re.sub(r"<ref\b[^>]*/\s*>", "", text, flags=re.I)
    text = _normalize_continuation_tables(text)

    tables_meta: list[dict] = []
    out_parts: list[str] = []
    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", text, flags=re.S):
        before = text[pos : m.start()]
        for ln in before.splitlines():
            cleaned = clean_inline(ln)
            # Strip leading wiki definition/list colons
            cleaned = re.sub(r"^:+\s*", "", cleaned).strip()
            if cleaned:
                out_parts.append(cleaned)
        tbl_txt, tbl_meta = wikitable_to_text(m.group(0))
        if tbl_meta["row_count"] > 0:
            tables_meta.append(tbl_meta)
        if tbl_txt:
            out_parts.append(tbl_txt)
        pos = m.end()
    after = text[pos:]
    for ln in after.splitlines():
        cleaned = clean_inline(ln)
        cleaned = re.sub(r"^:+\s*", "", cleaned).strip()
        if cleaned:
            out_parts.append(cleaned)

    final = "\n".join(out_parts)
    final = unicodedata.normalize("NFC", final).strip() + "\n"
    return final, tables_meta


def find_pdf(raw_dir: Path) -> Path:
    candidate = raw_dir / "source.pdf"
    if candidate.exists() and sha256_bytes(candidate.read_bytes()) == PDF_SHA256:
        return candidate
    for pdf in sorted(raw_dir.glob("*.pdf")):
        if sha256_bytes(pdf.read_bytes()) == PDF_SHA256:
            return pdf
    raise FileNotFoundError(f"No PDF matching SHA-256 {PDF_SHA256} in {raw_dir}")


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    pdf_path = find_pdf(raw_dir)
    ws_pages = json.loads((raw_dir / "wikisource_pages.json").read_text(encoding="utf-8"))
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = stage_dir / "_tmp_render"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    all_tables: dict[str, list[dict]] = {}

    for p in SELECTED_PAGES:
        ws_title = f"Seite:{COMMONS_FILE}/{p}"
        meta = ws_pages[ws_title]
        wikitext = meta["content"]
        qm = re.search(r'<pagequality level="(\d+)"', wikitext)
        qlevel = int(qm.group(1)) if qm else -1
        assert qlevel >= 4, f"Page {p} qlevel={qlevel} < 4"

        prefix = tmp_dir / f"p{p:03d}"
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-r",
                "200",
                "-f",
                str(p),
                "-l",
                str(p),
                "-singlefile",
                str(pdf_path),
                str(prefix),
            ],
            check=True,
        )
        png_path = prefix.with_suffix(".png")
        img = Image.open(png_path).convert("RGB")
        target_w = 1280
        if img.width > target_w:
            target_h = round(img.height * target_w / img.width)
            img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        if max(img.size) > 1600:
            scale = 1600 / max(img.size)
            img = img.resize(
                (round(img.width * scale), round(img.height * scale)),
                Image.Resampling.LANCZOS,
            )

        page_id = f"{STRATUM}-p{p:03d}"
        jpg_path = pages_dir / f"{page_id}.jpg"
        txt_path = pages_dir / f"{page_id}.txt"
        img.save(jpg_path, format="JPEG", quality=92, optimize=False)
        img_bytes = jpg_path.read_bytes()
        png_path.unlink()

        truth_text, tables_meta = convert_page(wikitext)

        # Assert zero leaked wiki/XML artifacts
        for bad in (
            "{{",
            "}}",
            "<ref",
            "<noinclude",
            "<pagequality",
            "<section",
            "<math",
            "<small",
            "class=",
            "style=",
            "rowspan",
            "colspan",
            "cellpadding",
            "cellspacing",
            "&#x",
            "'''",
            "{|",
            "|}",
            "||",
            "!!",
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
                "collection": "German Wikisource / Wikimedia Commons (Regierung zu Aachen archival copy)",
                "commons_file": COMMONS_FILE,
                "contamination": (
                    "CHURRO-DS cbeaba69 clean (23,382 German records; 0 metadata hits, "
                    "166 unrelated text hits in Fontane/Arrhenius/etc., 0/985 passage hits, "
                    "0/99,491 exact image SHA-256 hits incl. source PDF SHA-256, 0/28,080 "
                    "held-out perceptual matches, 0/66 intradraw matches, 0 manifest duplicates)."
                ),
                "convention": (
                    "German Wikisource ProofreadPage q=4 (double-validated) "
                    "Fraktur prose + structured wikitable transcriptions (table cells joined "
                    "with ' | '; {{Bruch|a|b}} rendered as 'a/b'; {{0}}/{{PRZU}}/{{Linie}} "
                    "spacing templates stripped; editorial <ref group='ER'> notes excluded; "
                    "note: de.wikisource q=4 applies standard Ue/Oe->Ü/Ö umlaut normalization "
                    "and the book's own p. 1 errata slip; NFC-normalized). Structured "
                    "cell/span representation saved alongside in tables.json."
                ),
                "source_pdf_sha256": PDF_SHA256,
                "data_source": (
                    "Wilhelm Leopold Janßen, Statistik des Kreises Heinsberg. Nach der "
                    "Aufnahme de 1861 (Heinsberg: F. G. Tilgenkamp, 1863; Public Domain on "
                    "Wikimedia Commons). Ground truth extracted deterministically by "
                    "n347_de_heinsberg_1863_tables.py from German Wikisource ProofreadPage "
                    f"q={qlevel} revision {meta['revid']}."
                ),
                "document_date": "1863",
                "document_type": (
                    "Printed Prussian district statistical tables (Fraktur; census, vital "
                    "statistics, mortality, trades, postal, roads, churches, schools, courts, "
                    "conscription, direct taxes; multi-level rotated headers, dot leaders, "
                    "ditto marks, Prussian currency Thlr./Sgr./Pf.)"
                ),
                "era": "1863 print edition (19th-century Prussian Rhineland Fraktur)",
                "era_bucket": "1850_1899",
                "height": img.height,
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": COMMONS_URL,
                "item_url": WORK_URL,
                "kind": "19th-century printed statistical tables (German Fraktur, 1861/1863)",
                "language": "German",
                "licence": "Public Domain (1863 publication; de.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "page_id": page_id,
                "pdf_page": p,
                "printed_page": p,
                "publication_city": "Heinsberg",
                "publication_country": "Kingdom of Prussia (Germany)",
                "publish_image": False,
                "reference_url": f"https://de.wikisource.org/wiki/{ws_title.replace(' ', '_')}",
                "script": "Latn",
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
