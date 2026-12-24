#!/usr/bin/env python3
"""Stage 11 pages of *Obzor*, Daniel G. Lichard's Slovak periodical (Skalica, 1866).

Source: the SSPT1 ground-truth set (Zenodo record 11218527), PAGE XML status GT, human transcription without
a documented review. Fixed, non-text selection: every distinct Obzor page in the set (PDF pages 209-211 and
260-267; p479 repeats the p267 title page). Images are the PDF's embedded page JPEGs, unaltered; PDF page n
pairs with XML page index n-1, checked against the XML image dimensions.
"""
import argparse
import hashlib
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

import common as corpus
from l135_cs_sspt1_gellert import RECORD, ZIP_MD5, page_text

STRATUM = "N172"
SOURCE = "sk-sspt1-obzor-1866"
PAGES = (*range(209, 212), *range(260, 268))

CONTAMINATION = ("CHURRO-DS (release cbeaba69) holds these pages in its `slovensky` subset, taken from this same "
                 "SSPT1 deposit (train split, all 11 pages); exclude CHURRO-3B (churro) and every CHURRO-DS-train"
                 "ed model, and Transkribus model 78289, which was also trained on the set.")


def stage(download_dir: Path, out_dir: Path) -> None:
    for name, expected in ZIP_MD5.items():
        with (download_dir / name).open("rb") as handle:
            if hashlib.file_digest(handle, "md5").hexdigest() != expected:
                raise ValueError(f"{name} does not match the Zenodo checksum")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(download_dir / "page.zip") as xml_zip:
        with zipfile.ZipFile(download_dir / "SSPT1.pdf.zip") as pdf_zip:
            pdf_name, = [n for n in pdf_zip.namelist() if n.lower().endswith(".pdf") and "__MACOSX" not in n]
            pdf = Path(pdf_zip.extract(pdf_name, tmp))
        for idx, number in enumerate(PAGES, 1):
            xml_name, = [n for n in xml_zip.namelist()
                         if re.search(rf"(^|/)2386879_{number - 1:04d}_[^/]*\.xml$", n) and "__MACOSX" not in n]
            xml_bytes = xml_zip.read(xml_name)
            truth = page_text(xml_bytes)
            if not truth:
                raise ValueError(f"p{number}: empty transcription")
            pid = f"p{number:03d}"
            image = pages_dir / f"{SOURCE}__{pid}.jpg"
            jpeg, = corpus.pdf_extract_jpegs(pdf, number)
            image.write_bytes(jpeg)
            text = pages_dir / f"{SOURCE}__{pid}.txt"
            text.write_bytes((truth + "\n").encode("utf-8"))
            with Image.open(image) as im:
                width, height = im.size
            page = ET.fromstring(xml_bytes).find("{*}Page")
            if (width, height) != (int(page.get("imageWidth")), int(page.get("imageHeight"))):
                raise ValueError(f"p{number}: image size does not match its PAGE XML")
            rows.append({
                "stratum": STRATUM,
                "track": "depth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "source_reference": f"SSPT1 page.zip:{xml_name}",
                "source_metadata_sha256": hashlib.sha256(xml_bytes).hexdigest(),
                "collection": "Obzor: Noviny pre hospodárstvo, remeslo a domáci život, "
                              "ed. Daniel G. Lichard (V Skalici, 1866)",
                "language": "Slovak",
                "script": "Latn",
                "era": "1866 (19c Antiqua periodical)",
                "document_date": "1866",
                "document_type": "newspaper",
                "publication_city": "Skalica",
                "publication_country": "Slovakia",
                "kind": "1866 Slovak economic periodical: two-column pages, masthead, title page and annual index",
                "item_url": f"{RECORD}?member=Obzor_1866",
                "image_url": f"{RECORD}/files/SSPT1.pdf.zip",
                "reference_url": f"{RECORD}/files/page.zip",
                "licence": "SSPT1 (Katuščák et al., 2024): record metadata says CC BY 4.0, its description also "
                           "says CC BY-NC-SA. The 1866 periodical is public domain.",
                "licence_permits_images": True,
                "publish_image": False,
                "convention": "Line-level diplomatic transcription in PAGE region reading order: period spelling "
                              "(both w and v) and end-of-line hyphenation kept. NFC.",
                "contamination": CONTAMINATION,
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
    ap.add_argument("download_dir", type=Path, help="the two Zenodo zips: page.zip, SSPT1.pdf.zip")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.download_dir, args.out_dir)


if __name__ == "__main__":
    main()
