#!/usr/bin/env python3
"""Stage 12 diverse archival US form pages from FUNSD test split (Jaume et al., ICDAR 2019).

Source:
  - Hugging Face mirror: `nielsr/funsd`, `data/test-00000-of-00001.parquet`
  - Original dataset: FUNSD (Form Understanding in Noisy Scanned Documents;
    Guillaume Jaume, Hazim Kemal Ekenel, Jean-Philippe Thiran, ICDAR 2019,
    arXiv:1905.13538), drawn from the RVL-CDIP / Truth Tobacco Industry Documents
    archive (1970s-1990s US scanned archival forms, faxes, memos, lab sheets,
    legal forms, and requisitions).
  - Pinned SHA-256 of `test-00000-of-00001.parquet`:
    `268d70be5399a5f5066b3cf6e47f2952f6ebc104fed453f8497564ecc07bb055`

Selection rule (12 distinct form templates from the official 50-page test split):
  - `[00]` `82092117.png` — Ohio AG confidential facsimile cover sheet (1998)
  - `[02]` `82250337_0338.png` — Competitive product introduction progress report (1997)
  - `[10]` `82504862.png` — Asbestos legal case form (1998)
  - `[23]` `83996357.png` — Coupon code registration form (1999)
  - `[24]` `85201976.png` — Sweepstakes second prize winner form
  - `[34]` `86263525.png` — Records retention schedule reconciliation form
  - `[37]` `87093315_87093318.png` — Laboratory sample sheet (1990)
  - `[40]` `87147607.png` — Purchase requisition form (1988)
  - `[41]` `87332450.png` — 47th TCRC registration form
  - `[43]` `87528321.png` — RJRT request for change form F-1001 (1988)
  - `[47]` `91814768_91814769.png` — Massachusetts Form CPF 22 campaign finance report (1993)
  - `[49]` `93106788.png` — Magazine insertion order (1995)

Reading-order reconstruction:
  - FUNSD `words`/`bboxes` are ordered by NER entity group, not top-to-bottom.
  - Non-empty word tokens are clustered into horizontal rows by normalized bbox
    `y_center` (tolerance 11 in 0..1000 space), sorted left-to-right by `x0`.
  - Vertically rotated right-margin Bates stamp tokens (`x0 >= 800`, `h > 1.8 * w`,
    digits/spaces) are placed on a trailing line at the bottom of the page so they
    do not interrupt body rows.
  - Output text is UTF-8 NFC normalized with zero PUA or U+FFFD codepoints.

Requires `pyarrow` and `Pillow` (e.g. `segbench/torch-env.sh`).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image
import pyarrow.parquet as pq

STRATUM = "N333"
SOURCE = "funsd-icdar2019-en-archival-forms"
EXPECTED_PARQUET_SHA256 = "268d70be5399a5f5066b3cf6e47f2952f6ebc104fed453f8497564ecc07bb055"
PAPER_URL = "https://arxiv.org/abs/1905.13538"
EDITION_URL = "https://huggingface.co/datasets/nielsr/funsd"

SELECTED_FORMS = [
    (0, "82092117.png", "1998-12-10", "Ohio Attorney General confidential facsimile cover sheet"),
    (2, "82250337_0338.png", "1997-12-02", "Competitive product introduction progress report (typed + handwritten note)"),
    (10, "82504862.png", "1998-08-03", "Asbestos litigation legal case form"),
    (23, "83996357.png", "1999-04-14", "Coupon code registration form (printed + handwritten entries & signature)"),
    (24, "85201976.png", "c. 1980s", "Marden-Kane sweepstakes second prize winner form"),
    (34, "86263525.png", "c. 1990s", "Records retention schedule reconciliation form"),
    (37, "87093315_87093318.png", "1990-03-14", "Laboratory cigarette sample sheet"),
    (40, "87147607.png", "1988-04-19", "Purchase requisition form (grid + checkboxes + handwritten order no. & signature)"),
    (41, "87332450.png", "c. 1993", "47th TCRC conference registration form"),
    (43, "87528321.png", "1988-08-17", "RJRT request for change form F-1001 (checkboxes + handwritten order & signatures)"),
    (47, "91814768_91814769.png", "1993-03-30", "Commonwealth of Massachusetts Form CPF 22 campaign finance report"),
    (49, "93106788.png", "1995-03-17", "Lorillard Media Services magazine insertion order"),
]

LICENCE = (
    "FUNSD (Jaume, Ekenel & Thiran, ICDAR 2019) — non-commercial research use; "
    "source scans from RVL-CDIP / UCSF Truth Tobacco Industry Documents archive. "
    "publish_image=false."
)

CONVENTION = (
    "Full single-page scan of a late-20th-century archival US administrative/legal/corporate form "
    "(pre-printed labels filled in by typewriter, handwriting, checkboxes, rubber stamps, and fax "
    "headers) from the FUNSD official test split (Jaume et al., ICDAR 2019). Reading-order text is "
    "reconstructed from human-annotated FUNSD word boxes grouped into horizontal rows by y_center "
    "(tolerance 11 in 0..1000 normalized coords) and sorted left-to-right; rotated right-margin "
    "Bates stamps are appended at the bottom. Cursive signatures are excluded by FUNSD's annotation "
    "scheme and minor published tokenization quirks are preserved. UTF-8 NFC; zero PUA or U+FFFD."
)

CONTAMINATION = (
    "Published 2019 (ICDAR 2019, arXiv:1905.13538) from RVL-CDIP / Truth Tobacco Industry Documents "
    "archive. Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py. Exclude any model "
    "trained or fine-tuned on FUNSD or RVL-CDIP from scoring on N333."
)

ROW_Y_TOL = 11.0


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _join_tokens(tokens: list[str]) -> str:
    """Join row tokens with light punctuation cleanup without altering token text."""
    out = " ".join(tokens)
    out = re.sub(r"\s+([,.;:!?%])", r"\1", out)
    out = re.sub(r"([(\[])\s+", r"\1", out)
    out = re.sub(r"\s+([)\]])", r"\1", out)
    return out.strip()


def reconstruct_reading_order(words: list[str], bboxes: list[list[int]]) -> tuple[str, list[str]]:
    body_items = []
    bates_items = []
    for word, box in zip(words, bboxes):
        if not word:
            continue
        tok = unicodedata.normalize("NFC", word).strip()
        if not tok:
            continue
        x0, y0, x1, y1 = box
        w = max(1, x1 - x0)
        h = max(1, y1 - y0)
        yc = (y0 + y1) / 2.0
        # Detect vertically rotated right-margin Bates stamps
        if x0 >= 800 and h > 1.8 * w and re.fullmatch(r"[\d\s-]+", tok):
            bates_items.append((x0, y0, tok))
        else:
            body_items.append((yc, x0, tok))

    body_items.sort(key=lambda z: (z[0], z[1]))
    rows: list[dict] = []
    for yc, x0, tok in body_items:
        if rows and abs(yc - rows[-1]["yc"]) <= ROW_Y_TOL:
            rows[-1]["items"].append((x0, tok))
            n = len(rows[-1]["items"])
            rows[-1]["yc"] = ((rows[-1]["yc"] * (n - 1)) + yc) / n
        else:
            rows.append({"yc": yc, "items": [(x0, tok)]})

    lines = [_join_tokens([tok for _, tok in sorted(r["items"], key=lambda q: q[0])]) for r in rows]
    bates_lines = []
    if bates_items:
        bates_items.sort(key=lambda z: (z[0], z[1]))
        bates_lines = [tok for _, _, tok in bates_items]
        lines.extend(bates_lines)

    text = unicodedata.normalize("NFC", "\n".join(lines).strip())
    return text, bates_lines


def assert_clean_unicode(text: str, page_id: str) -> None:
    for ch in text:
        cp = ord(ch)
        if cp == 0xFFFD:
            raise ValueError(f"{page_id}: contains U+FFFD")
        if (0xE000 <= cp <= 0xF8FF) or (0xF0000 <= cp <= 0xFFFFD) or (0x100000 <= cp <= 0x10FFFD):
            raise ValueError(f"{page_id}: contains PUA codepoint U+{cp:04X}")


def stage(parquet_path: Path, out_dir: Path, stratum: str = STRATUM) -> list[dict]:
    actual_sha = sha256_file(parquet_path)
    if actual_sha != EXPECTED_PARQUET_SHA256:
        raise SystemExit(
            f"SHA-256 mismatch for {parquet_path}: got {actual_sha}, expected {EXPECTED_PARQUET_SHA256}"
        )

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    table = pq.read_table(parquet_path)

    rows = []
    for idx, expected_filename, doc_date, desc in SELECTED_FORMS:
        rec = {c: table.column(c)[idx].as_py() for c in table.column_names}
        fname = rec["image"]["path"]
        if fname != expected_filename:
            raise SystemExit(f"Row {idx} mismatch: got {fname}, expected {expected_filename}")

        img_bytes = rec["image"]["bytes"]
        with Image.open(io.BytesIO(img_bytes)) as im:
            w, h = im.size
            out_buf = io.BytesIO()
            im.convert("RGB").save(out_buf, format="PNG", optimize=True)
            png_bytes = out_buf.getvalue()

        text, _ = reconstruct_reading_order(rec["words"], rec["bboxes"])
        assert_clean_unicode(text, fname)
        truth_bytes = (text + "\n").encode("utf-8")

        stem = Path(fname).stem.lower().replace("_", "-")
        page_id = f"funsd-{stem}"
        img_name = f"{SOURCE}__{page_id}.png"
        txt_name = f"{SOURCE}__{page_id}.txt"
        (pages_dir / img_name).write_bytes(png_bytes)
        (pages_dir / txt_name).write_bytes(truth_bytes)

        rows.append({
            "stratum": stratum,
            "source": SOURCE,
            "page_id": page_id,
            "language": "English",
            "script": "Latn",
            "doc_type": "mixed",
            "kind": f"Late-20c archival US scanned form ({desc})",
            "document_date": doc_date,
            "era": "Late 20th century (1988–1999 US archival forms, faxes & memos)",
            "collection": "FUNSD official test split (Jaume et al., ICDAR 2019); RVL-CDIP / UCSF Truth Tobacco Industry Documents.",
            "source_work": f"FUNSD test split — {desc} ({fname})",
            "source_filename": fname,
            "source_page": f"FUNSD test row {idx} ({fname})",
            "publication_city": "United States",
            "publication_country": "United States",
            "image_url": f"{EDITION_URL}/blob/main/data/test-00000-of-00001.parquet#{fname}",
            "item_url": f"{EDITION_URL}#{fname}",
            "reference_url": f"{EDITION_URL}/blob/main/data/test-00000-of-00001.parquet#{fname}",
            "edition_url": EDITION_URL,
            "paper_url": PAPER_URL,
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "gt_origin": "external-human-unreviewed",
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": w,
            "height": h,
            "image_sha256": sha256_bytes(png_bytes),
            "truth_sha256": sha256_bytes(truth_bytes),
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
            "tier4_track": "forms-mixed-ephemera",
        })

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--parquet", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    rows = stage(args.parquet, args.out_dir, stratum=args.stratum)
    print(f"Staged {len(rows)} pages for {args.stratum} -> {args.out_dir}")
    for r in rows:
        print(f"  {r['page_id']:24s} {r['width']}x{r['height']} lines={r['truth_lines']:2d} chars={r['truth_chars']:4d}  {r['document_date']}")


if __name__ == "__main__":
    main()
