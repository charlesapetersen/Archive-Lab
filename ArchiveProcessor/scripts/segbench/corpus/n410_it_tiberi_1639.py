#!/usr/bin/env python3
"""Deterministic builder for N410: Carlo Tiberi, Nuova e vera relazione del
terremoto successo nella città della Matrice (Roma: Domenico Marciani, 1639).

Freezes 10 clean, zero-uncertainty double-validated (ProofreadPage quality
level 4) diplomatic pages (p01–p10: title page, main relatione, and opening
pages of the AGGIVNTA; p11–p12 excluded for ink blot holes obscuring text,
including Wikisource's {{??|anch’}} marker on p11) of a 17th-century printed
Roman news pamphlet / avviso-relazione reporting the October 1639 Amatrice
earthquake (Biblioteca Casanatense, Roma; Public Domain scan hosted on
Wikimedia Commons / Italian Wikisource).

Extracts strictly the diplomatic section (`<section begin="s1" />...<section
end="s1" />`, discarding the modernized critical section `s2`), preserving
1639 orthography (long-s ſ, historical u/v, nasal tildes ã/ẽ/õ/ũ, &). Normalizes
the 6 editor-substituted IPA esh glyphs (U+0283 `ʃ`) in italic lines to Latin
small letter long s (U+017F `ſ`), strips MediaWiki formatting templates using
an explicit allowlist, and normalizes to NFC.

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/it-tiberi-1639-n410/
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import unicodedata
import urllib.parse
import urllib.request

from PIL import Image

STRATUM = "N410"
SOURCE = "it-tiberi-1639"
USER_AGENT = "ArchiveSuite-Bench/1.0 (https://github.com/charlesapetersen/Archive-Lab; archival research)"

COMMONS_FILE = (
    "Tiberi - Nuova, e vera relazione del terribile, e spaventoso terremoto "
    "successo nella città della Matrice, Roma, 1639.djvu"
)
INDICE_URL = (
    "https://it.wikisource.org/wiki/Indice:"
    + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))
)
DJVU_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/9/98/"
    + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))
)
DJVU_SHA1 = "c33870165acd745046251aa182cbcedae7a677b1"

# Exclude p11 (large ink blot; Wikisource {{??|anch’}} uncertainty marker) and
# p12 (ink holes obscuring danno/fanno). Keeps all 10 clean, zero-uncertainty
# q=4 double-validated diplomatic pages (p01–p10).
PAGES: list[int] = list(range(1, 11))

DEFAULT_RAW_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n409-it-tiberi-1639"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/it-tiberi-1639-n410"

COLLECTION = "Biblioteca Casanatense, Roma (via Italian Wikisource / Wikimedia Commons)"
SOURCE_WORK = (
    "Carlo Tiberi, Nuova, e vera relazione del terribile, e spaventoso "
    "terremoto successo nella città della Matrice (Roma: Domenico Marciani, 1639)"
)
LICENCE = (
    "Public domain scan (Biblioteca Casanatense - Roma, 1639 print); "
    "CC BY-SA 4.0 transcription (it.wikisource.org ProofreadPage q=4)"
)
CONVENTION = (
    "Diplomatic human transcription (it.wikisource.org ProofreadPage quality level 4, "
    "double-validated, strictly <section begin=\"s1\"> diplomatic layer; critical s2 layer "
    "discarded). Preserves 1639 Roman print orthography including long-s (ſ), historical u/v "
    "(NVOVA, RELATIONE, vn, hauergli), nasal tildes (ã/ẽ/õ/ũ), and page-break hyphenated "
    "fragments via {{Pt|shown|full}}. Normalizes 6 editor-substituted italic U+0283 (ʃ) to "
    "U+017F (ſ); ornamental drop-cap {{FI|alt=...}} text prepended; NFC-normalized."
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _extract_balanced_template(text: str, start: int) -> tuple[str, int]:
    """Given index at '{{', return (inner_text, end_index_exclusive)."""
    depth = 0
    i = start
    while i < len(text) - 1:
        if text[i:i + 2] == "{{":
            depth += 1
            i += 2
        elif text[i:i + 2] == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                return text[start + 2:i - 2], i
        else:
            i += 1
    raise ValueError(f"Unbalanced template starting at {start}: {text[start:start+60]!r}")


def _split_top_level_pipes(inner: str) -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    depth = 0
    i = 0
    while i < len(inner):
        if inner[i:i + 2] == "{{":
            depth += 1
            cur.append("{{")
            i += 2
        elif inner[i:i + 2] == "}}":
            depth -= 1
            cur.append("}}")
            i += 2
        elif inner[i] == "|" and depth == 0:
            parts.append("".join(cur))
            cur = []
            i += 1
        else:
            cur.append(inner[i])
            i += 1
    parts.append("".join(cur))
    return parts


def _render_template(inner: str) -> str:
    parts = _split_top_level_pipes(inner)
    name = parts[0].strip().lower()
    args = parts[1:]

    if name in ("rule", "nop"):
        return ""
    if name in ("ct", "centrato", "sc", "smaller", "larger"):
        # Text is the last positional argument (parameters like f=, L=, v=, w= have '=').
        positional = [a for a in args if not re.match(r"^[A-Za-z_-]+\s*=", a.strip())]
        content = positional[-1] if positional else ""
        return _clean_markup(content)
    if name == "w":
        # {{W|target|display}} -> display
        if len(args) >= 2:
            return _clean_markup(args[1])
        return _clean_markup(args[0]) if args else ""
    if name == "pt":
        # {{Pt|shown_on_this_page|full_word}} -> exact on-page fragment
        return _clean_markup(args[0]) if args else ""
    if name == "fi":
        # Ornamental drop cap / vignette: emit alt text if present (with trailing space for E).
        alt = ""
        for a in args:
            m = re.match(r"^\s*alt\s*=\s*(.*)$", a, re.S)
            if m:
                alt = m.group(1).strip()
        if alt == "È":
            return alt + " "
        return alt
    raise ValueError(f"Unexpected template in s1: {{{{{inner[:60]}}}}}")


def _clean_markup(raw: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(raw):
        if raw[i:i + 2] == "{{":
            inner, end = _extract_balanced_template(raw, i)
            out.append(_render_template(inner))
            i = end
        else:
            out.append(raw[i])
            i += 1
    s = "".join(out)
    # Remove italics / bold wiki quotes.
    s = s.replace("'''", "").replace("''", "")
    # Remove any HTML tags (none expected in s1 body).
    s = re.sub(r"<[^>]+>", "", s)
    # Normalize editor-substituted IPA esh (U+0283) in italic lines to Latin long s (U+017F).
    s = s.replace("\u0283", "\u017f")
    return s


def extract_diplomatic_s1(wikitext: str, page_num: int) -> str:
    ms = re.search(r'<section begin="s1"\s*/>(.*?)<section end="s1"\s*/>', wikitext, re.S)
    if not ms:
        raise ValueError(f"Page {page_num}: missing s1 diplomatic section")
    s1 = ms.group(1)
    cleaned = _clean_markup(s1)
    # Normalize whitespace per line and collapse 3+ blank lines.
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    text = unicodedata.normalize("NFC", text)
    # Sanity checks
    if "{{" in text or "}}" in text or "<" in text or ">" in text:
        raise ValueError(f"Page {page_num}: leftover markup in extracted text: {text!r}")
    if "\u0283" in text:
        raise ValueError(f"Page {page_num}: residual U+0283 in text")
    return text


def ensure_raw(raw_dir: pathlib.Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_json = raw_dir / "pages_raw.json"
    if not raw_json.is_file():
        titles = "|".join(f"Pagina:{COMMONS_FILE}/{i}" for i in PAGES)
        url = "https://it.wikisource.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query",
            "titles": titles,
            "prop": "revisions",
            "rvprop": "ids|timestamp|user|content",
            "rvslots": "main",
            "format": "json",
        })
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw_json.write_bytes(r.read())

    djvu_path = raw_dir / "tiberi_1639.djvu"
    if not djvu_path.is_file():
        req = urllib.request.Request(DJVU_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as r:
            djvu_path.write_bytes(r.read())

    img_dir = raw_dir / "pages"
    img_dir.mkdir(parents=True, exist_ok=True)
    for pg in PAGES:
        jpg = img_dir / f"p{pg:02d}.jpg"
        if not jpg.is_file():
            ppm = img_dir / f"p{pg:02d}.ppm"
            subprocess.check_call(["ddjvu", "-format=ppm", f"-page={pg}", str(djvu_path), str(ppm)])
            im = Image.open(ppm)
            im.save(jpg, "JPEG", quality=92)
            ppm.unlink()


def stage_corpus(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    ensure_raw(raw_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads((raw_dir / "pages_raw.json").read_text(encoding="utf-8"))
    by_num = {
        int(pg["title"].split("/")[-1]): pg
        for pg in data["query"]["pages"].values()
    }
    script_sha = _sha256_file(pathlib.Path(__file__))
    manifest_rows = []

    for idx_i, pg_num in enumerate(PAGES, start=1):
        pg = by_num[pg_num]
        rev = pg["revisions"][0]
        wikitext = rev["slots"]["main"]["*"]
        mq = re.search(r'pagequality level="(\d)" user="([^"]*)"', wikitext)
        if not mq or mq.group(1) != "4":
            raise ValueError(f"Page {pg_num}: expected ProofreadPage q=4, got {mq}")
        text = extract_diplomatic_s1(wikitext, pg_num)

        page_id = f"{STRATUM}-{idx_i:02d}"
        stem = f"{SOURCE}__{page_id}"
        src_jpg = raw_dir / "pages" / f"p{pg_num:02d}.jpg"
        dst_jpg = pages_dir / f"{stem}.jpg"
        dst_txt = pages_dir / f"{stem}.txt"

        img_bytes = src_jpg.read_bytes()
        dst_jpg.write_bytes(img_bytes)
        txt_bytes = (text + "\n").encode("utf-8")
        dst_txt.write_bytes(txt_bytes)

        with Image.open(dst_jpg) as im:
            w, h = im.size

        revid = rev["revid"]
        ref_url = f"https://it.wikisource.org/w/index.php?oldid={revid}"
        section_label = (
            "Title page" if pg_num == 1
            else ("Aggiunta (pp. 9–10)" if pg_num >= 9 else "Relatione (pp. 2–8)")
        )
        row = {
            "stratum": STRATUM,
            "page_id": page_id,
            "source": SOURCE,
            "source_filename": f"{stem}.jpg",
            "image": f"pages/{stem}.jpg",
            "truth": f"pages/{stem}.txt",
            "image_sha256": _sha256_bytes(img_bytes),
            "truth_sha256": _sha256_bytes(txt_bytes),
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
            "width": w,
            "height": h,
            "language": "Italian",
            "script": "Latn",
            "doc_type": "type",
            "kind": "17c Italian printed news pamphlet (avviso / relazione)",
            "era": "1639 (early modern Roman news pamphlet; Amatrice earthquake)",
            "document_date": "1639",
            "publication_city": "Rome",
            "publication_country": "IT",
            "collection": COLLECTION,
            "source_work": SOURCE_WORK,
            "source_page": f"DjVu p. {pg_num} ({section_label})",
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "gt_origin": "external-human-verified",
            "convention": CONVENTION,
            "contamination": "Verified via pinned CHURRO-DS cbeaba69 audit (metadata, passage, exact image SHA-256, held-out perceptual).",
            "reference_url": ref_url,
            "edition_url": INDICE_URL,
            "item_url": INDICE_URL,
            "image_url": DJVU_URL,
            "extraction_script_sha256": script_sha,
        }
        manifest_rows.append(row)
        print(f"{page_id} (p{pg_num:02d}): {w}x{h} px, {len(text):4d} chars, {len(text.splitlines()):2d} lines | {text[:60].replace(chr(10), ' ')}")

    sp_path = stage_dir / "source-pairs.jsonl"
    sp_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )
    total_chars = sum(r["truth_chars"] for r in manifest_rows)
    total_lines = sum(r["truth_lines"] for r in manifest_rows)
    print(f"Staged {len(manifest_rows)} pages, {total_chars:,} chars, {total_lines} lines -> {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw-dir", type=pathlib.Path, default=DEFAULT_RAW_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    stage_corpus(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
