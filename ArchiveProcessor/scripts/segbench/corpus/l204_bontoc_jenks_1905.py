#!/usr/bin/env python3
"""Build L204: Bontoc Igorot (ISO 639-3: bnc / Central Bontok), Jenks (1905), Manila.

Source:
  Albert Ernest Jenks,
  *The Bontoc Igorot* (Department of the Interior, Ethnological Survey
  Publications, Vol. I), Manila: Bureau of Public Printing, 1905.
  - Public-domain page scans (Internet Archive, University of Michigan,
    non-Google; BookReader full-resolution 5104x6600 grayscale leaves):
      https://archive.org/details/atf7589.0001.001.umich.edu
      Leaves 389–400 (printed pp. 236–247), SHA-256 pinned per leaf below.
  - Human-transcribed starting text (Tier 2 external-human-unreviewed):
      https://www.gutenberg.org/cache/epub/3308/pg3308-images.html
      (Project Gutenberg eBook #3308; SHA-256:
       4e8d0514f220019b63111e6ecde9609c8466ac43df4c7185600dc0e257bb3f5f.)

Pages kept:
  12 consecutive crisp ruled bilingual table pages (English | Bontoc Igorot)
  from the Bontoc Vocabulary chapter: printed pp. 236–247 (IA leaves 389–400),
  covering Human Body (cont.), Bodily Conditions, Consanguineal and Social
  Relationships, Clothing/Dress/Adornment, Foods and Beverages, Weapons/Utensils,
  Home and Field, Animals, Vegetal Life, Verbs, Adjectives, Adverbs, Cardinal
  Numerals (1–13,000), and Ordinal Numerals (First–Eleventh) with footnotes.

Diplomatic reconciliation against the 1905 UMich page scans:
  - Omits running page headers (e.g. '236  THE BONTOC IGOROT  [ETH. SURV. 1',
    'JENKS]  BONTOC VOCABULARY  237') and the printer's signature mark
    ('15223—16' on p. 241).
  - Keeps section headings, column headers, and subheadings as printed.
  - Separates printed p. 246 (VERBS, ADJECTIVES, ADVERBS) and p. 247 (CARDINAL
    NUMERALS, ORDINAL NUMERALS²) where PG #3308 omits the Page 247 marker.
  - Restores missing hyphen on p. 247 entry 13,000: 'li′fo' -> 'li′-fo',
    restores missing prime on p. 247 entry 11,000: 'i-sang' -> 'i-sang′', and
    restores original page footnote numbers 1 and 2 (PG renumbered to 9 and 10
    at the end of the e-book).
  - Preserves all printed phonetic diacritics (â, æ, ñ, û, ü, Ĕ, ĕ, Ĭ, ĭ, ū, ŭ,
    ′) in NFC UTF-8.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from html import unescape
from pathlib import Path
from typing import Any

from PIL import Image

STRATUM = "L204"
SOURCE = "bontoc-jenks-1905"
HTML_NAME = "pg3308-images.html"
HTML_SHA256 = "4e8d0514f220019b63111e6ecde9609c8466ac43df4c7185600dc0e257bb3f5f"
IA_URL = "https://archive.org/details/atf7589.0001.001.umich.edu"
PG_URL = "https://www.gutenberg.org/ebooks/3308"
REF_URL = "https://www.gutenberg.org/cache/epub/3308/pg3308-images.html"

TARGET_WIDTH = 1200

# (printed_page, ia_leaf, download_filename, sha256)
LEAVES: list[tuple[int, int, str, str]] = [
    (236, 389, "p235_leaf389.jpg", "7b76981e9a8fea3318b832e4c3c0927e064e6b6b86c7894034b1ea67476d068e"),
    (237, 390, "p236_leaf390.jpg", "e10a5576afa4c456d1e6d799923df336c0a4b2e20b9aa18888cecebd7f41ac40"),
    (238, 391, "p237_leaf391.jpg", "04ae356850617c5cb70e6d37c14570c5f99eb6f723daf2ee21f661d76442fa20"),
    (239, 392, "p238_leaf392.jpg", "48a18623f8becd0a02e2dfd056e0a287b16ee5f6716cd2a1c8f7d937ae8dbd80"),
    (240, 393, "p239_leaf393.jpg", "b538fb7d659fc355e99549ee18cb11b0c30eecd69b66d9ed273d1f9c1b412bf2"),
    (241, 394, "p240_leaf394.jpg", "645cb48c9862e09f5bffc2e4310f3f8b6ed39323d88f9db84af0c7d1dc3b2e18"),
    (242, 395, "p241_leaf395.jpg", "c96668d9de422ca902acfb01a3856f8a4aa8af501fb1110c73a0d5dae5de2d2f"),
    (243, 396, "p242_leaf396.jpg", "c69db8e13476d57931c51a046f0359ff9da7270a91de6226a653c36c646dbdc3"),
    (244, 397, "p243_leaf397.jpg", "92439b0523a417ae2825fb18ea0850da1d93e23a9e22117e82aebe34817ac359"),
    (245, 398, "p244_leaf398.jpg", "cbdb57b2d36b72cd658cfa677761241ad3953e803620074ab6957118b8159624"),
    (246, 399, "p245_leaf399.jpg", "d06ef9bf33095ec89452575ce8bbb59aae5044d999d87620b77cd2775480da8c"),
    (247, 400, "p246_leaf400.jpg", "215663aa624a52581f8383c5101639cfac3fcf07ac0ea8cf6a334a9f593d40b7"),
]

# Visually verified printed section banners at top of each page.
TOP_BANNERS: dict[int, list[str]] = {
    236: ["English, with Bontoc equivalent—Continued", "HUMAN BODY—Continued", "English | Bontoc Igorot"],
    237: ["English, with Bontoc equivalent—Continued", "HUMAN BODY—Continued", "English | Bontoc Igorot"],
    238: ["English, with Bontoc equivalent—Continued", "BODILY CONDITIONS—Continued", "English | Bontoc Igorot"],
    239: ["English, with Bontoc equivalent—Continued", "CLOTHING, DRESS, AND ADORNMENT—Continued", "English | Bontoc Igorot"],
    240: ["English, with Bontoc equivalent—Continued"],
    241: ["English, with Bontoc equivalent—Continued", "WEAPONS, UTENSILS, ETC.—Continued", "English | Bontoc Igorot"],
    242: ["English, with Bontoc equivalent—Continued"],
    243: ["English, with Bontoc equivalent—Continued", "ANIMALS—Continued", "English | Bontoc Igorot"],
    244: ["English, with Bontoc equivalent—Continued", "ANIMALS—Continued", "English | Bontoc Igorot"],
    245: ["English, with Bontoc equivalent—Continued", "VEGETAL LIFE—Continued", "English | Bontoc Igorot"],
    246: ["English, with Bontoc equivalent—Continued"],
    247: ["Cardinal, ordinal, and distributive numerals"],
}

# For pages where PG starts directly with a table heading, insert the printed column header.
INSERT_COL_HEADER_AFTER_HEADINGS: set[str] = {
    "FOODS AND BEVERAGES",
    "HOME AND FIELD",
    "VERBS",
    "ORDINAL NUMERALS²",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_html(s: str) -> str:
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def parse_pg_pages(html_text: str) -> dict[int, list[tuple[str, Any]]]:
    p235 = html_text.find("Page 235</span>")
    p248 = html_text.find("Page 248</span>", p235)
    if p235 < 0 or p248 < 0:
        raise ValueError("Could not locate Page 235..248 bounds in pg3308-images.html")
    # Include the closing </tr> of the Eleventh row (which contains the Page 248 marker).
    p248_end = html_text.find("</tr>", p248)
    if p248_end >= 0:
        p248 = p248_end + len("</tr>")
    sub = html_text[p235:p248]
    sub_m = re.sub(
        r'<span class="pageno"><a[^>]*></a>Page\s+(\d+)</span>',
        r"[[PAGE:\1]]",
        sub,
    )

    cur_p = 235
    pages: dict[int, list[tuple[str, Any]]] = {}
    for m in re.finditer(
        r"\[\[PAGE:(\d+)\]\]|<h[2-4][^>]*>(.*?)</h[2-4]>|<tr[^>]*>(.*?)</tr>",
        sub_m,
        re.S,
    ):
        pnum, hdg, row = m.groups()
        if pnum:
            cur_p = int(pnum)
            pages.setdefault(cur_p, [])
        elif hdg:
            t = clean_html(hdg)
            if t:
                pages.setdefault(cur_p, []).append(("H", t))
        elif row:
            pm = re.search(r"\[\[PAGE:(\d+)\]\]", row)
            cells = [
                clean_html(re.sub(r"\[\[PAGE:\d+\]\]", "", c))
                for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)
            ]
            if cells:
                pages.setdefault(cur_p, []).append(("R", cells))
            if pm:
                cur_p = int(pm.group(1))
                pages.setdefault(cur_p, [])

    # Split printed p. 246 and p. 247 (PG #3308 omits the Page 247 marker).
    items_246_247 = pages.pop(246)
    split_idx = None
    for i, (kind, val) in enumerate(items_246_247):
        if kind == "H" and val.lower().startswith("cardinal numerals"):
            split_idx = i
            break
    if split_idx is None:
        raise ValueError("Could not locate 'Cardinal Numerals' heading to split p. 246 / p. 247")
    pages[246] = items_246_247[:split_idx]
    pages[247] = items_246_247[split_idx:]
    return pages


def render_page_text(pnum: int, items: list[tuple[str, Any]]) -> str:
    lines: list[str] = list(TOP_BANNERS[pnum])
    for kind, val in items:
        if kind == "H":
            h = val.upper()
            # Restore printed footnote superscript on ORDINAL NUMERALS (p. 247).
            if h.startswith("ORDINAL NUMERALS"):
                h = "ORDINAL NUMERALS²"
            lines.append(h)
            if h in INSERT_COL_HEADER_AFTER_HEADINGS:
                lines.append("English | Bontoc Igorot")
        elif kind == "R":
            cells = list(val)
            # Clean PG renumbered footnote markers and typos on p. 247.
            if pnum == 247:
                if cells and cells[0] == "913,000":
                    cells[0] = "¹ 13,000"
                if len(cells) >= 2 and "li′fo" in cells[1]:
                    cells[1] = cells[1].replace("li′fo", "li′-fo")
                if len(cells) >= 2 and "i-sang ay li′-fo" in cells[1]:
                    cells[1] = cells[1].replace("i-sang ay li′-fo", "i-sang′ ay li′-fo")
            if len(cells) == 2:
                lines.append(f"{cells[0]} | {cells[1]}")
            else:
                lines.append(" | ".join(cells))

    if pnum == 247:
        lines.append("¹ It is probable they seldom count as high as 13,000.")
        lines.append(
            "² These people say they have no separate adverbs denoting repetition of "
            "action—as, once, twice, thrice, four times, ten times, etc. They use "
            "the ordinal numerals for this purpose also."
        )

    text = "\n".join(lines).strip() + "\n"
    return unicodedata.normalize("NFC", text)


def build(src_dir: Path, out_dir: Path) -> None:
    html_path = src_dir / HTML_NAME
    got_html = sha256_file(html_path)
    if got_html != HTML_SHA256:
        raise ValueError(f"HTML SHA-256 mismatch: expected {HTML_SHA256}, got {got_html}")

    img_dir = src_dir / "pages"
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    pg_pages = parse_pg_pages(html_path.read_text(encoding="utf-8", errors="replace"))

    selected_entries: list[dict[str, Any]] = []
    for pnum, leaf, fname, expected_sha in LEAVES:
        src_img = img_dir / fname
        got_sha = sha256_file(src_img)
        if got_sha != expected_sha:
            raise ValueError(f"Leaf {leaf} ({fname}) SHA-256 mismatch: expected {expected_sha}, got {got_sha}")

        # Downscale cleanly to TARGET_WIDTH RGB PNG (crisp for diacritics, compact mirror size).
        out_png = pages_dir / f"{SOURCE}__p{pnum}.png"
        with Image.open(src_img) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            new_h = round(h * (TARGET_WIDTH / w))
            resized = rgb.resize((TARGET_WIDTH, new_h), Image.Resampling.LANCZOS)
            resized.save(out_png, format="PNG", optimize=True)

        out_txt = pages_dir / f"{SOURCE}__p{pnum}.txt"
        text = render_page_text(pnum, pg_pages[pnum])
        out_txt.write_text(text, encoding="utf-8")

        selected_entries.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "printed_page": pnum,
                "ia_leaf": leaf,
                "source_image_sha256": expected_sha,
                "image": out_png.name,
                "text": out_txt.name,
                "width": TARGET_WIDTH,
                "height": new_h,
                "chars": len(text),
                "lines": len(text.splitlines()),
                "image_sha256": sha256_file(out_png),
                "text_sha256": sha256_file(out_txt),
            }
        )

    selection = {
        "stratum": STRATUM,
        "source": SOURCE,
        "language": "Bontoc Igorot (Central Bontok) / English",
        "iso639_3": "bnc",
        "glottolog": "bont1247",
        "script": "Latn",
        "region": "Southeast Asia",
        "country": "Philippines",
        "date": "1905",
        "author": "Albert Ernest Jenks",
        "title": "The Bontoc Igorot",
        "publisher": "Manila: Bureau of Public Printing",
        "ia_url": IA_URL,
        "pg_url": PG_URL,
        "reference_url": REF_URL,
        "reference_html_sha256": HTML_SHA256,
        "gt_tier": "external-human-unreviewed",
        "publish_image": False,
        "pages": selected_entries,
    }
    (out_dir / "selection.json").write_text(
        json.dumps(selection, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    total_chars = sum(e["chars"] for e in selected_entries)
    total_lines = sum(e["lines"] for e in selected_entries)
    print(f"Built {STRATUM} ({SOURCE}): {len(selected_entries)} pages, {total_chars} chars, {total_lines} lines -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, required=True, help="Directory with pg3308-images.html and pages/")
    ap.add_argument("--out", type=Path, required=True, help="Output stage directory")
    args = ap.parse_args()
    build(args.src, args.out)


if __name__ == "__main__":
    main()
