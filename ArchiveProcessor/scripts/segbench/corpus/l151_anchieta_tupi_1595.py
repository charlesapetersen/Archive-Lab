#!/usr/bin/env python3
"""Deterministic extractor and stager for L151 (Old Tupi, Anchieta 1595).

Source:
  José de Anchieta, *Arte de Grammatica da Lingoa mais Vsada na Costa do Brasil*,
  Coimbra: António de Mariz, 1595.
  Wikimedia Commons scan:
    File:Arte de Grammatica da Lingoa mais Vsada na Costa do Brasil (Anchieta 1595).djvu
  Two-contributor Validated (q=4) ProofreadPage transcriptions on Portuguese
  Wikisource (pt.wikisource.org).

Draw:
  13 Validated (q=4) body grammar pages:
    DjVu pages 7–11 (folios 1r–3r), 30–35 (folios 12v–15r), 39 (folio 17r),
    and 113 (folio 54r).
  Distinct from L53 (Luís Figueira, *Arte da língua brasílica*, Lisbon c. 1621/1628).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
from PIL import Image

STRATUM = "L151"
SOURCE = "ptwikisource-anchieta-tupi-1595"
EXPECTED_DJVU_SHA256 = "08ff8825697ce73899dc4f066adadac7fe5ae8f89d537d860d7a8193bbbf1d7b"
COMMONS_ITEM_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:Arte_de_Grammatica_da_Lingoa_mais_Vsada_na_Costa_do_Brasil_(Anchieta_1595).djvu"
)
COMMONS_DJVU_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/2/2a/"
    "Arte_de_gram%C3%A1tica_da_l%C3%ADngua_mais_usada_na_costa_do_Brasil_%281595%29.djvu"
)
DRAW_PAGES = [7, 8, 9, 10, 11, 30, 31, 32, 33, 34, 35, 39, 113]
RENDER_SIZE = "1404x2400"

# Printed folio labels verified against the scan running headers
FOLIO_LABELS = {
    7: "f. 1r",
    8: "f. 1v",
    9: "f. 2r",
    10: "f. 2v",
    11: "f. 3r",
    30: "f. 12v",
    31: "f. 13r",
    32: "f. 13v",
    33: "f. 14r",
    34: "f. 14v",
    35: "f. 15r",
    39: "f. 17r",
    113: "f. 54r",
}

CONVENTION = (
    "One printed 1595 Coimbra octavo page per image (Old Tupi grammar in "
    "16th-century Portuguese with Latin metalanguage and italic Old Tupi examples), "
    "rendered deterministically from the Wikimedia Commons DjVu at 1403x2400. "
    "Body text only: omit the running header (ARTE DA / LINGOA DO BRASIL and "
    "folio number) and bottom signature/catchword markers (e.g. A con-, C DOS, "
    "De, ✠ Eſtes). Transcribe top-to-bottom, preserving the 1595 diplomatic "
    "orthography verbatim (long-s ſ, ç, tilde contractions, diacritics, ¶, ✠, 🙰, "
    "punctuation, and italic Old Tupi forms), normalized to NFC. Reference comes "
    "from pt.wikisource.org ProofreadPage Quality Level 4 (Validated, two distinct "
    "human contributors per page)."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _strip_outer_template(text: str, name_re: str, keep_arg: int = 0) -> str:
    """Iteratively expand single-level or nested {{Template|arg|...}}."""
    pat = re.compile(r"\{\{\s*(?:" + name_re + r")\s*\|", re.I)
    changed = True
    while changed:
        changed = False
        m = pat.search(text)
        if not m:
            break
        start = m.start()
        i = m.end()
        depth = 2
        args: list[str] = []
        buf_start = i
        while i < len(text) and depth > 0:
            if text[i : i + 2] == "{{":
                depth += 2
                i += 2
            elif text[i : i + 2] == "}}":
                if depth == 2:
                    args.append(text[buf_start:i])
                    i += 2
                    depth = 0
                    break
                depth -= 2
                i += 2
            elif text[i] == "|" and depth == 2:
                args.append(text[buf_start:i])
                i += 1
                buf_start = i
            else:
                i += 1
        if depth == 0 and args:
            chosen = args[keep_arg] if keep_arg < len(args) else ""
            # Strip trailing named style params if keep_arg==0 picked e.g. '2=1em'
            text = text[:start] + chosen + text[i:]
            changed = True
    return text


def _convert_wiki_tables(text: str) -> str:
    """Convert MediaWiki {| ... |} layout tables into row-major plain text."""
    def repl(match: re.Match[str]) -> str:
        body = match.group(1)
        rows = re.split(r"^\s*\|-.*$", body, flags=re.M)
        out_rows: list[str] = []
        for row in rows:
            cells: list[str] = []
            for raw_line in row.splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                if line.startswith("|"):
                    line = line[1:].strip()
                    # Drop cell attribute prefix like style="..." | text or colspan=2 | text
                    if "|" in line:
                        parts = line.split("|", 1)
                        if re.search(r"(?:style|width|colspan|rowspan|align|class)\s*=", parts[0], re.I):
                            line = parts[1].strip()
                if line:
                    cells.append(line)
            if cells:
                out_rows.append(" ".join(cells))
        return "\n".join(out_rows)

    return re.sub(r"\{\|[^\n]*\n(.*?)\|\}", repl, text, flags=re.S)


def clean_wikitext(raw: str, djvu_page: int) -> str:
    t = raw.replace("\r\n", "\n").replace("\r", "\n")

    # Strip editorial footnotes and notas de transcrição blocks completely
    t = re.sub(r"<noinclude>\s*<ref[^>]*>.*?</ref>\s*</noinclude>", "", t, flags=re.S | re.I)
    t = re.sub(r"<ref[^>]*>.*?</ref>", "", t, flags=re.S | re.I)
    t = re.sub(
        r"<noinclude>(?:(?!</noinclude>).)*?<h2>\s*Notas de transcrição\s*</h2>(?:(?!</noinclude>).)*?</noinclude>",
        "",
        t,
        flags=re.S | re.I,
    )

    # Strip <includeonly>...</includeonly> (used on p. 31 to hold text physically printed on p. 32)
    t = re.sub(r"<includeonly>.*?</includeonly>", "", t, flags=re.S | re.I)

    # Strip proofread header <noinclude><pagequality .../>{{Cabeçalho...}}...</noinclude>
    t = re.sub(r"<pagequality[^>]*/>", "", t, flags=re.I)
    t = re.sub(r"\{\{\s*[Cc]abeçalho\s*\|[^{}]*\}\}", "", t)

    # Strip bottom signature / catchword noinclude blocks ({{Alinhado à direita|...}} or {{d|...}})
    t = re.sub(
        r"<noinclude>(?:(?!</noinclude>).)*?\{\{\s*(?:Alinhado à direita|d)\s*\|(?:(?!</noinclude>).)*?</noinclude>",
        "",
        t,
        flags=re.S | re.I,
    )

    # Convert MediaWiki layout tables to plain row-major lines
    t = _convert_wiki_tables(t)

    # Note: p. 32 places its printed opening sentence inside <noinclude>...</noinclude>
    # for transclusion reasons; we verified visually on p032.png that the text IS printed
    # at the top of the page, so unwrap remaining <noinclude> tags rather than deleting them.
    t = re.sub(r"</?(?:noinclude|onlyinclude|section|div|p|nowiki)[^>]*>", "", t, flags=re.I)

    # Remove layout-only templates
    t = re.sub(r"\{\{\s*(?:alinhamento deslocado|NOP|espaço vertical|reflist)\b[^{}]*\}\}", "", t, flags=re.I)

    # Unwrap wiki links [[w:Target|Label]] or [[Target|Label]] -> Label BEFORE template parsing
    # so '|' inside links is not mistaken for a template argument separator.
    t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", t)

    # Unwrap templates carrying printed text
    t = _strip_outer_template(t, r"PT", keep_arg=0)
    t = _strip_outer_template(t, r"Capitular|capitular", keep_arg=0)
    t = _strip_outer_template(t, r"nota", keep_arg=0)
    t = _strip_outer_template(t, r"Começo de palavra hifenizada|começo de palavra hifenizada", keep_arg=0)
    t = _strip_outer_template(t, r"Bloco itálico", keep_arg=0)
    t = _strip_outer_template(t, r"Centralizado|centralizado", keep_arg=0)
    t = _strip_outer_template(t, r"t2|t3", keep_arg=0)

    # Drop any remaining named gap templates -> single space
    t = re.sub(r"\{\{\s*gap\s*\|[^{}]*\}\}", " ", t, flags=re.I)

    # Line breaks
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)

    # Bold/italic wiki markup
    t = re.sub(r"'{2,5}", "", t)

    # HTML entities -> Unicode (e.g. &#8239;&#770;&#785;)
    t = html.unescape(t)

    # Guard against residual markup
    for bad in ("{{", "}}", "[[", "]]", "{|", "|}", "|-", "<", ">"):
        if bad in t:
            raise ValueError(f"Residual markup {bad!r} on DjVu page {djvu_page}:\n{t}")

    # Normalize whitespace per line and collapse excessive blank lines
    lines = [re.sub(r"[ \t\u00a0\u202f]+", " ", ln).strip() for ln in t.split("\n")]
    out_lines: list[str] = []
    blank = 0
    for ln in lines:
        if not ln:
            blank += 1
            if blank <= 1 and out_lines:
                out_lines.append("")
        else:
            blank = 0
            out_lines.append(ln)
    while out_lines and not out_lines[-1]:
        out_lines.pop()

    # Check if p. 7 opening line duplicated "ſoffre" or anything? No, clean.
    text = "\n".join(out_lines) + "\n"
    return unicodedata.normalize("NFC", text)


def stage(djvu_path: Path, meta_path: Path, stage_dir: Path) -> None:
    if not djvu_path.is_file():
        raise FileNotFoundError(f"Missing DjVu: {djvu_path}")
    actual_sha = sha256_file(djvu_path)
    if actual_sha != EXPECTED_DJVU_SHA256:
        raise ValueError(f"DjVu SHA-256 mismatch: {actual_sha} != {EXPECTED_DJVU_SHA256}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    pages_by_num: dict[int, dict] = {}
    for pg in meta["query"]["pages"].values():
        num = int(pg["title"].split("/")[-1])
        pages_by_num[num] = pg

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for num in DRAW_PAGES:
            if num not in pages_by_num:
                raise KeyError(f"Missing metadata for DjVu page {num}")
            pg = pages_by_num[num]
            pr = pg.get("proofread", {})
            if pr.get("quality") != 4:
                raise ValueError(f"Page {num} is not q=4 Validated: {pr}")
            rev = pg["revisions"][0]
            revid = int(rev["revid"])
            raw = rev["slots"]["main"]["*"]
            truth = clean_wikitext(raw, num)

            page_id = f"anchieta1595_p{num:03d}"
            img_path = pages_dir / f"{SOURCE}__{page_id}.png"
            txt_path = pages_dir / f"{SOURCE}__{page_id}.txt"

            ppm_path = tmp_path / f"p{num:03d}.ppm"
            subprocess.run(
                ["ddjvu", "-format=ppm", f"-size={RENDER_SIZE}", f"-page={num}", str(djvu_path), str(ppm_path)],
                check=True,
            )
            with Image.open(ppm_path) as im:
                rgb = im.convert("RGB")
                rgb.save(img_path, format="PNG", optimize=True)
                width, height = rgb.size
            ppm_path.unlink(missing_ok=True)

            txt_path.write_text(truth, encoding="utf-8")

            row = {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "booklet": "anchieta-1595-coimbra",
                "title": (
                    f"José de Anchieta, Arte de Grammatica da Lingoa mais Vsada na "
                    f"Costa do Brasil (Coimbra, 1595), {FOLIO_LABELS[num]} (DjVu p. {num})"
                ),
                "language": "Old Tupi / Portuguese / Latin",
                "script": "Latn",
                "era": "16th century (1595)",
                "date_note": "1595",
                "kind": "Printed 16th-century grammar (Old Tupi, Portuguese, Latin; long-s ſ)",
                "collection": "Wikimedia Commons / Portuguese Wikisource (António de Mariz, Coimbra, 1595)",
                "publication_city": "Coimbra",
                "publication_country": "Portugal",
                "licence": (
                    "Public Domain (1595 António de Mariz Coimbra imprint via Wikimedia Commons). "
                    "Portuguese Wikisource contributors, pinned q=4 Validated revisions under CC BY-SA 4.0."
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "image_url": COMMONS_DJVU_URL,
                "item_url": COMMONS_ITEM_URL,
                "work_url": COMMONS_ITEM_URL,
                "reference_url": f"https://pt.wikisource.org/wiki/Special:PermanentLink/{revid}",
                "reference_revision": revid,
                "reference_quality": 4,
                "source_djvu_page": num,
                "source_djvu_sha256": EXPECTED_DJVU_SHA256,
                "image_sha256": sha256_file(img_path),
                "image_source_sha256": sha256_file(img_path),
                "truth_sha256": sha256_file(txt_path),
                "truth_chars": len(truth.strip()),
                "truth_lines": len([ln for ln in truth.splitlines() if ln.strip()]),
                "width": width,
                "height": height,
                "over_cap": False,
                "convention": CONVENTION,
                "contamination": (
                    "Public 1595 Coimbra grammar; diplomatic transcription hosted on Portuguese Wikisource. "
                    "General web-crawl pretraining exposure is possible and unknown. CHURRO-DS audit receipt "
                    "recorded in L151-churro-audit.json."
                ),
            }
            rows.append(row)

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {len(rows)} pages ({total_chars:,} chars) -> {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--djvu",
        type=Path,
        default=Path.home()
        / "Library/Caches/ArchiveSuiteRehearsal/w52-americas-anchieta-stage"
        / "Arte_de_gram_tica_da_l_ngua_mais_usada_na_costa_do_Brasil__1595_.djvu",
    )
    ap.add_argument(
        "--meta",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-americas-anchieta-meta/pages.json",
    )
    ap.add_argument(
        "--stage-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/stage-l151-anchieta",
    )
    args = ap.parse_args()
    stage(args.djvu, args.meta, args.stage_dir)


if __name__ == "__main__":
    main()
