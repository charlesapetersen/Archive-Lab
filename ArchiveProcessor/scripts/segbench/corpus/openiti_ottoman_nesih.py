"""Stage the fixed MAKHZAN Ottoman Nesih draw from the pinned Zenodo release."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import shutil
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

from openiti_urdu_kitabat import RECORD, ZIP_SHA256, read_alto

METADATA_MD5 = "26e448803e90274a228ebee2a9df7e96"
ARCHIVE_NAME = "OpenITI-Makhzan_Data_2026-1-2.zip"
DRAW = {
    "2937": ("manafi-al-nas", ("597931", "597932", "597933", "597934", "597935")),
    "3263": ("revnak-i-bustan", ("759619", "759655", "759693", "759753", "759803")),
    "3601": ("darusselam-baghdad", ("812052",)),
}
CONVENTION = (
    "Transcribe the Ottoman Turkish Nesih manuscript text in original Arabic script "
    "using the publisher's ALTO line order, which is top to bottom for this draw. "
    "Follow the publisher's transcription scope and orthography. "
    "Ignore modern foliation and other marks outside the transcribed text. "
    "Whitespace and Unicode NFC are normalized."
)
CONTAMINATION = (
    "Public OpenITI MAKHZAN v2026.1.2, with derivative Ottoman line datasets. "
    "Exclude all OpenITI/MAKHZAN-trained models, including gusta-bib/ottoman-htr, "
    "RikaOCR derivatives, Kutlu24 Ottoman Manuscript HTR, and ottomannlp/azra-1-mini-0.8b "
    "unless provenance establishes source disjointness for that model."
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_alto_layout(xml: bytes, image_name: str) -> None:
    root = ElementTree.fromstring(xml)
    source_image = root.findtext(".//{*}sourceImageInformation/{*}fileName") or ""
    if Path(source_image).name != image_name:
        raise ValueError(f"{image_name}: ALTO source filename does not identify this image")
    if root.find(".//{*}ReadingOrder") is not None:
        raise ValueError(f"{image_name}: explicit ALTO reading order requires separate handling")
    lines = root.findall(".//{*}Page//{*}TextLine")
    positions = [int(line.attrib["VPOS"]) for line in lines]
    if not positions or any(left >= right for left, right in zip(positions, positions[1:])):
        raise ValueError(f"{image_name}: ALTO line sequence is not strictly top to bottom")


def stage(archive_path: Path, metadata_path: Path, output: Path, stratum: str) -> None:
    with archive_path.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != ZIP_SHA256:
            raise ValueError("Archive checksum does not match MAKHZAN v2026.1.2")
    metadata_bytes = metadata_path.read_bytes()
    if hashlib.md5(metadata_bytes, usedforsecurity=False).hexdigest() != METADATA_MD5:
        raise ValueError("Metadata checksum does not match MAKHZAN v2026.1.2")
    rows_by_page = {
        (row["Doc ID"], row["Doc Part ID"]): row
        for row in csv.DictReader(io.StringIO(metadata_bytes.decode("utf-8-sig")), delimiter="\t")
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch, zipfile.ZipFile(archive_path) as archive:
        root = Path(scratch) / output.name
        pages = root / "pages"
        pages.mkdir(parents=True)
        rows = []
        for doc_id, (work, parts) in DRAW.items():
            source = f"openiti-makhzan-{work}"
            doc_zip = f"Doc{doc_id}.zip"
            with zipfile.ZipFile(io.BytesIO(archive.read(doc_zip))) as document:
                for slot, part in enumerate(parts, 1):
                    page_id = f"{doc_id}_{part}"
                    metadata = rows_by_page[(doc_id, part)]
                    if (
                        metadata["Language"] != "Ottoman Turkish"
                        or metadata["Script"] != "naskh"
                        or metadata["Transcription Layer Name"] != "manual"
                        or metadata["Category"] != "clean; once vetted"
                        or not metadata["Transcription"]
                        or not 1600 <= int(metadata["Volume Date"]) <= 1700
                    ):
                        raise ValueError(f"{page_id}: unexpected release metadata")

                    xml_name = f"{page_id}.xml"
                    img_name = f"{page_id}.png"
                    xml = document.read(xml_name)
                    validate_alto_layout(xml, img_name)
                    xml_tmp = Path(scratch) / xml_name
                    xml_tmp.write_bytes(xml)
                    dimensions, text, line_count = read_alto(xml_tmp)
                    if line_count != int(metadata["Total Lines Count"]) or line_count != int(
                        metadata["Transcribed Lines Count"]
                    ):
                        raise ValueError(f"{page_id}: incomplete ALTO lines")
                    raw = document.read(img_name)
                    with Image.open(io.BytesIO(raw)) as image:
                        if image.size != dimensions or image.format != "PNG":
                            raise ValueError(f"{page_id}: ALTO and scan dimensions or format disagree")
                        image.verify()
                    if not any("ARABIC" in unicodedata.name(char, "") for char in text if char.isalpha()):
                        raise ValueError(f"{page_id}: no Arabic-script letters")

                    stem = pages / f"{source}__{page_id}"
                    truth = (text + "\n").encode("utf-8")
                    stem.with_suffix(".png").write_bytes(raw)
                    stem.with_suffix(".txt").write_bytes(truth)
                    rows.append(dict(
                        stratum=stratum,
                        source=source,
                        page_id=page_id,
                        source_page=slot,
                        collection=f'OpenITI MAKHZAN — {metadata["Title of Text"]} ({metadata["Call No"]})',
                        language="Ottoman Turkish",
                        script="Arab",
                        era="1600–1700",
                        document_date=metadata["Volume Date"],
                        document_type="Ottoman Nesih manuscript bookhand",
                        kind="Ottoman Nesih manuscript bookhand",
                        item_url=RECORD,
                        reference_url=RECORD,
                        source_archive=ARCHIVE_NAME,
                        source_archive_sha256=ZIP_SHA256,
                        source_doc_zip=doc_zip,
                        source_image_member=img_name,
                        source_alto_member=xml_name,
                        source_alto_sha256=digest(xml),
                        transcription_layer=metadata["Transcription Layer Name"],
                        licence="OpenITI MAKHZAN v2026.1.2 (CC BY-NC-SA 4.0).",
                        convention=CONVENTION,
                        contamination=CONTAMINATION,
                        publish_image=False,
                        licence_permits_images=True,
                        track="breadth",
                        width=dimensions[0],
                        height=dimensions[1],
                        truth_lines=line_count,
                        image_sha256=digest(raw),
                        truth_sha256=digest(truth),
                        truth_chars=len(text),
                    ))

        (root / "source-pairs.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
            encoding="utf-8",
        )
        shutil.move(root, output)
        print(f"Staged {len(rows)} image/reference pairs for {stratum}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.archive, args.metadata, args.output, args.stratum)
