#!/usr/bin/env python3
"""Stage 12 interlinear Nheengatu (yrl) legend pages from O Selvagem (1876).

Source:
  José Vieira Couto de Magalhães, *O Selvagem* (1st ed., Rio de Janeiro:
  Typographia da Reforma, 1876). Public-domain scan hosted on Wikimedia Commons
  from the Biblioteca Digital do Senado Federal (`File:O Selvagem (Senado Federal).pdf`,
  SHA-256 cbc10d51569170e6acbd6593ad24754957a819f5d84be2d8935155d357ded4ec).

Transcription:
  Pinned Portuguese Wikisource (`pt.wikisource.org`) ProofreadPage revisions
  (1 validated level-4 page, p. 210, and 11 proofread level-3 pages, all by
  human contributor Trooper57 in 2025; CC BY-SA 4.0).

Extraction is deterministic:
  - strips `<noinclude>` running headers and proofread tags;
  - extracts `<ref>` footnotes in document order after the body text;
  - parses nested `{{til|yrl|word|gloss}}` templates into paired interlinear
    blocks (Nheengatu line above Portuguese gloss line, separated by blank lines
    between `{{clear}}` paragraphs);
  - keeps the printed reading on `{{cor|printed|corr}}`, `{{corr|printed|corr}}`,
    and `{{sic|printed|corr}}`, and unwraps `{{reconstruído|text}}`;
  - normalizes the single unambiguous Cyrillic homoglyph pair (`ха` -> `xa` on p. 223)
    to Latin and normalizes output to Unicode NFC.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import unicodedata

import extension_manifest as E

STRATUM = "L159"
SOURCE = "pt-wikisource-o-selvagem-1876"
PDF_FILENAME = "O Selvagem (Senado Federal).pdf"
PDF_SHA256 = "cbc10d51569170e6acbd6593ad24754957a819f5d84be2d8935155d357ded4ec"
INDEX_URL = "https://pt.wikisource.org/wiki/Galeria:O_Selvagem_(Senado_Federal).pdf"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:O_Selvagem_(Senado_Federal).pdf"

# Pinned PDF page numbers -> (book page number, pt.wikisource revid, quality level)
PAGES = {
    210: (164, 530551, 4),
    211: (165, 529598, 3),
    212: (166, 529617, 3),
    213: (167, 529620, 3),
    214: (168, 529622, 3),
    215: (169, 529654, 3),
    216: (170, 529684, 3),
    217: (171, 529682, 3),
    223: (177, 536505, 3),
    224: (178, 538815, 3),
    225: (179, 538836, 3),
    230: (184, 530354, 3),
}

FIELDS = {
    "stratum": STRATUM,
    "source": SOURCE,
    "collection": (
        "José Vieira Couto de Magalhães, O Selvagem (Rio de Janeiro: Typographia da Reforma, 1876), "
        "interlinear Nheengatu–Portuguese Amazonian legends"
    ),
    "language": "Nheengatu",
    "script": "Latn",
    "era": "19th century (1876)",
    "document_date": "1876",
    "document_type": "book",
    "publication_city": "Rio de Janeiro",
    "publication_country": "Brazil",
    "kind": "Interlinear bilingual printed book (Nheengatu with Portuguese word-for-word gloss)",
    "licence": (
        "Scan: public domain (1876 Brazil print, Biblioteca Digital do Senado Federal via Wikimedia Commons). "
        "Transcription: Portuguese Wikisource contributors (CC BY-SA 4.0)."
    ),
    "licence_permits_images": True,
    "publish_image": False,
    "source_filename": PDF_FILENAME,
    "source_pdf_sha256": PDF_SHA256,
    "item_url": INDEX_URL,
    "convention": (
        "Interlinear Nheengatu–Portuguese letterpress legend pages (PDF pp. 210–217, 223–225, 230; "
        "book pp. 164–171, 177–179, 184). Running headers and printed page numbers excluded; "
        "footnotes appended after body text in document order; each {{clear}}-delimited interlinear "
        "block serialized as the Nheengatu line followed by its Portuguese gloss line. "
        "{{cor}}/{{corr}}/{{sic}} keep the first (printed) argument; {{reconstruído}} unwraps its text; "
        "single unambiguous Cyrillic homoglyph pair (ха -> xa on PDF p. 223) normalized to Latin. NFC."
    ),
    "contamination": (
        "Public-domain 1876 print; scan hosted on Wikimedia Commons (Senado Federal PDF) and "
        "transcription proofread on pt.wikisource.org in 2025. Text-only BERT model "
        "dominguesm/canarim-bert-nheengatu mentions O Selvagem in its background notes; no OCR "
        "training dataset overlap identified. No CHURRO-DS overlap (L159-churro-audit.json)."
    ),
    "gt_origin": "external-human-unreviewed",
    "track": "breadth",
}


def _find_matching_brace(text: str, start: int) -> int:
    """Return index of matching `}}` for a `{{` starting at `start`."""
    depth = 0
    i = start
    n = len(text)
    while i < n - 1:
        pair = text[i : i + 2]
        if pair == "{{":
            depth += 1
            i += 2
            continue
        if pair == "}}":
            depth -= 1
            if depth == 0:
                return i
            i += 2
            continue
        i += 1
    raise ValueError(f"Unbalanced template brace starting at {start}: {text[start:start+60]!r}")


def _split_top_level_pipes(content: str) -> list[str]:
    """Split template inner content on `|` outside nested `{{...}}` and `<ref>...</ref>`."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    i = 0
    n = len(content)
    while i < n:
        if content[i : i + 5].lower() == "<ref>":
            end = content.lower().find("</ref>", i + 5)
            if end == -1:
                raise ValueError(f"Unclosed <ref> in template: {content[:80]!r}")
            buf.append(content[i : end + 6])
            i = end + 6
            continue
        if content[i : i + 2] == "{{":
            depth += 1
            buf.append("{{")
            i += 2
            continue
        if content[i : i + 2] == "}}":
            depth = max(0, depth - 1)
            buf.append("}}")
            i += 2
            continue
        if content[i] == "|" and depth == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(content[i])
        i += 1
    parts.append("".join(buf))
    return parts


def _clean_text(s: str, refs: list[str]) -> str:
    """Resolve inline templates, extract `<ref>` footnotes, fix Cyrillic homoglyph, NFC."""
    def _replace_ref(match: re.Match[str]) -> str:
        inner = match.group(1)
        inner = _resolve_inline_templates(inner, refs=None)
        inner = inner.replace("''", "").replace("<br>", " ").replace("<br/>", " ").replace("<br />", " ")
        inner = unicodedata.normalize("NFC", " ".join(inner.split()))
        if inner:
            refs.append(inner)
        return "(*)"

    s = re.sub(r"<ref>(.*?)</ref>", _replace_ref, s, flags=re.S | re.I)
    s = _resolve_inline_templates(s, refs=refs)
    s = s.replace("''", "")
    # Unambiguous Cyrillic homoglyphs in Latin Nheengatu word "xa" on PDF p. 223
    s = s.replace("\u0445", "x").replace("\u0430", "a")
    s = " ".join(s.split())
    return unicodedata.normalize("NFC", s)


def _resolve_inline_templates(s: str, refs: list[str] | None) -> str:
    """Recursively unwrap simple inline formatting/editorial templates."""
    out: list[str] = []
    i = 0
    n = len(s)
    while i < n:
        if s[i : i + 2] == "{{":
            end = _find_matching_brace(s, i)
            inner = s[i + 2 : end]
            parts = _split_top_level_pipes(inner)
            name = parts[0].strip().lower()
            if name in ("cor", "corr", "sic"):
                chosen = parts[1] if len(parts) > 1 else ""
                out.append(_resolve_inline_templates(chosen, refs=refs))
            elif name == "reconstruído":
                chosen = parts[1] if len(parts) > 1 else ""
                out.append(_resolve_inline_templates(chosen, refs=refs))
            elif name == "sc":
                chosen = parts[1] if len(parts) > 1 else ""
                out.append(_resolve_inline_templates(chosen, refs=refs))
            elif name == "clear":
                out.append("")
            else:
                raise ValueError(f"Unexpected inline template {{{{{name}}}}}: {s[i:end+2]!r}")
            i = end + 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def extract_page_truth(wikitext: str) -> str:
    """Convert a ProofreadPage wikitext page of *O Selvagem* into interlinear plain text."""
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S | re.I)
    refs: list[str] = []
    blocks: list[tuple[list[str], list[str]]] = []
    y_buf: list[str] = []
    p_buf: list[str] = []

    def flush() -> None:
        nonlocal y_buf, p_buf
        if y_buf or p_buf:
            blocks.append((y_buf, p_buf))
            y_buf = []
            p_buf = []

    i = 0
    n = len(body)
    while i < n:
        if body[i : i + 2] == "{{":
            end = _find_matching_brace(body, i)
            inner = body[i + 2 : end]
            parts = _split_top_level_pipes(inner)
            name = parts[0].strip().lower()
            if name == "til":
                # {{til|yrl|nheengatu|portuguese}}
                yrl_raw = parts[2] if len(parts) > 2 else ""
                pt_raw = parts[3] if len(parts) > 3 else ""
                yrl = _clean_text(yrl_raw, refs)
                pt = _clean_text(pt_raw, refs)
                if yrl:
                    y_buf.append(yrl)
                if pt:
                    p_buf.append(pt)
            elif name == "clear":
                flush()
            else:
                raise ValueError(f"Unexpected block template {{{{{name}}}}}: {body[i:end+2]!r}")
            i = end + 2
        else:
            i += 1
    flush()

    lines: list[str] = []
    for y_words, p_words in blocks:
        if y_words:
            lines.append(" ".join(y_words))
        if p_words:
            lines.append(" ".join(p_words))
        lines.append("")
    if refs:
        for rf in refs:
            lines.append(f"(*) {rf}")
    text = "\n".join(lines).strip()
    if "{{" in text or "}}" in text or "<ref" in text.lower():
        raise ValueError(f"Residual markup in extracted text: {text[:200]!r}")
    return unicodedata.normalize("NFC", text)


def stage(image_dir: Path, wikitext_dir: Path, output: Path, *, verify: bool = True) -> dict:
    staged = []
    for pdf_page, (book_page, revid, quality) in sorted(PAGES.items()):
        img_path = image_dir / f"p{pdf_page:03d}.png"
        wiki_path = wikitext_dir / f"p{pdf_page:03d}.wiki"
        data = img_path.read_bytes()
        truth = extract_page_truth(wiki_path.read_text(encoding="utf-8"))
        ref_url = f"https://pt.wikisource.org/wiki/Special:PermanentLink/{revid}"
        staged.append(
            E.StagedPage(
                f"p{pdf_page}",
                data,
                truth,
                {
                    "source_page": pdf_page,
                    "book_page": book_page,
                    "reference_url": ref_url,
                    "source_reference": f"Página:{PDF_FILENAME}/{pdf_page}@{revid}",
                    "proofread_quality": quality,
                    "image_url": COMMONS_URL,
                },
                suffix=".png",
            )
        )
    return E.stage_stratum(
        output,
        staged,
        fields=FIELDS,
        image_checks={"fmt": "PNG", "min_side": 900},
        verify=verify,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image_dir", type=Path)
    parser.add_argument("wikitext_dir", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--draft", action="store_true", help="Stage before registering the draw pin")
    args = parser.parse_args()
    res = stage(args.image_dir, args.wikitext_dir, args.output, verify=not args.draft)
    print(f"Staged {len(res)} pages to {args.output}" if isinstance(res, list) else f"Staged: {res}")


if __name__ == "__main__":
    main()
