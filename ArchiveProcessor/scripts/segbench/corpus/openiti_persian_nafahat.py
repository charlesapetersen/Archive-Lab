"""Stage the fixed MAKHZAN Persian naskh draw (Jāmī, Nafaḥāt al-uns) from the pinned Zenodo release."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

from openiti_ottoman_nesih import ARCHIVE_NAME, METADATA_MD5, digest
from openiti_urdu_kitabat import RECORD, ZIP_SHA256

DOC_ID = "3624"
PARTS = tuple(str(part) for part in range(816058, 816068))
SOURCE = "openiti-makhzan-nafahat-al-uns-berlin-1478"
# The transcriber's uncertainty and gap notes; none is written on the manuscript page.
ANNOTATION = re.compile(r"\(؟\)|\[\.\.\.\]|\(\.\.\.\)")
CONVENTION = (
    "Transcribe the main text block of this Persian manuscript page in Arabic script, "
    "one manuscript line per line, in the publisher's line order, following the publisher's orthography. "
    "Do not transcribe marginalia, catchwords, folio numbers or stamps. "
    "The publisher's (؟) uncertainty notes and ellipsis gap markers are removed by a fixed rule; "
    "uncertain words stay as published. Whitespace and Unicode NFC are normalized."
)
CONTAMINATION = (
    "Public OpenITI MAKHZAN v2026.1.2. Exclude all OpenITI/MAKHZAN-trained readers and their "
    "descendants unless provenance establishes source disjointness. The work is a well-known prose "
    "classic with printed and electronic texts, so general-model pretraining exposure is plausible."
)


def strip_annotations(text: str) -> str:
    return "\n".join(" ".join(ANNOTATION.sub(" ", line).split()) for line in text.split("\n"))


def read_page(xml: bytes, image_name: str):
    """Page size, text and line count in the publisher's own line order.

    Three pages carry short overflow fragments as separate lines, so a sort by VPOS would move text.
    """
    root = ElementTree.fromstring(xml)
    if root.findtext(".//{*}sourceImageInformation/{*}fileName") != image_name:
        raise ValueError(f"{image_name}: ALTO source filename does not identify this image")
    if root.find(".//{*}ReadingOrder") is not None:
        raise ValueError(f"{image_name}: explicit ALTO reading order requires separate handling")
    page = root.find("./{*}Layout/{*}Page")
    lines = []
    for line in page.findall(".//{*}TextLine"):
        text = " ".join(" ".join(s.attrib["CONTENT"] for s in line.findall("./{*}String")).split())
        if not text:
            raise ValueError(f"{image_name}: empty TextLine")
        lines.append(text)
    text = unicodedata.normalize("NFC", "\n".join(lines))
    return (int(page.attrib["WIDTH"]), int(page.attrib["HEIGHT"])), text, len(lines)


def stage(archive_path: Path, metadata_path: Path, output: Path, stratum: str) -> None:
    with archive_path.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != ZIP_SHA256:
            raise ValueError("Archive checksum does not match MAKHZAN v2026.1.2")
        handle.seek(0)
        with zipfile.ZipFile(handle) as archive:
            document_bytes = archive.read(f"Doc{DOC_ID}.zip")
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
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        root = Path(scratch) / output.name
        pages = root / "pages"
        pages.mkdir(parents=True)
        rows = []
        with zipfile.ZipFile(io.BytesIO(document_bytes)) as document:
            for slot, part in enumerate(PARTS, 1):
                page_id = f"{DOC_ID}_{part}"
                metadata = rows_by_page[(DOC_ID, part)]
                if (
                    metadata["Language"] != "Persian"
                    or metadata["Script"] != "naskh"
                    or metadata["Category"] != "clean; twice vetted"
                    or metadata["Volume Date"] != "1478"
                ):
                    raise ValueError(f"{page_id}: unexpected release metadata")

                xml_name, img_name = f"{page_id}.xml", f"{page_id}.tif"
                xml = document.read(xml_name)
                dimensions, published, line_count = read_page(xml, img_name)
                if line_count != int(metadata["Total Lines Count"]) or line_count != int(
                    metadata["Transcribed Lines Count"]
                ):
                    raise ValueError(f"{page_id}: incomplete ALTO lines")
                text = strip_annotations(published)
                if not all(text.split("\n")) or set(text) & set("()[]؟"):
                    raise ValueError(f"{page_id}: annotation rule left an empty line or a mark")

                # PNG keeps the TIFF's decoded pixels in a format every reader accepts.
                buffer = io.BytesIO()
                with Image.open(io.BytesIO(document.read(img_name))) as image:
                    if image.size != dimensions:
                        raise ValueError(f"{page_id}: ALTO and scan dimensions disagree")
                    image.save(buffer, format="PNG")
                raw = buffer.getvalue()

                stem = pages / f"{SOURCE}__{page_id}"
                truth = (text + "\n").encode("utf-8")
                stem.with_suffix(".png").write_bytes(raw)
                stem.with_suffix(".txt").write_bytes(truth)
                rows.append(dict(
                    stratum=stratum,
                    source=SOURCE,
                    page_id=page_id,
                    source_page=slot,
                    collection=f'OpenITI MAKHZAN — {metadata["Title of Text"]} ({metadata["Call No"]})',
                    language="Persian",
                    script="Arab",
                    era="1478",
                    document_date=metadata["Volume Date"],
                    document_type="Persian Naskh manuscript codex",
                    kind="Persian Naskh manuscript codex",
                    item_url=metadata["Public Link"] or f"https://escriptorium.openiti.org/document/{DOC_ID}/",
                    reference_url=RECORD,
                    source_archive=ARCHIVE_NAME,
                    source_archive_sha256=ZIP_SHA256,
                    source_doc_zip=f"Doc{DOC_ID}.zip",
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
        root.rename(output)  # fails, rather than nesting, if another run already published here
        print(f"Staged {len(rows)} image/reference pairs for {stratum}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.archive, args.metadata, args.output, args.stratum)
