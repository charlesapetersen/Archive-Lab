#!/usr/bin/env python3
"""Stage N348 (hgaf-de-handwritten-forms): 12 scanned German handwritten administrative forms.

Source:
  Tobias Kalmbach, Luis Bast, & Andreas Wagner (2026-09-24), "HGAF: Handwritten German
  Administrative Forms" (v1.0.0), Zenodo 22934701 (DOI 10.5281/zenodo.22934701), CC BY 4.0.
  Archive: `HGAF_dataset.zip` (1,524,131,781 bytes, MD5 f3600ccf3bf16d464362e399390ddb54,
  SHA-256 4ecb6fedd39dd2efba930633618a009660f98baf8ce2204b0c68584266edbf90).

Selection & privacy:
  - 12 distinct participants (`doc_id`s spaced every 8: 1, 9, 17, 25, 33, 41, 49, 57, 65, 73, 81, 89),
    4 forms per layout (A: simple delimited boxes, B: compact tabular grid, C: unboxed open form).
  - Zero duplicate writers/content across the 12 pages.
  - All field contents are synthetic (Faker de_DE + LLM); no real personal data.
  - Real blue/black ink handwriting on printed paper scanned at 300 dpi (2481x3508 PNG).
  - Each page is cropped cleanly below the `Kommentar` row to exclude the un-transcribed fake
    `Unterschrift` (signature) line so 100% of visible ink and print is covered by GT.
  - Images resized to max long edge 2048 px (RGB JPEG q88).

Transcription format:
  - Full-page reading order combining the exact pre-printed German form header/labels from the
    blank template (`empty_examples/layout{A,B,C}.png`) and the human-verified ink ground truth
    from `300dpi/layout{A,B,C}/GroundTruth_{A,B,C}.json`.
  - Selected `Studiengang` checkbox is marked with `X` (matching the handwritten mark on the form).
  - NFC normalized; zero PUA / U+FFFD.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import unicodedata
import zipfile
from pathlib import Path

from PIL import Image

STRATUM = "N348"
SOURCE = "hgaf-de-handwritten-forms"
ZENODO_ID = "22934701"
DOI_URL = f"https://doi.org/10.5281/zenodo.{ZENODO_ID}"
ZIP_URL = f"https://zenodo.org/api/records/{ZENODO_ID}/files/HGAF_dataset.zip/content"
EXPECTED_ZIP_SHA256 = "4ecb6fedd39dd2efba930633618a009660f98baf8ce2204b0c68584266edbf90"
MAX_LONG_EDGE = 2048
JPEG_QUALITY = 88

# (layout, doc_id, crop_bottom_px) — crop sits in the clean gap below Kommentar and above Unterschrift
SELECTION: list[tuple[str, int, int]] = [
    ("A", 1,  3175),
    ("B", 9,  1796),
    ("C", 17, 3160),
    ("A", 25, 3170),
    ("B", 33, 1791),
    ("C", 41, 3160),
    ("A", 49, 3172),
    ("B", 57, 1782),
    ("C", 65, 3160),
    ("A", 73, 3162),
    ("B", 81, 1764),
    ("C", 89, 3160),
]

LICENCE = (
    "CC BY 4.0 — Tobias Kalmbach, Luis Bast, and Andreas Wagner (2026), "
    "HGAF: Handwritten German Administrative Forms (v1.0.0), "
    "Zenodo DOI 10.5281/zenodo.22934701. All field contents are synthetic (no real PII); "
    "handwriting images released with participant consent."
)

CONVENTION = (
    "Full-page 300 dpi scan of a pre-printed German administrative form filled in by hand "
    "(4 simple delimited Layout A, 4 compact tabular Layout B, 4 unboxed open Layout C), "
    "cropped cleanly above the un-transcribed fake Unterschrift (signature) row so every "
    "visible printed and handwritten element is covered by the reference text. Reading-order "
    "transcription combines the exact pre-printed German labels with the human-verified ink "
    "field values from GroundTruth_{A,B,C}.json (umlauts and ß preserved, ticked Studiengang "
    "checkbox marked with 'X'). NFC normalized; zero PUA / U+FFFD."
)

CONTAMINATION = (
    "Published 2026-09-24 on Zenodo (DOI 10.5281/zenodo.22934701), post-CHURRO-DS. "
    "Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py. "
    "Exclude any model trained or fine-tuned on HGAF / Zenodo 22934701 from scoring on N348."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _mark_box(label: str, selected: str) -> str:
    return f"{label} X" if label == selected else label


def build_gt_text(layout: str, doc_id: int, g: dict[str, str]) -> str:
    st = g["studies"].strip()
    if layout == "A":
        lines = [
            f"A-{doc_id}",
            "Allgemeines Formular zur Datenerfassung",
            "Name",
            g["last_name"],
            "Vorname",
            g["first_name"],
            "Monatliches Einkommen",
            g["monthly_salary"],
            "Geburtsdatum",
            g["birthday"],
            "E-Mail-Adresse",
            g["email"],
            "Telefonnummer",
            g["phone"],
            "Studiengang",
            f"{_mark_box('IM', st)} {_mark_box('BWL', st)}",
            f"{_mark_box('WIN', st)} {_mark_box('Kunst', st)}",
            "Straße",
            g["street"],
            "Hausnummer",
            g["house_number"],
            "PLZ",
            g["postal_code"],
            "Ort",
            g["city"],
            "Kommentar",
            g["comment"],
        ]
    elif layout == "B":
        sel_row = " ".join("X" if opt == st else "" for opt in ("IM", "WIN", "BWL", "Kunst")).strip()
        lines = [
            f"B-{doc_id}",
            "Allgemeines Formular zur Datenerfassung",
            f"Name {g['last_name']} Vorname {g['first_name']}",
            f"Monatliches Einkommen {g['monthly_salary']}",
            f"Geburtsdatum {g['birthday']}",
            f"E-Mail-Adresse {g['email']}",
            f"Telefonnummer {g['phone']}",
            "Studiengang IM WIN BWL Kunst",
            f"(bitte ankreuzen) {sel_row}",
            f"Straße {g['street']} Hausnummer {g['house_number']}",
            f"PLZ {g['postal_code']} Ort {g['city']}",
            "Kommentar",
            g["comment"],
        ]
    elif layout == "C":
        lines = [
            f"C-{doc_id}",
            "Allgemeines Formular zur Datenerfassung",
            f"Name: {g['last_name']} Vorname: {g['first_name']}",
            f"Monatliches Einkommen: {g['monthly_salary']}",
            f"Geburtsdatum: {g['birthday']}",
            f"E-Mail-Adresse: {g['email']}",
            f"Telefonnummer: {g['phone']}",
            f"Studiengang: {_mark_box('IM', st)} {_mark_box('WIN', st)} {_mark_box('BWL', st)} {_mark_box('Kunst', st)}",
            "Anschrift:",
            f"Straße {g['street']}",
            f"Hausnummer {g['house_number']}",
            f"PLZ {g['postal_code']}",
            f"Ort {g['city']}",
            "Kommentar:",
            g["comment"],
        ]
    else:
        raise ValueError(f"Unknown layout: {layout}")

    text = unicodedata.normalize("NFC", "\n".join(line.strip() for line in lines if line.strip()))
    for ch in text:
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF):
            raise ValueError(f"{layout}-{doc_id}: forbidden codepoint U+{cp:04X}")
    return text


def encode_cropped_jpeg(png_bytes: bytes, crop_bottom: int) -> tuple[bytes, int, int]:
    with Image.open(io.BytesIO(png_bytes)) as im:
        im = im.convert("RGB")
        w, h = im.size
        im = im.crop((0, 0, w, min(crop_bottom, h)))
        w, h = im.size
        long_edge = max(w, h)
        if long_edge > MAX_LONG_EDGE:
            scale = MAX_LONG_EDGE / float(long_edge)
            w = max(1, int(round(w * scale)))
            h = max(1, int(round(h * scale)))
            im = im.resize((w, h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        return buf.getvalue(), w, h


def stage(zip_path: Path, out_dir: Path) -> list[dict]:
    actual_sha = sha256_file(zip_path)
    if actual_sha != EXPECTED_ZIP_SHA256:
        raise SystemExit(
            f"SHA-256 mismatch for {zip_path}: got {actual_sha}, expected {EXPECTED_ZIP_SHA256}"
        )

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    with zipfile.ZipFile(zip_path) as zf:
        gt_maps: dict[str, dict[int, dict]] = {}
        for lay in ("A", "B", "C"):
            raw = zf.read(f"HGAF_dataset/300dpi/layout{lay}/GroundTruth_{lay}.json")
            entries = json.loads(raw.decode("utf-8"))
            gt_maps[lay] = {int(e["doc_id"]): e for e in entries}

        for lay, doc_id, crop_bottom in SELECTION:
            entry = gt_maps[lay][doc_id]
            fname = entry["file"]
            member = f"HGAF_dataset/300dpi/layout{lay}/{fname}"
            png_bytes = zf.read(member)
            jpg_bytes, w, h = encode_cropped_jpeg(png_bytes, crop_bottom)
            text = build_gt_text(lay, doc_id, entry["ground_truth"])
            txt_bytes = (text + "\n").encode("utf-8")

            page_id = f"hgaf-{lay.lower()}-{doc_id:03d}"
            stem = f"{SOURCE}__{page_id}"
            img_path = pages_dir / f"{stem}.jpg"
            txt_path = pages_dir / f"{stem}.txt"
            img_path.write_bytes(jpg_bytes)
            txt_path.write_bytes(txt_bytes)

            layout_desc = {
                "A": "simple delimited boxes",
                "B": "compact tabular grid",
                "C": "unboxed open form",
            }[lay]

            rows.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "doc_id": f"{lay}-{doc_id:03d}",
                "group": f"layout_{lay}",
                "source_url": f"{DOI_URL}#{member}",
                "item_url": f"{ZIP_URL}#{member}",
                "work_url": DOI_URL,
                "reference_url": f"https://zenodo.org/records/{ZENODO_ID}#{member}",
                "url": f"{ZIP_URL}#{member}",
                "download_url": ZIP_URL,
                "edition_url": DOI_URL,
                "collection": "hgaf-v1.0.0-zenodo-22934701",
                "era": "1900_present",
                "kind": f"handwritten-administrative-form-layout-{lay.lower()}",
                "publication_country": "Germany",
                "image": f"pages/{stem}.jpg",
                "image_path": f"pages/{stem}.jpg",
                "truth": f"pages/{stem}.txt",
                "truth_path": f"pages/{stem}.txt",
                "image_sha256": sha256_bytes(jpg_bytes),
                "truth_sha256": sha256_bytes(txt_bytes),
                "source_png_sha256": sha256_bytes(png_bytes),
                "source_zip_sha256": EXPECTED_ZIP_SHA256,
                "width": w,
                "height": h,
                "bytes": len(jpg_bytes),
                "chars": len(text),
                "lines": len(text.splitlines()),
                "language": "de",
                "script": "Latn",
                "medium": "ledger_form",
                "licence": LICENCE,
                "publish_image": False,
                "licence_permits_images": False,
                "gt_tier": "Tier 1",
                "truth_grade": "external-human-verified",
                "has_mixed_print_hw": True,
                "note": f"HGAF Layout {lay} ({layout_desc}), doc_id={doc_id}, cropped y<={crop_bottom}px.",
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
            })

    manifest_path = out_dir / "source-pairs.jsonl"
    manifest_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages -> {out_dir}")
    print(f"Total chars: {sum(r['chars'] for r in rows)}, lines: {sum(r['lines'] for r in rows)}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--zip",
        type=Path,
        default=Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-hgaf/content"),
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-hgaf/stage-v1"),
    )
    args = parser.parse_args()
    stage(args.zip, args.out)


if __name__ == "__main__":
    main()
