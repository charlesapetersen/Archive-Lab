#!/usr/bin/env python3
"""Stage the 14 released DictaRashi test pages (Rashi-script Hebrew print) as one extension stratum.

Source: github.com/Dicta-Israel-Center-for-Text-Analysis/dicta_ocr, test-set/ (Shmidman et al. 2026,
arXiv:2611.29760). Truth is every published line of a page, running headers included, joined in the
published order. No text is changed beyond NFC.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import unicodedata

from PIL import Image

import common as corpus

COMMIT = "fc3b92ca07a8703b2726a63600afc71d8ba2525d"
LINES_SHA256 = "5768c39407d1e3826f849a1e7f32071bcef439b239b99c1eecc7ad6684f7c58d"
SOURCE = "dicta-rashi-test-set"
REPO_URL = "https://github.com/Dicta-Israel-Center-for-Text-Analysis/dicta_ocr"


def page_truths(lines: list[dict]) -> dict[str, str]:
    pages: dict[str, list[str]] = {}
    for row in lines:
        pages.setdefault(row["image"], []).append(row["text"])
    return {name: unicodedata.normalize("NFC", "\n".join(texts)) for name, texts in pages.items()}


def stage(stratum: str, test_set: Path, out_dir: Path) -> None:
    lines_path = test_set / "lines.json"
    if corpus.sha256(lines_path) != LINES_SHA256:
        raise ValueError("lines.json does not match the pinned SHA-256")
    sums = {}
    for line in (test_set.parent / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        sums[Path(name.lstrip("*")).name] = digest
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    truths = page_truths(json.loads(lines_path.read_text(encoding="utf-8")))
    for idx, (name, truth) in enumerate(sorted(truths.items()), 1):
        original = test_set / "images" / Path(name).name
        if hashlib.sha256(original.read_bytes()).hexdigest() != sums[original.name]:
            raise ValueError(f"{original.name}: image does not match SHA256SUMS")
        pid = original.stem
        image = pages_dir / f"{SOURCE}__{pid}{original.suffix}"
        shutil.copyfile(original, image)
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        text.write_bytes((truth + "\n").encode("utf-8"))
        with Image.open(image) as im:
            width, height = im.size
        url = f"{REPO_URL}/blob/{COMMIT}/test-set/images/{original.name}"
        rows.append({
            "stratum": stratum,
            "track": "depth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": idx,
            "source_reference": f"test-set/images/{original.name}@{COMMIT}",
            "source_metadata_sha256": LINES_SHA256,
            "collection": "DictaRashi test set: out-of-copyright rabbinic books scanned from physical volumes",
            "language": "Hebrew",
            "script": "Hebr",
            "era": "undated out-of-copyright editions",
            "document_date": "undated",
            "document_type": "printed rabbinic commentary (Rashi script)",
            "publication_city": "not stated by the deposit",
            "publication_country": "not stated by the deposit",
            "kind": "Rashi-script book page with square-script headings",
            "licence": "CC BY-NC 4.0 (dicta_ocr test-set).",
            "convention": "Diplomatic expert transcription: abbreviation marks and punctuation as printed; "
                          "running headers and page numbers included; printed lines, right column first. NFC.",
            "item_url": url,
            "image_url": url,
            "reference_url": f"{REPO_URL}/blob/{COMMIT}/test-set/lines.json",
            "licence_permits_images": True,
            "publish_image": False,
            "contamination": "Public on GitHub since 2026. DictaRashi was trained on other pages of the same "
                             "books (test pages reserved), so exclude it from this stratum. Pages quote "
                             "scripture and liturgy. CHURRO-DS overlap audit run at freeze.",
            "width": width,
            "height": height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stratum")
    ap.add_argument("test_set", type=Path, help="test-set/ of a dicta_ocr checkout at the pinned commit")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.stratum, args.test_set, args.out_dir)


if __name__ == "__main__":
    main()
