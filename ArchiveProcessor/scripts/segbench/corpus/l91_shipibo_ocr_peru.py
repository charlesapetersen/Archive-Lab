#!/usr/bin/env python3
"""Stage L91: Shipibo-Konibo printed & mimeographed booklets (Peru, 1960–1992).

Source: iapucp/OCR-Peru (AmericasNLP 2024, Sánchez Carrera, Zariquiey & Oncevay,
https://aclanthology.org/2024.americasnlp-1.11/), pinned commit
5908db480ec23d689cfbcb9826bff0ef758d160c.

Selection rule (deterministic, zero cherry-picking):
  All 45 complete pages across the 10 densest secular (non-scriptural)
  Shipibo-Konibo books in iapucp/OCR-Peru whose every page carries >= 200
  reference characters (ranked by total chars, breaking ties by book ID):
  L146, L133, L155, L154, L132, L143, L148, L137, L138, L140.
"""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
from pathlib import Path
import unicodedata

from pypdf import PdfReader

STRATUM = "L91"
SOURCE = "iapucp-ocr-peru-shipibo"
REPO_URL = "https://github.com/iapucp/OCR-Peru"
REPO_COMMIT = "5908db480ec23d689cfbcb9826bff0ef758d160c"
PAPER_URL = "https://aclanthology.org/2024.americasnlp-1.11"
SELECTED_BOOKS = ("L146", "L133", "L155", "L154", "L132", "L143", "L148", "L137", "L138", "L140")

CONVENTION = (
    "Extract the single embedded 1-bit CCITT TIFF scan per PDF page losslessly as a "
    "1-bit PNG (same pixel dimensions, zero resampling). Pair 1-to-1 with the "
    "publisher/AmericasNLP human-verified transcription file (<idx>.txt), applying "
    "NFC normalization, LF line endings, trailing-whitespace stripping per line, and "
    "a single trailing newline while preserving original Shipibo-Konibo orthography, "
    "diacritics (including combining diaeresis on s̈h), punctuation, line-break hyphens, "
    "and line breaks verbatim."
)

CONTAMINATION = (
    "Evaluated in Sánchez Carrera, Zariquiey & Oncevay (AmericasNLP 2024, iapucp/OCR-Peru) "
    "on Tesseract/TrOCR/Google Cloud Vision; no major open-weight or frontier VLM OCR "
    "training release is known to include these SIL Peru bilingual booklets. "
    "Proprietary model exposure is unknown."
)

LICENCE = (
    "Historical Peruvian bilingual educational booklets originally published by SIL Peru "
    "(1960–1992) and manually annotated in iapucp/OCR-Peru (AmericasNLP 2024). "
    "No explicit open redistribution license is declared on the OCR-Peru repository; "
    "private evaluation only (publish_image=false)."
)


def parse_readme_sil_urls(readme_path: Path) -> dict[str, dict[str, str]]:
    out = {}
    for line in readme_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("|L"):
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) >= 5:
                out[parts[0]] = {
                    "language": parts[1],
                    "title": parts[2],
                    "year": parts[3],
                    "url": parts[4],
                }
    return out


def normalize_truth(raw: str) -> str:
    text = unicodedata.normalize("NFC", raw.replace("\r\n", "\n").replace("\r", "\n"))
    lines = [line.rstrip() for line in text.split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines) + "\n"


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def stage(repo_dir: Path, out_dir: Path, manifest_out: Path | None = None) -> list[dict]:
    readme_meta = parse_readme_sil_urls(repo_dir / "README.md")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    source_pairs = []
    seen_img = set()
    seen_txt = set()
    checksum_lines = []

    for lid in SELECTED_BOOKS:
        pdf_path = repo_dir / "dataset/pdf_files" / f"{lid}.pdf"
        ann_dir = repo_dir / "dataset/annotations" / lid
        if not pdf_path.exists() or not ann_dir.is_dir():
            raise FileNotFoundError(f"Missing PDF or annotations for {lid}")
        meta = readme_meta[lid]
        pdf_sha = file_sha256(pdf_path)
        reader = PdfReader(pdf_path)
        txts = sorted(ann_dir.glob("*.txt"), key=lambda p: int(p.stem))
        if len(reader.pages) != len(txts):
            raise ValueError(f"{lid}: {len(reader.pages)} PDF pages != {len(txts)} txt files")

        for idx, txt_path in enumerate(txts):
            pg = reader.pages[idx]
            if len(pg.images) != 1:
                raise ValueError(f"{lid} p{idx}: expected 1 embedded scan, found {len(pg.images)}")
            pil_img = pg.images[0].image
            page_id = f"ocrperu_{lid.lower()}_p{idx:02d}"
            stem = f"{SOURCE}__{page_id}"
            img_out = pages_dir / f"{stem}.png"
            # Save deterministically as lossless PNG without embedded timestamps.
            pil_img.save(img_out, format="PNG", optimize=False)
            img_sha = file_sha256(img_out)
            if img_sha in seen_img:
                raise ValueError(f"Duplicate image SHA-256 on {page_id}")
            seen_img.add(img_sha)

            raw_txt = txt_path.read_text(encoding="utf-8")
            truth = normalize_truth(raw_txt)
            truth_bytes = truth.encode("utf-8")
            truth_sha = sha256(truth_bytes).hexdigest()
            if truth_sha in seen_txt:
                raise ValueError(f"Duplicate truth SHA-256 on {page_id}")
            seen_txt.add(truth_sha)
            truth_out = pages_dir / f"{stem}.txt"
            truth_out.write_bytes(truth_bytes)

            truth_chars = len(truth.strip())
            if truth_chars < 200:
                raise ValueError(f"{page_id}: unexpectedly short truth ({truth_chars} chars)")

            checksum_lines.append(f"{img_sha}  pages/{stem}.png")
            checksum_lines.append(f"{truth_sha}  pages/{stem}.txt")

            row = {
                "archive": "SIL Peru / PUCP OCR-Peru",
                "collection": "iapucp/OCR-Peru (AmericasNLP 2024), Shipibo-Konibo historical booklets 1960–1992",
                "contamination": CONTAMINATION,
                "convention": CONVENTION,
                "date": meta["year"],
                "doc_id": lid,
                "edition_url": meta["url"],
                "era": "1960-1992",
                "height": pil_img.height,
                "image_sha256": img_sha,
                "item_url": f"{REPO_URL}/blob/{REPO_COMMIT}/dataset/pdf_files/{lid}.pdf",
                "kind": "Printed/mimeographed educational booklet",
                "language": "Shipibo-Konibo",
                "licence": LICENCE,
                "page_id": page_id,
                "publication_city": "Yarinacocha",
                "publication_country": "Peru",
                "publish_image": False,
                "reference_url": f"{REPO_URL}/blob/{REPO_COMMIT}/dataset/annotations/{lid}/{idx}.txt",
                "script": "Latn",
                "source": SOURCE,
                "source_page": idx,
                "source_pdf_sha256": pdf_sha,
                "stratum": STRATUM,
                "track": "breadth",
                "truth_chars": truth_chars,
                "truth_sha256": truth_sha,
                "width": pil_img.width,
            }
            rows.append(row)
            source_pairs.append({
                "source": SOURCE,
                "page_id": page_id,
                "doc_id": lid,
                "source_page": idx,
                "title": meta["title"],
                "year": meta["year"],
                "image_file": f"pages/{stem}.png",
                "truth_file": f"pages/{stem}.txt",
                "image_sha256": img_sha,
                "truth_sha256": truth_sha,
                "source_pdf_sha256": pdf_sha,
                "source_txt_sha256": file_sha256(txt_path),
            })

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in source_pairs) + "\n",
        encoding="utf-8",
    )
    checksum_lines.append(f"{file_sha256(pairs_path)}  source-pairs.jsonl")

    manifest_rows_path = out_dir / "manifest-rows.jsonl"
    manifest_rows_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    checksum_lines.append(f"{file_sha256(manifest_rows_path)}  manifest-rows.jsonl")

    (out_dir / "SHA256SUMS").write_text("\n".join(sorted(checksum_lines)) + "\n", encoding="utf-8")

    if manifest_out is not None:
        manifest_out.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
            encoding="utf-8",
        )
    return rows


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("--repo-dir", type=Path, required=True, help="Local clone of iapucp/OCR-Peru")
    ap.add_argument("--out-dir", type=Path, required=True, help="Staging output directory")
    ap.add_argument("--manifest-out", type=Path, default=None, help="Optional separate manifest rows JSONL")
    args = ap.parse_args()
    rows = stage(args.repo_dir, args.out_dir, args.manifest_out)
    total_chars = sum(r["truth_chars"] for r in rows)
    min_chars = min(r["truth_chars"] for r in rows)
    print(f"Staged {STRATUM}: {len(rows)} pages, {total_chars:,} chars (min {min_chars}) -> {args.out_dir}")


if __name__ == "__main__":
    main()
