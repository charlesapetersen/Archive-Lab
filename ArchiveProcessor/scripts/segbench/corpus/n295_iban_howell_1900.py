#!/usr/bin/env python3
"""Deterministic builder for N295 — Sea Dayak (Iban) Dictionary (Howell & Bailey 1900, Singapore).

Slices 12 consecutive, two-column dictionary pages (printed pp. 1–12,
IA PDF pp. 18–29 / Wikimedia Commons & Wikisource PDF pp. 13–24, letters A–BALUT) from:
  - Public-domain scan: Internet Archive `aseadyakdiction00bailgoog`
    (Google Books PDF, SHA-256 3ce10d6cda35b11edfd1aba50f5e92f1a20a19b77bf604c04edf8e82089509aa;
     rendered at 160 DPI via `pdftoppm -png -r 160` -> 907x1423 RGB PNG)
  - Human-proofread transcription: English Wikisource
    `Index:A SEA Dyak Dictionary in alphabetical parts, with examples and quotations shewing the use and meaning of words.pdf`
    (quality level 3, proofread by Cerevisae; IA_PDF = printed + 17 = WS_PDF + 5)

Ground-truth convention per page:
  - Two-column dictionary reading order: left column top-to-bottom, then right
    column top-to-bottom. Running headers (`ADAI. —2— AJEH.`, etc.) and
    decorative rules are excluded.
  - Opening page (printed p. 1 / WS p. 13 / IA p. 18) includes the title
    `SEA DYAK DICTIONARY.` and section heading `A` / `ABA.` above the two columns.
  - Soft hyphens (`\\u00ad`) inserted by Wikisource for line-break hyphenation
    are removed so words match logical reading forms.
  - NFC normalized with trailing newline.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/iban-howell-1900"
WS_RAW_PATH = SCRATCH / "wikisource_raw.json"
SCANS_DIR = SCRATCH / "scans"
PACK_DIR = SCRATCH / "pack" / "N295"
WS_OFFSET = 12  # ws_pdf_page = printed_page + 12
IA_OFFSET = 17  # ia_pdf_page = printed_page + 17

# 12 consecutive proofread (level 3) two-column Sea Dayak (Iban) dictionary pages
# Printed pp. 1–12 == WS pp. 13–24 == IA pp. 18–29
PRINTED_PAGES: list[int] = list(range(1, 13))

# Verified visual Check 1 typo fixes against the 1900 Singapore letterpress scans
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    2: [
        ("lya ngadai ka", "Iya ngadai ka"),
        ("lya ngadar ka", "Iya ngadar ka"),
        ("lya ngadi ka aku", "Iya ngadi ka aku"),
    ],
    5: [
        ("Andaa , always lucky.", "Andaa, always lucky."),
    ],
    7: [
        ("lya ngansak bekerja", "Iya ngansak bekerja"),
        ("Kayu tu brat bendar, antu olih ai.", "Kayu tu brat bendar antu olih ai."),
        ("Put it. on your knees in case you", "Put it on your knees in case you"),
    ],
    12: [
        ("to wrap up. entangle.", "to wrap up, entangle."),
        ("Balut anak iya panjai bendar.", "Balut anak iya panjai bendar,"),
    ],
}


def unwrap_template(s: str, name: str, arg_index: int = 0) -> str:
    """Unwrap simple {{name|arg0|arg1|...}} templates respecting brace nesting."""
    token = "{{" + name + "|"
    while token in s:
        idx = s.index(token)
        depth = 0
        pos = idx
        end_pos = -1
        parts: list[str] = []
        part_start = idx + len(token)
        while pos < len(s) - 1:
            two = s[pos : pos + 2]
            ch = s[pos]
            if two == "{{":
                depth += 1
                pos += 2
            elif two == "}}":
                depth -= 1
                if depth == 0:
                    parts.append(s[part_start:pos])
                    end_pos = pos + 2
                    break
                pos += 2
            elif ch == "|" and depth == 1 and pos >= idx + len(token):
                parts.append(s[part_start:pos])
                part_start = pos + 1
                pos += 1
            else:
                pos += 1
        if end_pos == -1:
            break
        replacement = parts[arg_index] if arg_index < len(parts) else parts[0]
        s = s[:idx] + replacement + s[end_pos:]
    return s


def clean_wikitext(wt: str, printed_p: int) -> str:
    # Remove ProofreadPage header/footer metadata (<noinclude>...)
    s = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    # Remove <section .../> markers (e.g. letter A/B boundary on p. 10)
    s = re.sub(r"</?section[^>]*>", "", s)
    # Remove soft hyphens (U+00AD) used for Wikisource line-wrap hyphenation
    s = s.replace("\u00ad", "")
    # Apply visually verified Check 1 typo fixes BEFORE stripping wikitext quotes
    for old, new in CHECK1_FIXES.get(printed_p, []):
        if old in s:
            s = s.replace(old, new)
    # Strip horizontal rules and {{nop}}
    s = re.sub(r"\{\{(?:rule|nop)(?:\|[^{}]*)?\}\}", "", s)
    # Unwrap internal wikilinks [[target|display]] -> display BEFORE template unwrapping
    # so inner '|' inside [[...]] never splits an enclosing template like {{sc|...}}.
    s = re.sub(r"\[\[[^\[\]|]+\|([^\[\]]+)\]\]", lambda m: m.group(1).strip(), s)
    s = re.sub(r"\[\[([^\[\]]+)\]\]", lambda m: m.group(1).strip(), s)
    # Strip {{Anchor+|id|display}} -> display (arg index 1)
    s = unwrap_template(s, "Anchor+", arg_index=1)
    # Unwrap block/centering/smallcaps/fs templates -> arg 0
    for tmpl in ("xxx-larger block", "xx-larger block", "x-larger block", "c", "sc", "fs70"):
        s = unwrap_template(s, tmpl, arg_index=0)
    # {{abbr|short|long}} -> short (arg 0)
    s = unwrap_template(s, "abbr", arg_index=0)
    # {{sfrac|num|den}} -> num/den
    s = re.sub(r"\{\{sfrac\|([^{}|]+)\|([^{}|]+)\}\}", r"\1/\2", s)
    # Strip MediaWiki bold/italic apostrophes
    s = s.replace("'''", "").replace("''", "")
    # Strip HTML comments if any
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)

    # Collapse whitespace per line, drop blank lines
    lines = []
    for line in s.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)
    text = unicodedata.normalize("NFC", "\n".join(lines))

    # Sanity check: no residual MediaWiki/HTML markers
    for bad in ("{{", "}}", "{|", "|}", "<noinclude", "<section", "<ref", "[[", "]]", "\u00ad"):
        if bad in text:
            raise AssertionError(f"printed p.{printed_p}: residual markup {bad!r} in cleaned text")

    return text + "\n"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    raw = json.loads(WS_RAW_PATH.read_text(encoding="utf-8"))
    pages_by_ws: dict[int, dict] = {}
    for p in raw["query"]["pages"].values():
        ws_num = int(p["title"].rsplit("/", 1)[1])
        pages_by_ws[ws_num] = p

    total_chars = 0
    pairs = []
    for printed_p in PRINTED_PAGES:
        ws_p = printed_p + WS_OFFSET
        ia_p = printed_p + IA_OFFSET
        p = pages_by_ws[ws_p]
        rev = p["revisions"][0]
        wt = rev["slots"]["main"]["*"]
        m_q = re.search(r'quality\s+level="(\d)"', wt)
        quality = int(m_q.group(1)) if m_q else -1
        assert quality in (3, 4), f"ws p{ws_p:03d}: unexpected quality {quality}"

        txt = clean_wikitext(wt, printed_p)
        src_png = SCANS_DIR / f"raw-{ia_p:03d}.png"
        dst_name = f"p{printed_p:03d}.png"
        dst_png = PACK_DIR / dst_name
        dst_png.write_bytes(src_png.read_bytes())
        im = Image.open(dst_png)
        w, h = im.size

        txt_name = f"p{printed_p:03d}.txt"
        txt_path = PACK_DIR / txt_name
        txt_path.write_text(txt, encoding="utf-8")
        n_chars = len(txt.rstrip("\n"))
        total_chars += n_chars

        pairs.append(
            {
                "id": f"p{printed_p:03d}",
                "printed_page": printed_p,
                "ws_page": ws_p,
                "ia_page": ia_p,
                "width": w,
                "height": h,
                "image": dst_name,
                "image_sha256": sha256_file(dst_png),
                "text": txt_name,
                "text_sha256": sha256_file(txt_path),
                "chars": n_chars,
                "source_scan_url": f"https://archive.org/download/aseadyakdiction00bailgoog/aseadyakdiction00bailgoog.pdf#page={ia_p}",
                "source_commons_pdf": "https://commons.wikimedia.org/wiki/File:A_SEA_Dyak_Dictionary_in_alphabetical_parts,_with_examples_and_quotations_shewing_the_use_and_meaning_of_words.pdf",
                "source_gt_url": f"https://en.wikisource.org/wiki/Page:A_SEA_Dyak_Dictionary_in_alphabetical_parts,_with_examples_and_quotations_shewing_the_use_and_meaning_of_words.pdf/{ws_p}",
                "source_gt_revid": rev["revid"],
                "source_gt_user": rev.get("user", ""),
                "source_gt_quality": quality,
            }
        )
        print(f"p{printed_p:03d} (ws={ws_p:02d}, ia={ia_p:02d}): {n_chars:4d} chars, {w}x{h}, rev={rev['revid']}")

    pairs_path = PACK_DIR / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in pairs) + "\n",
        encoding="utf-8",
    )
    print(f"\nBuilt {len(pairs)} pages in {PACK_DIR}")
    print(f"Total chars: {total_chars} (mean {total_chars / len(pairs):.1f}/page)")


if __name__ == "__main__":
    main()
