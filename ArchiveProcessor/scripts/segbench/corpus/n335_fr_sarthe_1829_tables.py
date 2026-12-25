#!/usr/bin/env python3
"""Stage N335: 1829 French statistical & topographical tables (Pesche, Sarthe, Tome I).

Source:
  Julien Rémy Pesche, *Dictionnaire topographique, historique et statistique de la Sarthe,
  suivi d'une biographie et d'une bibliographie*, Tome premier (Le Mans: Monnoyer,
  Imprimeur du Roi; Paris: Bachelier, Libraire, Quai des Augustins, 1829).
  Bibliothèque de l'Université d'Ottawa scan, Public Domain on Wikimedia Commons:
    File:Dictionnaire topographique, historique et statistique de la Sarthe, Tome I - Julien Remy Pesche.djvu
  Human-proofread (q=3/q=4) structured wikitable transcriptions on French Wikisource:
    https://fr.wikisource.org/wiki/Livre:Dictionnaire_topographique,_historique_et_statistique_de_la_Sarthe,_Tome_I_-_Julien_Remy_Pesche.djvu

12 visually inspected, crisp, unclipped, watermark-free 1829 French letterpress table
pages spanning two distinct tabular genres:
  - 7 braced administrative/parish hierarchy registers (DjVu pp. 460 [q=4 Validated],
    462, 466, 467, 469, 470, 473; multi-level curly-brace rowspan hierarchies mapping
    Archidiaconés -> Doyennés -> Paroisses -> Élections -> Départements)
  - 5 metric vs. royal French measurement conversion schedules (DjVu pp. 498, 499,
    500, 501 [landscape rotated 90° CW upright], 502; dot leaders, multi-level
    colspan/rowspan headers, dense 8-decimal numeric matrices, footnotes).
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

STRATUM = "N335"
SOURCE = "fr-pesche-sarthe-1829-tables"
SELECTED_PAGES = [460, 462, 466, 467, 469, 470, 473, 498, 499, 500, 501, 502]
ROTATE_CW_90 = {501}
DJVU_SHA256 = "03c37ff3aa707abb26e9d94256dd830820310e05d78e7d436b8e35d4e96d6b97"
COMMONS_FILE = (
    "Dictionnaire topographique, historique et statistique de la Sarthe, "
    "Tome I - Julien Remy Pesche.djvu"
)
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/6/6f/"
    "Dictionnaire_topographique%2C_historique_et_statistique_de_la_Sarthe%2C_"
    "Tome_I_-_Julien_Remy_Pesche.djvu"
)
WORK_URL = (
    "https://fr.wikisource.org/wiki/"
    "Livre:Dictionnaire_topographique,_historique_et_statistique_de_la_Sarthe,"
    "_Tome_I_-_Julien_Remy_Pesche.djvu"
)
DEFAULT_RAW = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-fr-sarthe-1829"
)
DEFAULT_STAGE = DEFAULT_RAW / "stage"

# Visually verified diplomatic fixes against the rendered 1829 scans.
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {
    462: [
        ("Sainte-Jame-sur-Sarlhe", "Sainte-Jame-sur-Sarthe"),
    ],
    498: [
        ("116640/445296", "116640/443296"),
    ],
    501: [
        ("doans ses commentaires", "dans ses commentaires"),
        ("0.199951000 | 0.0225000 | 0.513074000", "0.199951000 | 0.2250000 | 0.513074000"),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _unwrap_template(text: str, name: str, pick_idx: int = 0) -> str:
    """Iteratively unwrap simple non-nested {{name|arg0|arg1|...}} templates."""
    pat = re.compile(r"\{\{\s*" + re.escape(name) + r"\s*\|([^{}]*)\}\}", flags=re.I)
    while True:
        new_text, count = pat.subn(
            lambda m: (
                m.group(1).split("|")[pick_idx].strip()
                if len(m.group(1).split("|")) > pick_idx
                else m.group(1).split("|")[0].strip()
            ),
            text,
        )
        if count == 0:
            return new_text
        text = new_text


def clean_inline(text: str) -> str:
    """Resolve inline French Wikisource markup diplomatically."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<nowiki\s*/>", "", text, flags=re.I)
    text = re.sub(r"__NOTOC__", "", text)
    text = re.sub(r"<section\b[^>]*/?>", "", text, flags=re.I)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"</?(?:div|span|center|p|small|big|sub|sup)\b[^>]*>", "", text, flags=re.I)

    # Zero-arg formatting/separator templates
    text = re.sub(r"\{\{\s*(?:séparateur4|---)\s*\}\}", "", text, flags=re.I)
    text = re.sub(r"\{\{\s*e\s*\}\}", "e", text)
    text = re.sub(r"\{\{\s*re\s*\}\}", "re", text)
    text = re.sub(r"\{\{\s*nr(?:\|[^{}]*)?\s*\}\}", "", text, flags=re.I)

    # Content-bearing templates (iterate inside-out for nested templates)
    for _ in range(5):
        prev = text
        # {{corr|printed|corrected}} -> printed (diplomatic)
        text = _unwrap_template(text, "corr", pick_idx=0)
        # {{abréviation|abbr|full}} -> abbr (diplomatic)
        text = _unwrap_template(text, "abréviation", pick_idx=0)
        # Formatting wrappers -> first positional arg
        for tpl in ("sc", "c", "t3", "t4", "t5", "nobr", "rom", "droite"):
            text = _unwrap_template(text, tpl, pick_idx=0)
        if text == prev:
            break

    # Remove bold/italic wiki markers
    text = text.replace("'''", "").replace("''", "")
    text = html.unescape(text)
    text = text.replace("\u00a0", " ")
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def extract_refs(text: str) -> tuple[str, list[str]]:
    """Replace inline <ref>...</ref> with (1), (2), ... and return footnote bodies."""
    footnotes: list[str] = []
    named_idx: dict[str, int] = {}

    def _ref_sub(m: re.Match) -> str:
        attrs = m.group(1) or ""
        body = m.group(2)
        name_m = re.search(r'name\s*=\s*"?([^"\s/>]+)"?', attrs, flags=re.I)
        name = name_m.group(1) if name_m else None
        if body is None:
            if name and name in named_idx:
                return f" ({named_idx[name]})"
            return ""
        idx = len(footnotes) + 1
        if name:
            named_idx[name] = idx
        cleaned = clean_inline(body.replace("\n", " "))
        footnotes.append(f"({idx}) {cleaned}")
        return f" ({idx})"

    text = re.sub(
        r"<ref\b([^>]*?)(?:/>|>(.*?)</ref>)",
        lambda m: _ref_sub(m),
        text,
        flags=re.S | re.I,
    )
    return text, footnotes


def parse_wikitable(block: str) -> tuple[str | None, list[list[dict]]]:
    """Parse a single MediaWiki {| ... |} block into (caption, rows of cells)."""
    body = block.strip()
    if body.startswith("{|"):
        body = body[2:]
    if body.endswith("|}"):
        body = body[:-2]
    if "\n" in body:
        body = body.split("\n", 1)[1]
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
            sep = "!!" if is_header else "||"
            content = line[1:]
            parts = content.split(sep)
            for part in parts:
                part = part.strip()
                attrs = ""
                cell_text = part
                if "|" in part:
                    left, right = part.split("|", 1)
                    if re.search(
                        r"\b(?:rowspan|colspan|style|align|valign|class|width)\s*=",
                        left,
                        flags=re.I,
                    ):
                        attrs = left
                        cell_text = right
                rs_m = re.search(r'rowspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                cs_m = re.search(r'colspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                current.append(
                    {
                        "text": clean_inline(cell_text),
                        "header": is_header,
                        "rowspan": int(rs_m.group(1)) if rs_m else 1,
                        "colspan": int(cs_m.group(1)) if cs_m else 1,
                    }
                )
    flush_row()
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
    """Convert French ProofreadPage wikitext to diplomatic plain text + tables."""
    # Preserve <noinclude> blocks containing {| or |} (the column headers printed
    # on every parish table page in the physical 1829 book).
    def _noinc_sub(m: re.Match) -> str:
        inner = m.group(1)
        if "{|" in inner or "|}" in inner:
            inner = re.sub(r"<pagequality\b[^>]*/?>", "", inner, flags=re.I)
            inner = re.sub(r"\{\{\s*nr(?:\|[^{}]*)?\s*\}\}", "", inner, flags=re.I)
            inner = re.sub(r"<references\s*/>", "", inner, flags=re.I)
            return inner
        return ""

    text = re.sub(r"<noinclude>(.*?)</noinclude>", _noinc_sub, wikitext, flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<references\s*/>", "", text, flags=re.I)

    def _math_sub(m: re.Match) -> str:
        inner = m.group(1).replace("\n", " ")
        inner = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"\1/\2", inner)
        return re.sub(r"\s+", " ", inner).strip()

    text = re.sub(r"<math>(.*?)</math>", _math_sub, text, flags=re.S | re.I)
    text, footnotes = extract_refs(text)

    tables_meta: list[dict] = []
    out_parts: list[str] = []
    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", text, flags=re.S):
        before = text[pos : m.start()]
        for _ in range(3):
            prev_b = before
            for tpl in ("c", "t3", "t4", "t5", "sc"):
                before = _unwrap_template(before, tpl, pick_idx=0)
            if before == prev_b:
                break
        for ln in before.splitlines():
            cleaned = clean_inline(ln)
            if cleaned:
                out_parts.append(cleaned)
        tbl_txt, tbl_meta = wikitable_to_text(m.group(0))
        tables_meta.append(tbl_meta)
        if tbl_txt:
            out_parts.append(tbl_txt)
        pos = m.end()
    after = text[pos:]
    for _ in range(3):
        prev_a = after
        for tpl in ("c", "t3", "t4", "t5", "sc"):
            after = _unwrap_template(after, tpl, pick_idx=0)
        if after == prev_a:
            break
    for ln in after.splitlines():
        cleaned = clean_inline(ln)
        if cleaned:
            out_parts.append(cleaned)

    if footnotes:
        out_parts.extend(footnotes)

    final = "\n".join(out_parts)
    # Strip any residual double spaces around footnote markers inside cells
    final = unicodedata.normalize("NFC", final).strip() + "\n"
    return final, tables_meta


def find_djvu(raw_dir: Path) -> Path:
    djvus = sorted(raw_dir.glob("*.djvu"))
    if not djvus:
        raise FileNotFoundError(f"No DjVu found in {raw_dir}")
    for d in djvus:
        if sha256_bytes(d.read_bytes()) == DJVU_SHA256:
            return d
    raise ValueError(f"No DjVu matching SHA-256 {DJVU_SHA256} in {raw_dir}")


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    djvu_path = find_djvu(raw_dir)
    ws_revs = json.loads((raw_dir / "wikisource_pages.json").read_text(encoding="utf-8"))

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = stage_dir / "_tmp_render"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    all_tables: dict[str, list[dict]] = {}

    for p in SELECTED_PAGES:
        rec = ws_revs[str(p)]
        assert rec["quality"] >= 3, f"Page {p} quality={rec['quality']} < 3"
        tiff_path = tmp_dir / f"p{p:03d}.tiff"
        subprocess.run(
            ["ddjvu", "-format=tiff", f"-page={p}", str(djvu_path), str(tiff_path)],
            check=True,
        )
        img = Image.open(tiff_path).convert("RGB")
        if p in ROTATE_CW_90:
            img = img.transpose(Image.Transpose.ROTATE_270)
        target_w = 1280
        if img.width > target_w:
            target_h = round(img.height * target_w / img.width)
            img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        if max(img.size) > 1920:
            scale = 1920 / max(img.size)
            img = img.resize(
                (round(img.width * scale), round(img.height * scale)),
                Image.Resampling.LANCZOS,
            )

        page_id = f"{STRATUM}-p{p:03d}"
        jpg_path = pages_dir / f"{page_id}.jpg"
        txt_path = pages_dir / f"{page_id}.txt"
        img.save(jpg_path, format="JPEG", quality=92, optimize=False)
        img_bytes = jpg_path.read_bytes()

        truth_text, tables_meta = convert_page(rec["wikitext"])
        for old, new in PAGE_FIXES.get(p, []):
            assert old in truth_text, f"PAGE_FIXES target not found on p{p}: {old!r}"
            truth_text = truth_text.replace(old, new, 1)
            for tbl in tables_meta:
                for row in tbl["rows"]:
                    row_joined = " | ".join(c["text"] for c in row)
                    if old in row_joined:
                        # Single-cell match first, else row-wide match for multi-cell context
                        matched = False
                        for cell in row:
                            if old in cell["text"]:
                                cell["text"] = cell["text"].replace(old, new, 1)
                                matched = True
                        if not matched and " | " in old:
                            old_parts = old.split(" | ")
                            new_parts = new.split(" | ")
                            if len(old_parts) == len(new_parts):
                                vals = [c["text"] for c in row]
                                for i in range(len(vals) - len(old_parts) + 1):
                                    if vals[i : i + len(old_parts)] == old_parts:
                                        for j, np_val in enumerate(new_parts):
                                            row[i + j]["text"] = np_val
                                        break

        # Assert no leaked wiki/XML artifacts
        for bad in ("{{", "}}", "<ref", "<noinclude", "<pagequality", "<math", "class=", "\\frac"):
            assert bad not in truth_text, f"Leaked markup {bad!r} on page {p}"
        assert len(tables_meta) >= 1, f"No wikitable parsed on page {p}"

        txt_path.write_text(truth_text, encoding="utf-8")
        txt_bytes = txt_path.read_bytes()
        all_tables[page_id] = tables_meta
        tiff_path.unlink()

        rows.append(
            {
                "collection": "French Wikisource / Wikimedia Commons (Université d'Ottawa DjVu)",
                "commons_file": COMMONS_FILE,
                "contamination": "Pending CHURRO-DS audit (updated on freeze).",
                "convention": (
                    "French Wikisource ProofreadPage q=3/q=4 diplomatic 1829 letterpress "
                    "wikitable transcriptions (table cells joined with ' | '; rowspan/colspan "
                    "preserved in tables.json; <noinclude>-wrapped column headers kept because "
                    "they print on every physical scan; footnotes moved to bottom as (1), (2), ...; "
                    "landscape p. 501 rotated 90 deg CW upright)."
                ),
                "source_djvu_sha256": DJVU_SHA256,
                "data_source": (
                    "J. R. Pesche, Dictionnaire topographique, historique et statistique de la "
                    "Sarthe, Tome I (Le Mans: Monnoyer, 1829; Public Domain). Ground truth "
                    "extracted deterministically by n335_fr_sarthe_1829_tables.py from French "
                    f"Wikisource ProofreadPage q={rec['quality']} revision {rec['revid']}."
                ),
                "document_date": "1829",
                "document_type": (
                    "Printed administrative parish hierarchy tables (braced multi-level rowspan) "
                    "and metric/old-measures conversion schedules"
                ),
                "era": "1829 Restoration France (letterpress statistical dictionary)",
                "era_bucket": "1800_1849",
                "height": img.height,
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": COMMONS_URL,
                "item_url": WORK_URL,
                "kind": (
                    "19th-century printed French administrative hierarchy registers and metric "
                    "conversion tables (Pesche 1829)"
                ),
                "language": "French",
                "licence": "Public Domain (1829 print; fr.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "page_id": page_id,
                "pdf_page": p,
                "publication_city": "Le Mans",
                "publication_country": "France",
                "publish_image": False,
                "reference_url": f"https://fr.wikisource.org/wiki/{rec['title'].replace(' ', '_')}",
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
                "ws_qlevel": rec["quality"],
                "ws_revid": rec["revid"],
                "ws_user": rec["user"],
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
