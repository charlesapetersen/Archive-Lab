#!/usr/bin/env python3
"""Deterministic pack builder for N283 — Vatican Vat. sir. 135 (8th c. CE Estrangela).

Source manuscript:
  Biblioteca Apostolica Vaticana, Vat. sir. 135 (VIII c. CE, parchment codex,
  single-column Classical Syriac Estrangela; non-scriptural monastic anthology).
  DigiVatLib IIIF manifest: https://digi.vatlib.it/iiif/MSS_Vat.sir.135/manifest.json

Ground truth (human TEI XML, CC BY 4.0):
  Digital Syriac Corpus (srophe/syriac-corpus):
    - data/tei/515.xml (Barlaha to Simeon on the Translation of the Psalms)
    - data/tei/516.xml (Simeon of Mart Maryam in Response to Barlaha)
  Encoded by James E. Walters; University of Oxford / BYU / Vanderbilt / Texas A&M.

Selected 11 clean pages (non-scriptural correspondence, single-column Estrangela):
  f.3b, f.4a, f.4b, f.5b (515.xml)
  f.6b, f.7a, f.7b, f.8b, f.9a, f.10b, f.11a (516.xml)

Image processing:
  Crops only the uniform gray DigiVatLib footer banner at y=2374 (keeping full
  width 1711 px and all manuscript/parchment pixels intact). Saves RGB JPEG q=92.
  Faint DigiVatLib watermark remains on parchment -> publish_image: false.

Text processing:
  Deterministic XML-tag stripping + whitespace normalization + NFC normalization
  + trailing newline. Zero LLM edits, zero transliteration, original Syriac Unicode.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata
from typing import Dict, List, Tuple

from PIL import Image

SOURCE_SLUG = "vat-sir-135-syc-estrangela"
STRATUM_ID = "N283"
FOOTER_CROP_Y = 2374

# (page_id, tei_file, tei_pb_label, iiif_label, iiif_canvas_0based, iiif_1based)
PAGES: List[Tuple[str, str, str, str, int, int]] = [
    ("f3b", "515.xml", "f.3b", "3v", 11, 12),
    ("f4a", "515.xml", "f.4a", "4r", 12, 13),
    ("f4b", "515.xml", "f.4b", "4v", 13, 14),
    ("f5b", "515.xml", "f.5b", "5v", 15, 16),
    ("f6b", "516.xml", "f.6b", "6v", 17, 18),
    ("f7a", "516.xml", "f.7a", "7r", 18, 19),
    ("f7b", "516.xml", "f.7b", "7v", 19, 20),
    ("f8b", "516.xml", "f.8b", "8v", 21, 22),
    ("f9a", "516.xml", "f.9a", "9r", 22, 23),
    ("f10b", "516.xml", "f.10b", "10v", 25, 26),
    ("f11a", "516.xml", "f.11a", "11r", 26, 27),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def extract_tei_folios(tei_path: pathlib.Path) -> Dict[str, str]:
    raw = tei_path.read_text(encoding="utf-8")
    body = raw.split("<body>", 1)[1].split("</body>", 1)[0]
    chunks = re.split(r"(<pb\b[^>]*/>)", body)
    out: Dict[str, str] = {}
    cur = None
    for ch in chunks:
        m = re.match(r'<pb\s+n="(f\.\d+[ab])"/>', ch)
        if m:
            cur = m.group(1)
        elif cur is not None:
            # Remove <note>...</note> if any, then strip XML tags
            txt = re.sub(r"<note\b[^>]*>.*?</note>", "", ch, flags=re.S)
            txt = re.sub(r"<[^>]+>", "", txt)
            txt = re.sub(r"[ \t\r\n]+", " ", txt).strip()
            txt = unicodedata.normalize("NFC", txt)
            out[cur] = (out.get(cur, "") + " " + txt).strip()
    return out


def build(tei_dir: pathlib.Path, raw_images_dir: pathlib.Path, out_dir: pathlib.Path) -> dict:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    tei_cache: Dict[str, Dict[str, str]] = {}
    for fn in ("515.xml", "516.xml"):
        tei_cache[fn] = extract_tei_folios(tei_dir / fn)

    source_pairs = []
    manifest_rows = []
    total_chars = 0
    total_syr = 0

    for page_id, tei_file, tei_pb, iiif_label, canvas_idx, view_idx in PAGES:
        raw_img = raw_images_dir / f"vat_sir_135_{iiif_label}.jpg"
        if not raw_img.exists():
            raise FileNotFoundError(f"Missing raw image: {raw_img}")

        text = tei_cache[tei_file][tei_pb] + "\n"
        txt_bytes = text.encode("utf-8")
        txt_name = f"pages/{SOURCE_SLUG}__{page_id}.txt"
        txt_path = out_dir / txt_name
        txt_path.write_bytes(txt_bytes)

        with Image.open(raw_img) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            crop_h = min(h, FOOTER_CROP_Y)
            cropped = rgb.crop((0, 0, w, crop_h))
            img_name = f"pages/{SOURCE_SLUG}__{page_id}.jpg"
            img_path = out_dir / img_name
            cropped.save(img_path, format="JPEG", quality=92, optimize=False)
            out_w, out_h = cropped.size

        img_sha = sha256_file(img_path)
        txt_sha = sha256_bytes(txt_bytes)
        syr_chars = len(re.findall(r"[\u0700-\u074F]", text))
        n_chars = len(text.rstrip("\n"))
        total_chars += n_chars
        total_syr += syr_chars

        source_pairs.append({
            "source": SOURCE_SLUG,
            "page_id": page_id,
            "image_file": img_name,
            "truth_file": txt_name,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "tei_file": tei_file,
            "tei_pb": tei_pb,
            "iiif_canvas_0based": canvas_idx,
            "iiif_view_index": view_idx,
        })

        manifest_rows.append({
            "collection": (
                "Biblioteca Apostolica Vaticana, Vat. sir. 135 (8th c. CE, Classical Syriac Estrangela; "
                "non-scriptural correspondence of Barlaha and Simeon of Mart Maryam on the translation of the Psalter; "
                "Digital Syriac Corpus #515 and #516, CC BY 4.0)"
            ),
            "contamination": (
                "Public DigiVatLib manuscript images and CC BY 4.0 Digital Syriac Corpus TEI XML; "
                "general training exposure is unknown"
            ),
            "convention": (
                "human TEI XML transcription from srophe/syriac-corpus data/tei/515.xml and 516.xml "
                "(James E. Walters, CC BY 4.0), NFC-normalized, XML tags stripped, whitespace collapsed to single paragraph; "
                "original Syriac Unicode, diacritics, punctuation, and red-rubric Psalm numerals kept verbatim; "
                "no LLM edits; DigiVatLib gray copyright footer cropped at y=2374"
            ),
            "era": "700-799",
            "height": out_h,
            "image_sha256": img_sha,
            "image_url": f"https://digi.vatlib.it/view/MSS_Vat.sir.135/{view_idx:04d}",
            "item_url": "https://digi.vatlib.it/view/MSS_Vat.sir.135",
            "kind": "8th-century parchment manuscript, single-column Classical Syriac Estrangela",
            "language": "Classical Syriac",
            "licence": (
                "TEI transcription CC BY 4.0 (Digital Syriac Corpus); "
                "images copyright Biblioteca Apostolica Vaticana (DigiVatLib), held out and not republished"
            ),
            "licence_permits_images": False,
            "page_id": page_id,
            "publish_image": False,
            "reference_url": f"https://syriaccorpus.org/{tei_file.replace('.xml', '')}",
            "script": "Syrc",
            "source": SOURCE_SLUG,
            "source_metadata_sha256": sha256_bytes(
                json.dumps({"tei_file": tei_file, "tei_pb": tei_pb, "canvas": canvas_idx}, sort_keys=True).encode()
            ),
            "source_page": view_idx,
            "stratum": STRATUM_ID,
            "truth_chars": n_chars,
            "truth_lines": 1,
            "truth_sha256": txt_sha,
            "width": out_w,
        })

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in source_pairs)
    pairs_path.write_text(pairs_text, encoding="utf-8")

    draw_digest = sha256_bytes(
        "\n".join(
            f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in sorted(source_pairs, key=lambda x: x["page_id"])
        ).encode("utf-8")
    )

    summary = {
        "stratum": STRATUM_ID,
        "source": SOURCE_SLUG,
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "total_syr_chars": total_syr,
        "source_pairs_sha256": sha256_file(pairs_path),
        "draw_digest": draw_digest,
        "manifest_rows": manifest_rows,
    }
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tei-dir", type=pathlib.Path, required=True)
    ap.add_argument("--raw-images-dir", type=pathlib.Path, required=True)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    ap.add_argument("--manifest-out", type=pathlib.Path)
    args = ap.parse_args()

    summary = build(args.tei_dir, args.raw_images_dir, args.out_dir)
    if args.manifest_out:
        args.manifest_out.write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in summary["manifest_rows"]),
            encoding="utf-8",
        )
    print(json.dumps({k: v for k, v in summary.items() if k != "manifest_rows"}, indent=2))


if __name__ == "__main__":
    main()
