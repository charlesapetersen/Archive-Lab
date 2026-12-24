#!/usr/bin/env python3
"""Stage 27 Swedish 19th-century handwritten pages from the Riksarkivet Gothenburg Police Chamber set.

Source: Hugging Face Riksarkivet/goteborgs_poliskammare_fore_1900 (revision 9215043), Transkribus PAGE XML, CC0
(stated on Riksarkivet's data page). Volunteers typed about 800 pages by hand to train a model, which then read the
rest for them to proofread; every page naming a handwriting model is left out. Fixed, non-text selection: at least
10 lines and 300 characters, every line transcribed, no bracket or question-mark markers; then the pages a
quarter, half and three quarters through each volume's eligible file names (volumes with fewer than 3 are skipped).
"""
import argparse
import hashlib
from pathlib import Path
import re
import tarfile
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import common as corpus
from l135_cs_sspt1_gellert import page_text

STRATUM = "N183"
SOURCE = "sv-ra-gbg-police"
BASE = "https://huggingface.co/datasets/Riksarkivet/goteborgs_poliskammare_fore_1900"
REVISION = "92150439a702ac570ffa215b6c51b8271fa1158e"
PREFIX = "goteborgs_poliskammare_fore_1900"
ARCHIVES = {
    f"{PREFIX}_page_xmls_1.tar.gz": "c5aca19ee93f2a0b53bf3db9907e7f6094206cff9bbb20ffec99ba1a5311e3b0",
    f"{PREFIX}_page_xmls_2.tar.gz": "336cf89a506492efd171bf7cb155462d8a4cd5bba3feff677f9af163c65adda2",
    f"{PREFIX}_images_1.tar.gz": "1f9ee6581b33a7aa39faceacbdd7b1a05271ca9f80d36e606692b5283c37505f",
    f"{PREFIX}_images_2.tar.gz": "99469e915e3774342d505a0bba78887823f08aa3f9715ecc5b4208a46524a39e",
}

CONTAMINATION = ("Riksarkivet trains its own Swedish handwriting models on this collection: exclude Swedish Lion, "
                 "Swedish Lion Libre, trocr-base-handwritten-hist-swe-2 and the other HTRflow Riksarkivet models, "
                 "and the Transkribus Swedish Lion and 'Gothenburg police reports' models.")


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def eligible(xml: bytes) -> bool:
    root = ET.fromstring(xml)
    creator = root.findtext(".//{*}Creator", "")
    if re.search(r"PyLaia|model_id|htr_?id|HTR", creator, re.I):
        return False
    lines = [line.findtext("{*}TextEquiv/{*}Unicode", "").strip() for line in root.iter()
             if line.tag.endswith("}TextLine")]
    text = "\n".join(lines)
    return (len(lines) >= 10 and all(lines) and len(text) >= 300
            and not re.search(r"\?\?|\[|\]|\.\.\.|…|unclear|gap\b|¿", text)
            and not re.search(rb"(unclear|gap) \{", xml))


def members(download_dir: Path, kind: str):
    for index in (1, 2):
        with tarfile.open(download_dir / f"{PREFIX}_{kind}_{index}.tar.gz") as tar:
            for member in tar:
                if member.isfile():
                    yield nfc(Path(member.name).stem), tar, member


def select(download_dir: Path) -> list[tuple[str, bytes]]:
    volumes: dict[str, list[tuple[str, bytes]]] = {}
    for stem, tar, member in members(download_dir, "page_xmls"):
        if not member.name.endswith(".xml"):
            continue
        xml = tar.extractfile(member).read()
        if eligible(xml):
            volumes.setdefault(nfc(Path(member.name).parent.name), []).append((stem, xml))
    picks = []
    for volume in sorted(volumes):
        pages = sorted(volumes[volume])
        if len(pages) >= 3:
            picks.extend(pages[len(pages) * k // 4] for k in (1, 2, 3))
    return picks


def stage(download_dir: Path, out_dir: Path) -> None:
    for name, expected in ARCHIVES.items():
        with (download_dir / name).open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != expected:
                raise ValueError(f"{name} does not match the pinned checksum")
    picks = select(download_dir)
    wanted = {stem for stem, _ in picks}
    images = {}
    for stem, tar, member in members(download_dir, "images"):
        if stem in wanted:
            if stem in images:
                raise ValueError(f"two images named {stem}")
            images[stem] = tar.extractfile(member).read()
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for idx, (stem, xml) in enumerate(picks, 1):
        volume, image_code = stem.rsplit("__", 1)
        volume = volume.split("__", 1)[1].replace("__", " ").replace("_", " ").strip()
        years = re.findall(r"1[89]\d\d(?:[- ]1[89]\d\d)?", volume)
        date = years[-1].replace(" ", "-") if years else ""
        pid = image_code.replace("_", "-")
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        image.write_bytes(images[stem])
        truth = page_text(xml)
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        text.write_bytes((truth + "\n").encode("utf-8"))
        with Image.open(image) as im:
            width, height = im.size
            if im.format != "JPEG":
                raise ValueError(f"{stem}: not a JPEG")
        page = ET.fromstring(xml).find("{*}Page")
        if (width, height) != (int(page.get("imageWidth")), int(page.get("imageHeight"))):
            raise ValueError(f"{stem}: image size does not match its PAGE XML")
        rows.append({
            "stratum": STRATUM,
            "track": "depth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": idx,
            "source_reference": f"page_xmls:{stem}.xml",
            "source_metadata_sha256": hashlib.sha256(xml).hexdigest(),
            "collection": f"Gothenburg Police Chamber {volume}",
            "language": "Swedish",
            "script": "Latn",
            "era": "19c Swedish cursive (1868-1900)",
            "document_date": date,
            "document_type": "manuscript police report books and registers",
            "publication_city": "",
            "publication_country": "Sweden",
            "kind": "Gothenburg Police Chamber and detective department books",
            "item_url": f"{BASE}/tree/{REVISION}",
            "image_url": f"{BASE}/resolve/{REVISION}/data/images/{PREFIX}_images_1.tar.gz",
            "reference_url": f"{BASE}/resolve/{REVISION}/data/page_xmls/{PREFIX}_page_xmls_1.tar.gz",
            "licence": "CC0 (Riksarkivet data page); scans are not republished by this benchmark.",
            "licence_permits_images": False,
            "publish_image": False,
            "convention": "Line-level diplomatic transcription in Transkribus region and line reading order; "
                          "period spelling kept. NFC.",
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
    ap.add_argument("download_dir", type=Path, help="the four tar.gz files from the deposit")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.download_dir, args.out_dir)


if __name__ == "__main__":
    main()
