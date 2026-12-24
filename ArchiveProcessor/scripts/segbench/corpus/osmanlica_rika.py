"""Stage 13 high-resolution Ottoman Rik'a archival documents from Osmanlica.com RiqaTestset.zip.

Source: https://osmanlica.com/test -> https://osmanlica.com/media/RiqaTestset.zip
(Created 2021-04-07; cited as "Osmanlica.com Ottoman-Turkish Handwritten Test Dataset (2026)").
SHA-256 of RiqaTestset.zip: 7368010513b50c46459b0c3ef4afd826e4d75ab78c967808ef3a60abb3d39305.

Each document's ordered native-resolution line crops (riqa/images/<doc_id>-<nnn>.png)
are composited vertically, right-aligned (RTL) on a crisp white canvas with 40 px outer
margin and 24 px vertical gap, without resampling or altering any source pixel.
Ground truth is strictly the publisher's original Arabic-script Ottoman transcription
(riqa/ottoman/<doc_id>-<nnn>.gt.txt), NFC-normalized and joined with single newlines.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import pathlib
import unicodedata
import zipfile
from collections import defaultdict

from PIL import Image

ZIP_SHA256 = "7368010513b50c46459b0c3ef4afd826e4d75ab78c967808ef3a60abb3d39305"
SOURCE_URL = "https://osmanlica.com/test"
ARCHIVE_URL = "https://osmanlica.com/media/RiqaTestset.zip"
COLLECTION = "Osmanlica.com Ottoman-Turkish Handwritten Rik'a Benchmark (2021-04-07)"
LICENCE = (
    "Osmanlica.com research/academic benchmark terms (no CC redistribution licence; "
    "attribute dataset version/date; private kept copy only, publish_image: false)."
)
CONTAMINATION = (
    "Public benchmark (Osmanlica.com RiqaTestset.zip, 2021-04-07). "
    "12 of 13 documents have lines in gusta-bib/ottoman-htr Riqa-157; "
    "675e3a55-9125-4502-8f60-b8a5ab6af227 is in RikaOCR docsplit/test.lst. "
    "Exclude models trained or tuned on Osmanlica.com Rik'a data (including RikaOCR "
    "Rik'a-trained checkpoints and any OttomanNLP/Azra model without verified disjointness)."
)
CONVENTION = (
    "Transcribe the handwritten Ottoman Turkish Rik'a text in original Arabic script, "
    "top-to-bottom line order, preserving Ottoman orthography and punctuation as written "
    "in the publisher's verified reference (Unicode NFC normalized)."
)

# 13 highest-resolution archival Ottoman Rik'a documents (avg line height >= 116 px, max width >= 1615 px),
# excluding a95f0e28-d3bf-4df4-9fc6-6cfe8daff391 (overlapping header stamps).
SELECTED_DOCS = [
    ("607bbffc-76ea-4496-a8ae-94f005328e9a", "Ottoman imperial decree / petition draft (Rik'a, 23 lines)"),
    ("e6946bd7-8f73-4125-bc46-45b2e4a0f7b5", "Ottoman official letter to a provincial governor (Rik'a, 24 lines)"),
    ("3f18e139-44cc-4227-88dc-382c5746e70c", "Ottoman imperial rescript / vizierial letter (Rik'a, 42 lines)"),
    ("f9a0108f-256d-4736-b826-ea47c304af22", "Ottoman diplomatic dispatch from Egypt (Rik'a, 18 lines)"),
    ("e69dc65c-b637-46e2-87d6-1caf53df2087", "Ottoman dispatch on Algiers / Bône affairs (Rik'a, 21 lines)"),
    ("dc33d1f5-b179-4edb-93b6-f609ef488211", "Ottoman imperial note on Algiers petition (Rik'a, 24 lines)"),
    ("03d875c7-827e-4313-83a8-00246f98d0dc", "Ottoman personal petition / arzuhal (Rik'a, 18 lines)"),
    ("c0dde61a-dd64-45eb-baeb-f351def1f67e", "Ottoman imperial rescript 'Nizam-ı Devletim Vezirim' (Rik'a, 24 lines)"),
    ("95017d10-8dbb-4a78-b979-6c4e0a070a0f", "Draft of an imperial ferman on Algiers (Rik'a, 35 lines)"),
    ("76fb19bb-8106-4827-b137-bcd60ad73b8d", "Ottoman imperial decree 'Manzurum olmuşdur' (Rik'a, 20 lines)"),
    ("fd7767ad-3792-45f5-bb71-ead1ce1136d6", "Ottoman memorandum on French occupation of Algiers (Rik'a, 27 lines)"),
    ("246500c0-805c-4ae0-b058-891780e3a8dc", "Ottoman letter to the Mutasarrif of İzmit (Rik'a, 12 lines)"),
    ("675e3a55-9125-4502-8f60-b8a5ab6af227", "Ottoman legal / penal code article draft (Rik'a, 26 lines)"),
]

PAD = 40
GAP = 24


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stage(zip_path: pathlib.Path, out_dir: pathlib.Path, stratum: str) -> None:
    raw = zip_path.read_bytes()
    actual_sha = sha256_bytes(raw)
    if actual_sha != ZIP_SHA256:
        raise ValueError(f"RiqaTestset.zip SHA-256 mismatch: {actual_sha} != {ZIP_SHA256}")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pairs_path = out_dir / "source-pairs.jsonl"

    selected_map = dict(SELECTED_DOCS)
    docs: dict[str, list[tuple[int, str, str]]] = defaultdict(list)

    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = set(z.namelist())
        for n in sorted(names):
            if n.startswith("riqa/images/") and n.endswith(".png"):
                stem = pathlib.Path(n).stem
                doc_id, line_no = stem.rsplit("-", 1)
                if doc_id in selected_map:
                    gt_name = f"riqa/ottoman/{stem}.gt.txt"
                    if gt_name not in names:
                        raise FileNotFoundError(f"Missing GT for {n}: {gt_name}")
                    docs[doc_id].append((int(line_no), n, gt_name))

        rows = []
        for idx, (doc_id, title) in enumerate(SELECTED_DOCS, start=1):
            entries = sorted(docs[doc_id])
            if not entries:
                raise ValueError(f"No lines found for {doc_id}")

            line_imgs = []
            line_texts = []
            for _lno, img_name, gt_name in entries:
                im = Image.open(io.BytesIO(z.read(img_name))).convert("RGB")
                txt = unicodedata.normalize(
                    "NFC", z.read(gt_name).decode("utf-8", errors="strict").strip()
                )
                if not txt:
                    raise ValueError(f"Empty GT for {gt_name}")
                line_imgs.append(im)
                line_texts.append(txt)

            canvas_w = max(im.width for im in line_imgs) + 2 * PAD
            canvas_h = sum(im.height for im in line_imgs) + GAP * (len(line_imgs) - 1) + 2 * PAD
            canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
            y = PAD
            for im in line_imgs:
                x = canvas_w - PAD - im.width  # RTL right-aligned
                canvas.paste(im, (x, y))
                y += im.height + GAP

            source_id = "osmanlica_rika"
            page_id = f"{idx:02d}_{doc_id[:8]}"
            img_rel = f"pages/{source_id}__{page_id}.png"
            txt_rel = f"pages/{source_id}__{page_id}.txt"

            img_buf = io.BytesIO()
            canvas.save(img_buf, format="PNG", optimize=True)
            img_bytes = img_buf.getvalue()
            (out_dir / img_rel).write_bytes(img_bytes)

            full_text = "\n".join(line_texts) + "\n"
            txt_bytes = full_text.encode("utf-8")
            (out_dir / txt_rel).write_bytes(txt_bytes)

            rows.append({
                "stratum": stratum,
                "source": source_id,
                "page_id": page_id,
                "document_id": doc_id,
                "title": title,
                "line_count": len(entries),
                "char_count": len(full_text.strip()),
                "image": img_rel,
                "image_sha256": sha256_bytes(img_bytes),
                "image_bytes": len(img_bytes),
                "width": canvas_w,
                "height": canvas_h,
                "truth": txt_rel,
                "truth_sha256": sha256_bytes(txt_bytes),
                "truth_bytes": len(txt_bytes),
                "language": "Ottoman Turkish",
                "script": "Arabic",
                "era": "1750_1900",
                "kind": "handwriting",
                "modality": "handwriting",
                "hand_style": "Rik'a",
                "date": "19th c. (exact dates not supplied in archive)",
                "collection": COLLECTION,
                "item_url": f"{SOURCE_URL}#{doc_id}",
                "reference_url": SOURCE_URL,
                "archive_url": ARCHIVE_URL,
                "archive_sha256": ZIP_SHA256,
                "licence": LICENCE,
                "publish_image": False,
                "contamination": CONTAMINATION,
                "convention": CONVENTION,
                "gt_origin": "external-human-unreviewed",
                "source_layout": "native_line_crops_stacked_rtl_white_canvas",
            })

    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages ({sum(r['line_count'] for r in rows)} lines, "
          f"{sum(r['char_count'] for r in rows)} chars) into {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--stratum", required=True)
    args = ap.parse_args()
    stage(args.zip, args.out, args.stratum)


if __name__ == "__main__":
    main()
