#!/usr/bin/env python3
"""Stage clean single-folio NGMPP microfilm pages from Documenta Nepalica E_2730_0028.

Source:
  Bajracharya, Manik, Pabitra Bajracharya, and Rajan Khatiwoda (eds.); Axel Michaels (trans.),
  "A copy of a report of the Sino-Nepalese war of 1792 (VS 1850)" (NGMPP E 2730/28),
  Documenta Nepalica edition 18746 (Wayback snapshot 2024-11-21 while live host is in 503).
  Text licence: CC BY-SA 4.0 International.
  Facsimile rights: National Archives, Government of Nepal (publish_image: false).

Crops each selected 2-page microfilm spread into its single folio side (eliminating the
wide microfilm border and keeping a small margin around the spine gutter so no ink is clipped),
cleans HTML markup deterministically into original-script NFC Devanagari, filters to folio
sides with zero ``[...]`` lacunae and at most ``--max-unclear`` (default 3) ``[?]`` single-glyph
marks, and writes ``source-pairs.jsonl`` + ``pages/`` ready for ``freeze_stratum.py``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory

from bs4 import BeautifulSoup
from PIL import Image

DEFAULT_CACHE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/nepalica-e2730-0028"
DEFAULT_STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/nepalica-e2730-0028-scratch"
DEFAULT_STRATUM = "N129"
SOURCE_ID = "nepalica-e2730-0028"
EDITION_URL = "https://nepalica.hadw-bw.de/nepal/editions/show/18746"
WAYBACK_URL = "https://web.archive.org/web/20241121041834/https://nepalica.hadw-bw.de/nepal/editions/show/18746"
SCANS_BASE_URL = "https://abhilekha.adw.uni-heidelberg.de/nepalwww/scans.alle/E_2730/"

# Verified mapping from microfilm spread PNG to (left_folio, right_folio).
# E_2730_0483 is cover 1r; E_2730_0484 left side is blank 1v.
SPREAD_FOLIOS: dict[str, tuple[str | None, str | None]] = {
    "E_2730_0484.png": (None, "2r"),
    "E_2730_0485.png": ("2v", "3r"),
    "E_2730_0486.png": ("3v", "4r"),
    "E_2730_0487.png": ("4v", "5r"),
    "E_2730_0488.png": ("5v", "6r"),
    "E_2730_0489.png": ("6v", "7r"),
    "E_2730_0490.png": ("7v", "8r"),
    "E_2730_0491.png": ("8v", "9r"),
    "E_2730_0492.png": ("9v", "10r"),
    "E_2730_0493.png": ("10v", "11r"),
    "E_2730_0494.png": ("11v", "12r"),
    "E_2730_0495.png": ("12v", "13r"),
    "E_2730_0496.png": ("13v", "14r"),
}

FOLIO_TO_SCAN: dict[str, tuple[str, str]] = {}
for _fname, (_left, _right) in SPREAD_FOLIOS.items():
    if _left is not None:
        FOLIO_TO_SCAN[_left] = (_fname, "left")
    if _right is not None:
        FOLIO_TO_SCAN[_right] = (_fname, "right")

DEVANAGARI_RE = re.compile(r"[\u0900-\u097f]")
DIVIDER_RE = re.compile(r"^[¯\s]+$")
SUPPLIED_BRACKET_RE = re.compile(r"[⟪⟫]")
FOLIO_MARKER_RE = re.compile(r"\[(\d+[rv])\]")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def detect_gutter_and_crop(img: Image.Image, side: str) -> tuple[int, int, int, int]:
    """Return a generous crop box ``(x0, y0, x1, y1)`` for the left or right folio side.

    The NGMPP microfilm frames are 1000x~731 px with a wide pure-white outer border,
    a thin black frame line near x=10..975, y=55..695, and the bound booklet spread
    centered around x~500, y~100..650. Using a fixed generous window inside the frame
    border avoids clipping any marginal Devanagari line while removing the outer border
    and the bottom watermark strip (y > 700).
    """
    w, h = img.size
    if side == "left":
        return (int(w * 0.08), int(h * 0.13), int(w * 0.515), int(h * 0.90))
    if side == "right":
        return (int(w * 0.485), int(h * 0.13), int(w * 0.92), int(h * 0.90))
    raise ValueError(f"unexpected side: {side}")


def extract_folio_segments(html_bytes: bytes) -> dict[str, dict]:
    """Parse Documenta Nepalica edition HTML into cleaned per-folio metadata dicts."""
    soup = BeautifulSoup(html_bytes, "html.parser")
    ed = soup.find("div", id="edition")
    if ed is None:
        raise ValueError("missing div#edition in HTML")

    # Drop line-number badges and footnote superscript anchors.
    for el in ed.find_all(class_=["line-number", "linksup"]):
        el.decompose()
    # Drop decorative horizontal rule dividers (¯ ¯ ¯) only; keep real text inside span.di.
    for el in ed.find_all("span", class_="di"):
        if DIVIDER_RE.fullmatch(el.get_text("")):
            el.decompose()

    # Preserve line breaks from <br> tags.
    for br in ed.find_all("br"):
        br.replace_with("\n")
    for p in ed.find_all("p"):
        p.insert_after("\n")

    raw = ed.get_text("")
    markers = list(FOLIO_MARKER_RE.finditer(raw))
    if not markers:
        raise ValueError("no folio markers [Nr]/[Nv] found in edition HTML")

    out: dict[str, dict] = {}
    for i, m in enumerate(markers):
        folio = m.group(1)
        start = m.end()
        end = markers[i + 1].start() if i + 1 < len(markers) else len(raw)
        seg = raw[start:end]
        unclear_count = seg.count("[?]")
        lacuna_count = seg.count("[...]")
        cleaned = clean_diplomatic_text(seg)
        dev_chars = len(DEVANAGARI_RE.findall(cleaned))
        out[folio] = {
            "folio": folio,
            "text": cleaned,
            "devanagari_chars": dev_chars,
            "unclear_count": unclear_count,
            "lacuna_count": lacuna_count,
        }
    return out


def clean_diplomatic_text(seg: str) -> str:
    """Normalize Documenta Nepalica HTML diplomatic text to original-script NFC Devanagari."""
    # Remove editorial placeholders for unreadable single glyphs.
    text = seg.replace("[?]", "").replace("[...]", "")
    # Remove editorial folio-number / supplied angle brackets (⟪१⟫ -> १).
    text = SUPPLIED_BRACKET_RE.sub("", text)
    # Soft hyphen U+00AD is used strictly as a word-break separator in the HTML.
    text = text.replace("\xad", " ")
    # Editorial interpunct dot U+2219 marks word separation / reading aid.
    text = text.replace("∙", "")
    # Strip any lingering decorative macrons.
    text = text.replace("¯", "")
    # Normalize per line, dropping empty lines and leading editorial folio numeral-only line.
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        if not line:
            continue
        lines.append(line)
    # Verify no unexpected Latin characters remain.
    joined = unicodedata.normalize("NFC", "\n".join(lines) + "\n")
    for ch in joined:
        if ch.isalpha() and "LATIN" in unicodedata.name(ch, ""):
            raise ValueError(f"unexpected Latin character {ch!r} in cleaned Devanagari text")
    return joined


def stage_stratum(
    cache_dir: Path,
    stage_dir: Path,
    stratum: str = DEFAULT_STRATUM,
    max_unclear: int = 3,
    min_dev_chars: int = 300,
) -> list[dict]:
    html_path = cache_dir / "edition_18746_wayback_20241121.html"
    scans_dir = cache_dir / "scans"
    if not html_path.is_file():
        raise FileNotFoundError(f"missing edition HTML: {html_path}")
    html_bytes = html_path.read_bytes()
    html_sha = sha256_bytes(html_bytes)

    folios = extract_folio_segments(html_bytes)
    selected: list[dict] = []
    for folio, info in folios.items():
        if folio not in FOLIO_TO_SCAN:
            continue
        if info["lacuna_count"] > 0:
            continue
        if info["unclear_count"] > max_unclear:
            continue
        if info["devanagari_chars"] < min_dev_chars:
            continue
        selected.append(info)

    if len(selected) < 10:
        raise ValueError(f"only {len(selected)} clean folio sides selected (need >= 10)")

    stage_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for info in selected:
        folio = info["folio"]
        scan_name, side = FOLIO_TO_SCAN[folio]
        scan_path = scans_dir / scan_name
        if not scan_path.is_file():
            raise FileNotFoundError(f"missing scan: {scan_path}")

        page_id = f"e2730_0028-{folio}"
        img_out = pages_dir / f"{SOURCE_ID}__{page_id}.jpg"
        txt_out = pages_dir / f"{SOURCE_ID}__{page_id}.txt"

        with Image.open(scan_path) as im:
            rgb = im.convert("RGB")
            box = detect_gutter_and_crop(rgb, side)
            crop = rgb.crop(box)
            crop.save(img_out, format="JPEG", quality=92, optimize=True)
            crop_w, crop_h = crop.size

        txt_bytes = info["text"].encode("utf-8")
        txt_out.write_bytes(txt_bytes)

        rows.append(
            {
                "stratum": stratum,
                "track": "breadth",
                "source": SOURCE_ID,
                "page_id": page_id,
                "language": "Nepali",
                "iso_639_3": "nep",
                "script": "Deva",
                "kind": "Microfilm archival booklet (handwritten Devanagari)",
                "document_type": "manuscript report on the Sino-Nepalese War (1792 / VS 1850)",
                "document_date": "1793 (VS 1850)",
                "era": "1750_1900",
                "collection": "Documenta Nepalica — NGMPP E 2730/28",
                "library": "National Archives, Government of Nepal (NGMPP microfilm)",
                "shelfmark": "E 2730/28",
                "folio": folio,
                "publication_city": "Kathmandu",
                "publication_country": "Nepal",
                "item_url": EDITION_URL,
                "reference_url": WAYBACK_URL,
                "image_url": f"{SCANS_BASE_URL}{scan_name}",
                "licence": (
                    "Documenta Nepalica edition text: Creative Commons Attribution-ShareAlike 4.0 "
                    "International (CC BY-SA 4.0). Source microfilm facsimile copyright remains with "
                    "the National Archives, Government of Nepal. Private evaluation only."
                ),
                "licence_permits_images": False,
                "publish_image": False,
                "truth_tier": "external-diplomatic-edition",
                "convention": (
                    "Single cropped folio side from NGMPP microfilm E 2730/28 (Documenta Nepalica "
                    "edition 18746). Original-script NFC Devanagari diplomatic text; soft hyphens "
                    "(U+00AD) normalized to spaces, editorial interpuncts (U+2219), horizontal rule "
                    "dividers, line-number badges, footnote anchors, editorial angle brackets, and "
                    "rare [?] single-glyph markers removed (0 [...] lacunae; <=3 [?] per folio)."
                ),
                "contamination": (
                    "Exclude Sarawgi et al. Old Nepali HTR (nepOCR) and derivatives because they used "
                    "the NGMPP archive without a public witness split. Published online edition implies "
                    "unknown exposure in opaque pretraining. Pinned CHURRO-DS audit run separately."
                ),
                "width": crop_w,
                "height": crop_h,
                "image_sha256": sha256_file(img_out),
                "truth_sha256": sha256_bytes(txt_bytes),
                "truth_chars": len(info["text"]),
                "truth_lines": len(info["text"].splitlines()),
                "devanagari_chars": info["devanagari_chars"],
                "unclear_markers_removed": info["unclear_count"],
                "edition_html_sha256": html_sha,
                "source_scan_sha256": sha256_file(scan_path),
            }
        )

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--stage", type=Path, default=DEFAULT_STAGE)
    parser.add_argument("--stratum", default=DEFAULT_STRATUM)
    parser.add_argument("--max-unclear", type=int, default=3)
    parser.add_argument("--min-dev-chars", type=int, default=300)
    args = parser.parse_args()

    rows = stage_stratum(
        cache_dir=args.cache,
        stage_dir=args.stage,
        stratum=args.stratum,
        max_unclear=args.max_unclear,
        min_dev_chars=args.min_dev_chars,
    )
    total_chars = sum(r["truth_chars"] for r in rows)
    total_dev = sum(r["devanagari_chars"] for r in rows)
    print(f"Staged {len(rows)} pages for {args.stratum} into {args.stage}")
    print(f"Total chars: {total_chars} ({total_dev} Devanagari)")
    for r in rows:
        print(f"  {r['page_id']:>16s}  {r['width']}x{r['height']}  dev={r['devanagari_chars']:4d}  unclear={r['unclear_markers_removed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
