#!/usr/bin/env python3
"""Stage 27 Swedish handwritten openings from the Riksarkivet Witch Commission ground-truth set.

Source: Hugging Face Riksarkivet/trolldomskommissionen_seg (revision eb3c9a2), Transkribus PAGE XML. Fixed,
non-text selection: pages marked GT whose metadata names no handwriting model (no prefill to correct), every
line transcribed, no bracket or question-mark markers, at least 10 lines and 300 characters; then the middle
eligible page of each volume by file name. Images are the published JPEG bytes (stored under a .tif name).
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

STRATUM = "N181"
SOURCE = "sv-ra-trolldom"
BASE = "https://huggingface.co/datasets/Riksarkivet/trolldomskommissionen_seg"
REVISION = "eb3c9a269880aa3ab07d9e7fdeb84c6cbeb1068f"
ARCHIVES = {
    "trolldomskommissionen_seg_page_xmls_1.tar.gz": "93bf1db01dd04e60c7ee317fac81c6a3dd0d468926402ad2a501906595dc00ca",
    "trolldomskommissionen_seg_page_xmls_2.tar.gz": "70d6a7cb798efed7b14804374078d0485bb12baa4537e10fb3a8959ae76b60c5",
    "trolldomskommissionen_seg_images_1.tar.gz": "b0c951435a8aaffc83fce889712aa18bc5a698eb493914fe285dabb42d6a85a0",
    "trolldomskommissionen_seg_images_2.tar.gz": "011b3ec563cba97143f9362265f0f7cca73b622dc8d8344a36820a9ca8bf1277",
}

CONTAMINATION = ("Riksarkivet trains its own Swedish handwriting models on this collection: exclude Swedish Lion, "
                 "Swedish Lion Libre, trocr-base-handwritten-hist-swe-2 and the other HTRflow Riksarkivet models, "
                 "and the Transkribus Swedish Lion and 'Witch trials in Sweden' models.")


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def eligible(xml: bytes) -> bool:
    root = ET.fromstring(xml)
    meta = root.find(".//{*}TranskribusMetadata")
    creator = root.findtext(".//{*}Creator", "")
    if meta is None or meta.get("status") != "GT" or re.search(r"PyLaia|model_id|htr_?id|HTR", creator, re.I):
        return False
    lines = [line.findtext("{*}TextEquiv/{*}Unicode", "").strip() for line in root.iter()
             if line.tag.endswith("}TextLine")]
    text = "\n".join(lines)
    return (len(lines) >= 10 and all(lines) and len(text) >= 300
            and not re.search(r"\?\?|\[|\]|\.\.\.|…|unclear|gap\b|¿", text)
            and not re.search(rb"(unclear|gap) \{", xml))


def members(download_dir: Path, kind: str):
    for index in (1, 2):
        with tarfile.open(download_dir / f"trolldomskommissionen_seg_{kind}_{index}.tar.gz") as tar:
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
        picks.append(pages[len(pages) // 2])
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
        volume, code = stem.rsplit("__", 1)
        volume = volume.replace("__", ". ").replace("_", " ").strip()
        years = re.findall(r"1[5-8]\d\d(?:-(?:1[5-8]\d\d|tal))?", volume)
        date = years[-1] if years else ""
        pid = code.lower().replace("_", "-")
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
            "collection": volume,
            "language": "Swedish",
            "script": "Latn",
            "era": "16c-18c Swedish cursive (mostly 1670s)",
            "document_date": date,
            "document_type": "manuscript court and commission records",
            "publication_city": "",
            "publication_country": "Sweden",
            "kind": "Swedish witch-trial court and commission records, mostly two-page openings",
            "item_url": f"{BASE}/tree/{REVISION}",
            "image_url": f"{BASE}/resolve/{REVISION}/trolldomskommissionen_seg_images_1.tar.gz",
            "reference_url": f"{BASE}/resolve/{REVISION}/trolldomskommissionen_seg_page_xmls_1.tar.gz",
            "licence": "No licence or dataset card on the Riksarkivet deposit; scholarly evaluation use only, "
                       "not redistributed.",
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
