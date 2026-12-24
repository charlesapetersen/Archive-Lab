#!/usr/bin/env python3
"""Stage 16 pages of Gellert, *Nábožné Písně*, tr. Samuel Čerňanský (Pressburg, 1787).

Source: the SSPT1 ground-truth set (Zenodo record 11218527), PAGE XML status GT, human transcription without
a documented review. Fixed, non-text selection: every page of this book in the set (PDF pages 154-169).
Images are the PDF's embedded page JPEGs, unaltered; PDF page n pairs with XML page index n-1.
"""
import argparse
import hashlib
from pathlib import Path
import re
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

import common as corpus

STRATUM = "L135"
SOURCE = "sk-sspt1-gellert-1787"
PAGES = range(154, 170)
ZIP_MD5 = {"page.zip": "c909a2687cf139528c0d2007896a5a92", "SSPT1.pdf.zip": "f5ffbda81850afb2049dc3b6c5fdd066"}
RECORD = "https://zenodo.org/records/11218527"

CONTAMINATION = ("CHURRO-DS (release cbeaba69) holds these pages in its `slovensky` subset, taken from this same "
                 "SSPT1 deposit (train 14 pages, test 2 pages); exclude CHURRO-3B (churro) and every CHURRO-DS-tr"
                 "ained model, and Transkribus model 78289, which was also trained on the set.")


def page_text(xml_bytes: bytes) -> str:
    root = ET.fromstring(xml_bytes)
    ns = {"p": root.tag.split("}")[0][1:]}
    meta = root.find(".//p:TranskribusMetadata", ns)
    if meta is None or meta.get("status") != "GT":
        raise ValueError("Page is not marked GT")

    def order(element: ET.Element) -> int:
        match = re.search(r"readingOrder \{index:(\d+);", element.get("custom", ""))
        if not match:
            raise ValueError(f"No reading order on {element.get('id')}")
        return int(match.group(1))

    lines = []
    for region in sorted(root.findall("./p:Page/p:TextRegion", ns), key=order):
        for line in sorted(region.findall("p:TextLine", ns), key=order):
            text = line.findtext("p:TextEquiv/p:Unicode", "", ns).strip()
            if text:
                lines.append(text)
    return unicodedata.normalize("NFC", "\n".join(lines))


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
            rows.append({
                "stratum": STRATUM,
                "track": "depth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "source_reference": f"SSPT1 page.zip:{xml_name}",
                "source_metadata_sha256": hashlib.sha256(xml_bytes).hexdigest(),
                "collection": "C. F. Gellert, Nábožné Písně, tr. Samuel Čerňanský (w Prešporku: F. A. Patzko, 1787)",
                "language": "Czech",
                "script": "Latn",
                "era": "1787 (late 18c Schwabacher / Fraktur)",
                "document_date": "1787",
                "document_type": "printed hymnal",
                "publication_city": "Pressburg (Bratislava)",
                "publication_country": "Slovakia",
                "kind": "late 18c Czech Schwabacher/Fraktur printed hymn book",
                "item_url": RECORD,
                "image_url": f"{RECORD}/files/SSPT1.pdf.zip",
                "reference_url": f"{RECORD}/files/page.zip",
                "licence": "SSPT1 (Katuščák et al., 2024): record metadata says CC BY 4.0, its description also "
                           "says CC BY-NC-SA. The 1787 edition is public domain.",
                "licence_permits_images": True,
                "publish_image": False,
                "convention": "Line-level diplomatic transcription in print order: long s and print spelling kept, "
                              "German tune headings included, '/' marks as printed. Signature marks and catchwords "
                              "are transcribed on some pages and not others. NFC.",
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
