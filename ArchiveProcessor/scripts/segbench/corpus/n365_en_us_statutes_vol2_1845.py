#!/usr/bin/env python3
"""Stage N365: United States Statutes at Large, Volume 2 (Little & Brown, 1845).

Closes Tier 1.a slot ``en-type-19c-legal-statutes`` (19c English & US legal
digests, parliamentary papers & marginal-glossed statutes, 1800–1910) with 12
clean single-column quarto pages with outer-margin statutory side-notes/glosses
spanning the 6th through 12th Congresses (1800–1812), printed in Boston by
Little & Brown (1845).

Sources:
- Images: Wikimedia Commons ``File:United_States_Statutes_at_Large_Volume_2.djvu``
  (867 pages, ~1600x2680 px native lossless DjVu extraction via ``ddjvu``).
  Public domain (U.S. Government work, 1845).
- Transcriptions: English Wikisource ``Index:United States Statutes at Large Volume 2.djvu``
  (``Progress=V``; all 12 selected pages proofread at ``pagequality level="3"``),
  CC BY-SA 4.0 / public domain text.

GT policy (Tier 2 reference, external-human-unreviewed):
- Running headers, page numbers, and printer signature lines excluded.
- Reading order: main statutory body text top-to-bottom (including chapter
  headers, section headings, inline fill-in-the-blank spaces collapsed to a
  single space, and ``{{SIC|printed|intended}}`` kept as printed verbatim),
  followed by outer-margin side-notes/glosses top-to-bottom, followed by any
  footnotes top-to-bottom.
- NFC normalized; zero residual MediaWiki markup.
- All 12 selected pages visually verified against the extracted DjVu PNGs;
  djvu=660 (p. 624, slight left-margin clip) was replaced with djvu=661 (p. 625,
  unclipped).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import subprocess
import unicodedata
from PIL import Image

STRATUM = "N365"
SOURCE = "en-us-statutes-vol2-1845"
DJVU_FILE = "United_States_Statutes_at_Large_Volume_2.djvu"
COMMONS_URL = f"https://commons.wikimedia.org/wiki/File:{DJVU_FILE}"
COMMONS_RAW_URL = f"https://upload.wikimedia.org/wikipedia/commons/f/f8/{DJVU_FILE}"
WIKISOURCE_INDEX = "https://en.wikisource.org/wiki/Index:United_States_Statutes_at_Large_Volume_2.djvu"
LICENCE = (
    "Images: Wikimedia Commons (File:United_States_Statutes_at_Large_Volume_2.djvu, "
    "Public Domain, Little & Brown 1845); Transcription: English Wikisource "
    "ProofreadPage level=3 (public domain legal text; page markup CC BY-SA 4.0)."
)

# (djvu_page, printed_page, year, congress, session, chapter, topic)
PAGES = [
    (105, 69, "1800", "6th", "I", "50", "Mississippi Territory general assembly organization (May 10, 1800)"),
    (180, 144, "1802", "7th", "I", "13", "Indian intercourse act jurisdiction and enforcement (Mar. 30, 1802)"),
    (236, 200, "1803", "7th", "II", "5", "Mississippi river vessel clearance form and consul certificates (Feb. 19, 1803)"),
    (300, 264, "1804", "8th", "I", "21", "Direct tax land sales and 1804 government appropriations (Mar. 3/14, 1804)"),
    (360, 324, "1805", "8th", "II", "26", "Orleans/Louisiana land titles with legal footnote (Mar. 2, 1805)"),
    (420, 384, "1806", "9th", "I", "33", "Militia detachment and 1806 government appropriations (Apr. 18, 1806)"),
    (480, 444, "1807", "9th", "II", "43–45", "Post roads, Bank of Detroit disapproval, Indiana compensation (Mar. 3, 1807)"),
    (510, 474, "1808", "10th", "I", "33", "Embargo Act coasting bonds and export penalties (Mar. 12, 1808)"),
    (545, 509, "1809", "10th", "II", "5", "Embargo enforcement seizure powers with legal footnote (Jan. 9, 1809)"),
    (600, 564, "1810", "11th", "II", "17", "Mississippi Territory courts and Third Census act (Mar. 2/26, 1810)"),
    (661, 625, "1811", "11th", "III", "16", "Bank of Washington charter with case-law footnote (Feb. 15, 1811)"),
    (795, 759, "1812", "12th", "I", "107", "DC debtors act and War of 1812 Letters of Marque & Prizes (June 24/26, 1812)"),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _find_matching_braces(s: str, start: int) -> int:
    """Given s[start:start+2] == '{{', return index immediately after matching '}}'."""
    depth = 0
    i = start
    while i < len(s) - 1:
        if s[i : i + 2] == "{{":
            depth += 1
            i += 2
        elif s[i : i + 2] == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                return i
        else:
            i += 1
    raise ValueError(f"Unmatched template starting at {start}: {s[start:start+80]!r}")


def _split_top_level_pipes(inner: str) -> list[str]:
    """Split template inner content on '|' not nested inside {{...}} or [[...]]."""
    parts: list[str] = []
    cur: list[str] = []
    d_curly = 0
    d_sq = 0
    i = 0
    while i < len(inner):
        if inner[i : i + 2] == "{{":
            d_curly += 1
            cur.append("{{")
            i += 2
        elif inner[i : i + 2] == "}}":
            d_curly = max(0, d_curly - 1)
            cur.append("}}")
            i += 2
        elif inner[i : i + 2] == "[[":
            d_sq += 1
            cur.append("[[")
            i += 2
        elif inner[i : i + 2] == "]]":
            d_sq = max(0, d_sq - 1)
            cur.append("]]")
            i += 2
        elif inner[i] == "|" and d_curly == 0 and d_sq == 0:
            parts.append("".join(cur))
            cur = []
            i += 1
        else:
            cur.append(inner[i])
            i += 1
    parts.append("".join(cur))
    return parts


def _parse_params(parts: list[str]) -> tuple[list[str], dict[str, str]]:
    pos: list[str] = []
    kw: dict[str, str] = {}
    for p in parts:
        # Only treat '=' as named param if left side is a simple identifier/phrase with no braces/brackets
        if "=" in p:
            k, v = p.split("=", 1)
            ks = k.strip()
            if re.fullmatch(r"[A-Za-z0-9_ -]+", ks):
                kw[ks] = v.strip()
                continue
        pos.append(p.strip())
    return pos, kw


def _expand_templates(
    text: str,
    sidenotes: list[str] | None = None,
    footnotes: list[str] | None = None,
) -> str:
    """Deterministically expand Wikisource templates in US Statutes at Large Vol. 2."""
    fn_labels = "abcdefghijklmnopqrstuvwxyz"
    out: list[str] = []
    i = 0
    while i < len(text):
        idx = text.find("{{", i)
        if idx == -1:
            out.append(text[i:])
            break
        out.append(text[i:idx])
        end = _find_matching_braces(text, idx)
        inner = text[idx + 2 : end - 2]
        parts = _split_top_level_pipes(inner)
        name = parts[0].strip()
        pos, kw = _parse_params(parts[1:])

        if name == "USStatSidenote2":
            # {{USStatSidenote2|R|content...}}
            raw_sn = pos[1] if len(pos) >= 2 else (pos[0] if pos else "")
            if sidenotes is not None:
                expanded = _clean_fragment(_expand_templates(raw_sn, None, None))
                if expanded:
                    sidenotes.append(expanded)
            # Do not emit sidenote inline in body
        elif name == "USStatLink":
            # {{USStatLink|vol|cong|sess|chap|display}}
            display = pos[4] if len(pos) >= 5 else (pos[-1] if pos else "")
            out.append(_expand_templates(display, sidenotes, footnotes))
        elif name == "USStatSec":
            sec_num = pos[0] if pos else kw.get("1", "")
            if sec_num == "1":
                out.append("SECTION 1")
            else:
                out.append(f"SEC. {sec_num}")
        elif name == "USStatChapHead":
            roman = kw.get("roman", "")
            title = _expand_templates(kw.get("title", ""), sidenotes, footnotes)
            date = kw.get("date", "")
            datenote = kw.get("datenote", "")
            footnote = kw.get("footnote", "")
            if sidenotes is not None and date:
                sidenotes.append(_clean_fragment(date))
            if sidenotes is not None and datenote:
                sidenotes.append(_clean_fragment(datenote))
            fn_marker = ""
            if footnotes is not None and footnote:
                lbl = fn_labels[len(footnotes)] if len(footnotes) < len(fn_labels) else str(len(footnotes) + 1)
                fn_exp = _clean_fragment(_expand_templates(footnote, None, None))
                if fn_exp:
                    footnotes.append(f"({lbl}) {fn_exp}")
                    fn_marker = f"({lbl})"
            out.append(f"\nCHAP. {roman}.—{title}{fn_marker}\n")
        elif name == "sc":
            val = pos[0] if pos else ""
            out.append(_expand_templates(val, sidenotes, footnotes).upper())
        elif name == "SIC":
            # Diplomatic: keep the printed text verbatim
            printed = pos[0] if pos else ""
            out.append(_expand_templates(printed, sidenotes, footnotes))
        elif name in ("rule", "nop", "sidenotes begin", "sidenotes end", "USStatHeader", "smallrefs"):
            pass
        elif name == "gap":
            out.append(" ")
        else:
            raise ValueError(f"Unhandled template: {{{{{name}}}}}")

        i = end
    return "".join(out)


def _strip_wikilinks(s: str) -> str:
    # [[target|display]] -> display; [[target]] -> target
    def _repl(m: re.Match[str]) -> str:
        inner = m.group(1)
        if "|" in inner:
            return inner.split("|", 1)[1]
        return inner

    return re.sub(r"\[\[([^\[\]]+)\]\]", _repl, s)


def _clean_fragment(s: str) -> str:
    s = html.unescape(s)
    s = s.replace("\xa0", " ")
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<section\b[^>]*/?>", "", s, flags=re.I)
    s = re.sub(r"<noinclude>.*?</noinclude>", "", s, flags=re.S | re.I)
    s = re.sub(r"</?includeonly>", "", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = _strip_wikilinks(s)
    # Strip wiki italics/bold markup
    s = s.replace("'''", "").replace("''", "")
    # Normalize Roman numeral I from Unicode U+2160 if present in 'Statute Ⅰ.'
    s = s.replace("\u2160", "I").replace("\u2161", "II").replace("\u2162", "III")
    # Collapse whitespace
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return unicodedata.normalize("NFC", s.strip())


def extract_wikisource_page(wikitext: str) -> tuple[str, int, int]:
    """Return (gt_text, sidenote_count, footnote_count)."""
    # Remove <noinclude>...</noinclude> header/footer wrappers
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S | re.I)
    body = re.sub(r"<section\b[^>]*/?>", "", body, flags=re.I)

    # Extract footnotes (<ref>...</ref>) and replace with '(a)' style marker matching printed page
    footnotes: list[str] = []
    fn_labels = "abcdefghijklmnopqrstuvwxyz"

    def _repl_ref(m: re.Match[str]) -> str:
        inner = m.group(1)
        idx = len(footnotes)
        lbl = fn_labels[idx] if idx < len(fn_labels) else str(idx + 1)
        expanded = _expand_templates(inner, None)
        footnotes.append(f"({lbl}) {_clean_fragment(expanded)}")
        return f"({lbl})"

    body = re.sub(r"<ref\b[^>]*>(.*?)</ref>", _repl_ref, body, flags=re.S | re.I)

    # Expand templates and collect marginal side-notes & chapter footnotes in top-to-bottom order
    sidenotes: list[str] = []
    expanded_body = _expand_templates(body, sidenotes, footnotes)
    body_text = _clean_fragment(expanded_body)

    sections = [body_text]
    if sidenotes:
        sections.append("\n".join(sidenotes))
    if footnotes:
        sections.append("\n".join(footnotes))

    full_text = "\n\n".join(s for s in sections if s).strip() + "\n"

    # Guard against residual wiki markup
    for bad in ("{{", "}}", "[[", "]]", "<ref", "<section", "<noinclude", "&nbsp;"):
        if bad in full_text:
            raise ValueError(f"Residual markup {bad!r} in extracted text:\n{full_text[:500]}")

    return unicodedata.normalize("NFC", full_text), len(sidenotes), len(footnotes)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        required=True,
        help="Directory holding United_States_Statutes_at_Large_Volume_2.djvu and wikitext/",
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        required=True,
        help="Output staging directory (e.g. stage-N365)",
    )
    args = ap.parse_args()

    djvu_path = args.cache / DJVU_FILE
    if not djvu_path.is_file():
        raise FileNotFoundError(f"Missing {djvu_path}")
    wiki_dir = args.cache / "wikitext"
    if not wiki_dir.is_dir():
        raise FileNotFoundError(f"Missing {wiki_dir}")

    all_pages_json = json.loads((wiki_dir / "all_pages.json").read_text(encoding="utf-8"))
    rev_by_djvu: dict[int, tuple[int, str]] = {}
    for p in all_pages_json["query"]["pages"].values():
        num = int(p["title"].rsplit("/", 1)[1])
        rev = p["revisions"][0]
        rev_by_djvu[num] = (rev["revid"], rev["timestamp"])
    # Include replacement djvu 661 if present
    rev_by_djvu.setdefault(661, (14109995, "2024-04-21T13:41:15Z"))

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for djvu_pg, printed_pg, year, cong, sess, chap, topic in PAGES:
        wiki_path = wiki_dir / f"djvu_{djvu_pg:03d}.wiki"
        if not wiki_path.is_file():
            raise FileNotFoundError(f"Missing {wiki_path}")
        wikitext = wiki_path.read_text(encoding="utf-8")
        gt_text, n_sn, n_fn = extract_wikisource_page(wikitext)

        page_id = f"p{printed_pg:03d}_d{djvu_pg:03d}"
        img_name = f"{SOURCE}__{page_id}.png"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        # Reuse pre-extracted PNG if present in cache/pages, else extract via ddjvu
        cached_png = args.cache / "pages" / f"djvu_{djvu_pg:03d}.png"
        if cached_png.is_file():
            with Image.open(cached_png) as im:
                rgb = im.convert("RGB")
                rgb.save(img_out, format="PNG", optimize=True)
                width, height = rgb.size
        else:
            ppm = pages_dir / f".tmp_{djvu_pg:03d}.ppm"
            subprocess.run(
                ["ddjvu", "-format=ppm", f"-page={djvu_pg}", str(djvu_path), str(ppm)],
                check=True,
            )
            with Image.open(ppm) as im:
                rgb = im.convert("RGB")
                rgb.save(img_out, format="PNG", optimize=True)
                width, height = rgb.size
            ppm.unlink(missing_ok=True)

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text)
        lines = len(gt_text.splitlines())
        total_chars += chars
        revid, revts = rev_by_djvu[djvu_pg]

        item_url = f"https://en.wikisource.org/wiki/Page:United_States_Statutes_at_Large_Volume_2.djvu/{djvu_pg}"
        ref_url = f"https://en.wikisource.org/w/index.php?title=Page:United_States_Statutes_at_Large_Volume_2.djvu/{djvu_pg}&oldid={revid}"

        rows.append(
            {
                "collection": (
                    "United States Statutes at Large, Volume 2 (Boston: Little & Brown, 1845; "
                    "6th–12th Congresses, 1800–1812). Images via Wikimedia Commons DjVu; "
                    "proofread level=3 transcriptions via English Wikisource."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Printed 19c US legal statute with outer-margin glosses/side-notes and occasional "
                    "footnotes. Running header, page number, and printer signature line omitted. "
                    "Reading order: main statutory body text top-to-bottom (preserving original "
                    "spelling, capitalization, punctuation, and printed SIC forms verbatim; fill-in-the-blank "
                    "form gaps collapsed to single spaces), followed by outer-margin side-notes top-to-bottom, "
                    "followed by footnotes top-to-bottom. NFC normalized."
                ),
                "doc_type": "print",
                "document_date": year,
                "edition_url": WIKISOURCE_INDEX,
                "era": f"19c US legal statutes with marginal glosses ({year}, {cong} Cong. Sess. {sess} Ch. {chap})",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": f"{COMMONS_RAW_URL}#page={djvu_pg}",
                "item_url": item_url,
                "kind": f"19c US legal statute with marginal side-notes — Vol. 2, p. {printed_pg} ({topic})",
                "language": "English",
                "licence": LICENCE,
                "licence_permits_images": True,
                "page_id": page_id,
                "publication_city": "Boston",
                "publication_country": "United States",
                "publish_image": False,
                "reference_url": ref_url,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"p. {printed_pg} (DjVu p. {djvu_pg}, Wikisource rev {revid} {revts[:10]})",
                "source_work": (
                    "The Public Statutes at Large of the United States of America, Vol. II "
                    "(Boston: Charles C. Little and James Brown, 1845; 6th–12th Congresses, 1800–1813)"
                ),
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": lines,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(
            f"STAGED {page_id:10s} | {width}x{height} | {chars:4d} chars | "
            f"sn={n_sn:2d} fn={n_fn} | {year} {cong} Cong Ch.{chap}"
        )

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
