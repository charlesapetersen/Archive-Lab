#!/usr/bin/env python3
"""Stage L107: Alexander Shand's Moriori-language texts (Journal of the Polynesian Society 5, 1896).

Writes source-pairs.jsonl + pages/ + meta.json for freeze_stratum.py. Inputs in --inputs:
the Stanford Google Books scan (journalpolynesi05zgoog.pdf, saved as g_z.pdf) and the three
University of Auckland JPS HTML chapters (via Wayback Machine). Printed pages carrying a
NOTES block or footnote (89, 198, 200, 205, 208) are excluded: the edition moves notes to
the chapter end, so their page text would not match the image.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from l99_rarotonga_jps_iro import extract_part_pages, render_pdf_page, sha256_bytes, sha256_file

SOURCE_ID = "jps-moriori-shand-1896"
STRATUM_ID = "L107"
SCAN = "g_z.pdf"
SCAN_SHA256_PREFIX = "bf519fda3afc803a"
# (html file, JPS wid, {printed page: PDF page})
PARTS = [
    ("v5_p73-91.html", 331, {82: 99, 83: 100, 84: 101, 85: 102, 86: 103, 87: 104, 88: 105}),
    ("v5_p131-141.html", 378, {136: 155, 137: 156, 138: 157}),
    ("v5_p105-211.html", 388, {199: 224, 204: 229, 210: 235}),
]
# Some chapters mark page breaks as an image-popup link instead of the plain span.
LINK_BREAK = re.compile(r'<span class="pagebreak">\s*<a id="pagebreak_(\d+)".*?</a>\s*</span>', re.S)


def stage(inputs: Path, out: Path) -> None:
    scan = inputs / SCAN
    if not sha256_file(scan).startswith(SCAN_SHA256_PREFIX):
        raise ValueError("scan SHA-256 mismatch")
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True)
    rows = []
    for html_name, wid, pages in PARTS:
        raw = (inputs / html_name).read_text(encoding="utf-8", errors="replace")
        normalized = out / html_name
        normalized.write_text(LINK_BREAK.sub(r'<span class="pagebreak" id="n\1">x</span>', raw), encoding="utf-8")
        text_by_page = extract_part_pages(normalized)
        normalized.unlink()
        for printed, pdf_page in pages.items():
            text = text_by_page[printed]
            page_id = f"v5_p{printed:03d}"
            png = pages_dir / f"{SOURCE_ID}__{page_id}.png"
            width, height = render_pdf_page(scan, pdf_page, png)
            data = (text + "\n").encode("utf-8")
            png.with_suffix(".txt").write_bytes(data)
            url = f"https://www.jps.auckland.ac.nz/document/?wid={wid}"
            rows.append({
                "collection": (
                    "Alexander Shand, The Moriori People of the Chatham Islands, Journal of the "
                    "Polynesian Society 5 (1896), pp. 82-88, 136-138, 199, 204, 210 (University of "
                    "Auckland JPS digital edition via Wayback Machine; Stanford/Google Books scan "
                    "journalpolynesi05zgoog)"
                ),
                "contamination": (
                    "Public 1896 journal print and public digital edition. Pinned CHURRO-DS audit "
                    "in l107-moriori-shand-churro-audit.json."
                ),
                "convention": (
                    "Body text, headings and verse; running heads and page numbers excluded; "
                    "superscript note numbers inline as digits, as in the edition; printed macrons "
                    "and breves preserved; NFC. Page 199 ends with a few lines of Maori."
                ),
                "edition_url": url,
                "era": "late 19th century (1896)",
                "height": height,
                "image_sha256": sha256_file(png),
                "item_url": f"{url}#n{printed}",
                "kind": "print",
                "language": "Moriori",
                "licence": (
                    "Public domain print (1896); University of Auckland JPS digital edition; "
                    "Google Books scan via Internet Archive; publish_image=false."
                ),
                "licence_permits_images": True,
                "page_id": page_id,
                "publish_image": False,
                "script": "Latn",
                "source": SOURCE_ID,
                "stratum": STRATUM_ID,
                "tier": 3,
                "truth_chars": len(text),
                "truth_sha256": sha256_bytes(data),
                "width": width,
            })
    (out / "source-pairs.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
    )
    chars = sum(r["truth_chars"] for r in rows)
    meta = {
        "churro_audit": {
            "identifiers": r"moriori|chatham islands|alexander shand|polynesian society",
            "language": "Maori",
            "require_heldout_perceptual": True,
            "extra_image_sha256": [sha256_file(scan)],
        },
        "gt_review": {
            "gt_origin": "external-human-unreviewed",
            "script": Path(__file__).name,
            "host": "www.jps.auckland.ac.nz",
            "url_field": "item_url",
            "publisher": (
                "University of Auckland Library JPS Digital Archive (retrieved via Wayback Machine): "
                "Alexander Shand, The Moriori People of the Chatham Islands, JPS 5 (1896)"
            ),
            "review_evidence": (
                f"{len(rows)} Moriori-language pages ({chars} chars), printed pp. 82-88, 136-138, 199, "
                "204, 210 of JPS vol. 5; 200 DPI grayscale renders of the uncut 600 DPI Google Books "
                "scan journalpolynesi05zgoog (the Internet Archive's own 1896_5 scan is clipped at the "
                "gutter and was not used). Page boundaries viewed against the images; text extracted "
                "deterministically by l107_moriori_jps_shand.py and not edited. Pages 89, 198, 200, "
                "205, 208 excluded for note blocks."
            ),
        },
        "register": {
            "region": "oceania",
            "era": "1750_1900",
            "period_detail": "1896",
            "medium": "print",
            "script": "Latin",
            "languages": "Moriori",
            "kind": "Single-column journal print (traditional narrative & chants)",
            "corpus": "extension",
            "countries": ["NZ"],
            "lat": -43.95,
            "lon": -176.55,
            "place": "Chatham Islands (published Wellington, New Zealand)",
            "precision": "regional_anchor",
            "basis": "Alexander Shand's Moriori-language traditions, Journal of the Polynesian Society 5 (1896).",
        },
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(len(rows), "pages", chars, "chars")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    stage(args.inputs, args.out)
