#!/usr/bin/env python3
"""Stage N343 (pgp-bl-or-6356-cairo-pinkas-1683): 12 folios from BL Or. 6356.

Source:
  Cairo Rabbanite Beit Din court register / pinkas (1683 CE / 5443 AM),
  British Library MS Or. 6356 (פנקס בית דין קהיר בשנת תמ"ג), copied by scribe
  Shelomo b. Shemuʾel Somekh ha-Kohen in Ottoman-era Oriental Hebrew
  semi-cursive script (with occasional Judaeo-Arabic legal terms in Hebrew
  letters).

  Transcriptions: Matthew Dudley's digital edition (2025), Princeton Geniza
  Project (https://geniza.princeton.edu/).
  Images: National Library of Israel IIIF manifest
  https://iiif.nli.org.il/IIIFv21/DOCID/PNX_MANUSCRIPTS990000578370205171-1/manifest
  (private evaluation only, publish_image=false).

12 cleanest single-folio sides with zero [...] lacunae (41–47 lines each).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import re
import unicodedata
import urllib.request
from pathlib import Path

from PIL import Image

STRATUM = "N343"
SOURCE = "pgp-bl-or-6356-cairo-pinkas-1683"
COLLECTION = "Cairo Rabbanite Beit Din Court Register (BL Or. 6356, 1683 CE)"
MANIFEST_URL = "https://iiif.nli.org.il/IIIFv21/DOCID/PNX_MANUSCRIPTS990000578370205171-1/manifest"
LICENCE = (
    "Matthew Dudley's digital edition (2025) via Princeton Geniza Project; "
    "manuscript scans via National Library of Israel IIIF (British Library Or. 6356). "
    "Private evaluation only (publish_image=false)."
)
MAX_LONG_EDGE = 2048
JPEG_QUALITY = 88

# (page_id, folio_label, pgp_id, nli_fl_id, desc)
SELECTED_PAGES: list[tuple[str, str, str, str, str]] = [
    ("f04r", "Fol. [004]r", "40889", "FL37199068", "Folio 4r (Documents 11–13)"),
    ("f05r", "Fol. [005]r", "40893", "FL37199078", "Folio 5r (Documents 16–19)"),
    ("f05v", "Fol. [005]v", "40897", "FL37199083", "Folio 5v (Documents 19–20)"),
    ("f06r", "Fol. [006]r", "40899", "FL37199087", "Folio 6r (Documents 21–23)"),
    ("f06v", "Fol. [006]v", "40902", "FL37199091", "Folio 6v (Documents 23–25)"),
    ("f07r", "Fol. [007]r", "40904", "FL37199095", "Folio 7r (Documents 25–27)"),
    ("f07v", "Fol. [007]v", "40906", "FL37199100", "Folio 7v (Documents 27–29)"),
    ("f08r", "Fol. [008]r", "40908", "FL37199105", "Folio 8r (Documents 30–32)"),
    ("f09r", "Fol. [009]r", "40912", "FL37199122", "Folio 9r (Documents 34–36)"),
    ("f14r", "Fol. [014]r", "40929", "FL37199185", "Folio 14r (Documents 50–52)"),
    ("f14v", "Fol. [014]v", "40931", "FL37199191", "Folio 14v (Documents 52–55)"),
    ("f15r", "Fol. [015]r", "40934", "FL37199197", "Folio 15r (Documents 56–57)"),
]

CONVENTION = (
    "12 full single-folio pages from the Cairo Rabbanite Beit Din court register / pinkas "
    "(British Library MS Or. 6356, 1683 CE / 5443 AM, scribe Shelomo b. Shemuʾel Somekh ha-Kohen), "
    "written in Oriental Hebrew semi-cursive script with occasional Judaeo-Arabic legal terms in "
    "Hebrew letters. Human diplomatic transcriptions from Matthew Dudley's digital edition (2025) "
    "on the Princeton Geniza Project, one line per manuscript line in top-to-bottom order. "
    "Normalizations applied: NFC Unicode; inline editorial parenthetical glosses containing "
    "Latin or Arabic script (e.g. '(Lad. ditas)', '(Rios)', '(صقاليون)') removed; editorial "
    "'(!)' sic markers removed; runs of horizontal whitespace and NBSP collapsed per line. "
    "Original orthography, Hebrew geresh/gershayim, legal dashes, and '(?)' uncertain-reading "
    "markers preserved. Zero [...] lacunae across all 12 selected folios."
)

CONTAMINATION = (
    "Digital edition by Matthew Dudley published 2025 on the Princeton Geniza Project (after "
    "CHURRO-DS release). Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py. "
    "Zero overlap with N51/N64/N115/N257 medieval Genizah strata or N55 Frankfurt pinkas. "
    "Exclude any model trained on PGP BL Or. 6356 (2025)."
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch_url(url: str, dest: Path, timeout: int = 30) -> bytes:
    if dest.exists() and dest.stat().st_size > 0:
        return dest.read_bytes()
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    dest.write_bytes(data)
    return data


def normalize_line(raw: str) -> str:
    s = unicodedata.normalize("NFC", raw)
    # Remove inline editorial parenthetical glosses containing Latin or Arabic script
    s = re.sub(r"\s*\([^)]*[A-Za-z\u0600-\u06FF][^)]*\)", "", s)
    # Remove editorial (!) sic markers
    s = s.replace("(!)", "")
    # Collapse NBSP and horizontal whitespace
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t]+", " ", s).strip()
    return s


def extract_folio_lines(html_text: str) -> list[str]:
    ols = re.findall(r"<ol[^>]*>(.*?)</ol>", html_text, re.S)
    if not ols:
        raise ValueError("No <ol> transcription block found in PGP HTML")
    lines: list[str] = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", ols[0], re.S):
        t = html.unescape(re.sub(r"<[^>]+>|\s+", " ", li)).strip()
        t = normalize_line(t)
        if t:
            lines.append(t)
    return lines


def stage(cache_dir: Path, out_dir: Path, stratum: str = STRATUM) -> list[dict]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    html_cache = cache_dir / "pgp_html"
    img_cache = cache_dir / "nli_raw"

    rows: list[dict] = []
    for page_id, folio_label, pgp_id, fl_id, desc in SELECTED_PAGES:
        pgp_url = f"https://geniza.princeton.edu/en/documents/{pgp_id}/"
        html_bytes = fetch_url(pgp_url, html_cache / f"{pgp_id}.html")
        lines = extract_folio_lines(html_bytes.decode("utf-8"))
        text = "\n".join(lines) + "\n"
        txt_bytes = text.encode("utf-8")

        # Sanity checks
        if re.search(r"[A-Za-z\u0600-\u06FF]", text):
            leftover = re.findall(r"\S*[A-Za-z\u0600-\u06FF]\S*", text)
            raise ValueError(f"{page_id}: leftover Latin/Arabic tokens: {leftover[:10]}")
        if "[...]" in text:
            raise ValueError(f"{page_id}: unexpected [...] lacuna")

        img_url = f"https://iiif.nli.org.il/IIIFv21/{fl_id}/full/!{MAX_LONG_EDGE},{MAX_LONG_EDGE}/0/default.jpg"
        raw_img = fetch_url(img_url, img_cache / f"{fl_id}.jpg", timeout=45)
        im = Image.open(io.BytesIO(raw_img)).convert("RGB")
        if max(im.size) > MAX_LONG_EDGE:
            im.thumbnail((MAX_LONG_EDGE, MAX_LONG_EDGE), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=JPEG_QUALITY)
        jpg_bytes = buf.getvalue()
        width, height = im.size

        stem = f"{SOURCE}__{page_id}"
        (pages_dir / f"{stem}.jpg").write_bytes(jpg_bytes)
        (pages_dir / f"{stem}.txt").write_bytes(txt_bytes)

        rows.append({
            "stratum": stratum,
            "source": SOURCE,
            "page_id": page_id,
            "folio_label": folio_label,
            "description": desc,
            "collection": COLLECTION,
            "language": "Hebrew",
            "script": "Hebr",
            "kind": "Handwritten court register / pinkas (Rabbanite beit din legal deeds)",
            "era": "1683 CE",
            "date": "1683 CE (5443 AM)",
            "era_bucket": "1500_1850",
            "publication_city": "Cairo",
            "publication_country": "Egypt",
            "gt_tier": "external-human-unreviewed",
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "item_url": pgp_url,
            "reference_url": pgp_url,
            "image_url": img_url,
            "manifest_url": MANIFEST_URL,
            "image": f"pages/{stem}.jpg",
            "truth": f"pages/{stem}.txt",
            "width": width,
            "height": height,
            "image_sha256": sha256_bytes(jpg_bytes),
            "truth_sha256": sha256_bytes(txt_bytes),
            "source_html_sha256": sha256_bytes(html_bytes),
            "truth_chars": len(text.rstrip("\n")),
            "truth_lines": len(lines),
        })

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    rows = stage(args.cache_dir, args.out_dir, stratum=args.stratum)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(f"Staged {len(rows)} pages ({total_lines} lines, {total_chars} chars) -> {args.out_dir}")
    for r in rows:
        print(f"  {r['page_id']:6s} {r['width']}x{r['height']} lines={r['truth_lines']:2d} chars={r['truth_chars']:4d}")


if __name__ == "__main__":
    main()
