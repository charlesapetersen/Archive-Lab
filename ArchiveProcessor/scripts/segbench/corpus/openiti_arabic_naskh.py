"""Stage the fixed MAKHZAN Mashriqi naskh manuscript draw from the pinned Zenodo release."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import tempfile
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

from openiti_indo_persian import read_page
from openiti_ottoman_nesih import ARCHIVE_NAME, METADATA_MD5, digest, validate_alto_layout
from openiti_urdu_kitabat import RECORD, ZIP_SHA256

# Doc ID -> (work slug, pages). Short non-canonical works, at most three pages each.
DRAW = {
    "3182": ("tadhkira-muazzamiyya", ("748793", "748794")),
    "3195": ("juz-man-ismuhu-shuba", ("750351",)),
    "3201": ("hawadith-zawmiyya", ("751169",)),
    "3207": ("ghayat-al-matlub", ("752392",)),
    "3209": ("qissat-jawdar", ("752953", "752956")),
    "3210": ("jurar-sawafir", ("752731",)),
    "3223": ("nukat-ziraf", ("755441",)),
    "3343": ("faraid-al-qalaid", ("773149",)),
    "3344": ("majmua-or-quart-98", ("773239", "773240")),
    "3345": ("kashf-al-rayb", ("773359", "773360")),
    "3348": ("jala-al-sada", ("773868", "773869")),
    "3353": ("wajiz-al-nizam", ("774887", "774888", "774889")),
    "3361": ("mabahij-al-ikhwan", ("775713",)),
    "3362": ("risala-fi-ilm-al-angham", ("775745", "775748")),
    "3385": ("tarif-bil-mustalah", ("779155",)),
    "3387": ("jami-lil-ashya", ("779225",)),
    "3408": ("riyad-al-mustataba", ("784582", "784583")),
}
CONVENTION = (
    "Transcribe the main text block of this Arabic manuscript page in Arabic script, "
    "one manuscript line per line, top to bottom, following the publisher's orthography. "
    "Do not transcribe marginal notes, text on a facing page, folio numbers, stamps, "
    "library labels or other marks outside the main text. "
    "Whitespace and Unicode NFC are normalized."
)
CONTAMINATION = (
    "Public OpenITI MAKHZAN v2026.1.2. Exclude all OpenITI/MAKHZAN-trained readers (including "
    "OpenITI Kraken Arabic manuscript models) and their descendants unless provenance "
    "establishes source disjointness."
)


def stage(archive_path: Path, metadata_path: Path, output: Path, stratum: str) -> None:
    with archive_path.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != ZIP_SHA256:
            raise ValueError("Archive checksum does not match MAKHZAN v2026.1.2")
        handle.seek(0)
        with zipfile.ZipFile(handle) as archive:
            stage_verified(archive, metadata_path, output, stratum)


def stage_verified(archive: zipfile.ZipFile, metadata_path: Path, output: Path, stratum: str) -> None:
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
        for doc_id, (work, parts) in DRAW.items():
            source = f"openiti-makhzan-{work}"
            doc_zip = f"Doc{doc_id}.zip"
            with zipfile.ZipFile(io.BytesIO(archive.read(doc_zip))) as document:
                members = set(document.namelist())
                for slot, part in enumerate(parts, 1):
                    page_id = f"{doc_id}_{part}"
                    metadata = rows_by_page[(doc_id, part)]
                    if (
                        metadata["Language"] != "Arabic"
                        or metadata["Script"] != "naskh"
                        or metadata["Transcription Layer Name"] != "manual"
                        or metadata["Category"] not in {"clean; once vetted", "clean; twice vetted"}
                        or not metadata["Transcription"]
                    ):
                        raise ValueError(f"{page_id}: unexpected release metadata")
                    date = metadata["Volume Date"]

                    xml_name = f"{page_id}.xml"
                    img_name = next(n for n in (f"{page_id}.jpg", f"{page_id}.png") if n in members)
                    xml = document.read(xml_name)
                    validate_alto_layout(xml, img_name)
                    dimensions, text, line_count = read_page(xml, img_name)
                    if line_count != int(metadata["Total Lines Count"]) or line_count != int(
                        metadata["Transcribed Lines Count"]
                    ):
                        raise ValueError(f"{page_id}: incomplete ALTO lines")
                    raw = document.read(img_name)
                    with Image.open(io.BytesIO(raw)) as image:
                        if image.size != dimensions:
                            raise ValueError(f"{page_id}: ALTO and scan dimensions disagree")
                        image.verify()
                    if not any("ARABIC" in unicodedata.name(c, "") for c in text if c.isalpha()):
                        raise ValueError(f"{page_id}: no Arabic-script letters")

                    stem = pages / f"{source}__{page_id}"
                    truth = (text + "\n").encode("utf-8")
                    stem.with_suffix(Path(img_name).suffix).write_bytes(raw)
                    stem.with_suffix(".txt").write_bytes(truth)
                    call_number = metadata["Call No"]
                    rows.append(dict(
                        stratum=stratum,
                        source=source,
                        page_id=page_id,
                        source_page=slot,
                        collection=f'OpenITI MAKHZAN — {metadata["Title of Text"]} ({call_number})',
                        language="Arabic",
                        script="Arab",
                        era="13th–18th century",
                        document_date=date,
                        document_type="Mashriqi Naskh scholarly manuscript",
                        kind="Mashriqi Naskh scholarly manuscript",
                        item_url=metadata["Public Link"] or f"https://escriptorium.openiti.org/document/{doc_id}/",
                        reference_url=RECORD,
                        source_archive=ARCHIVE_NAME,
                        source_archive_sha256=ZIP_SHA256,
                        source_doc_zip=doc_zip,
                        source_image_member=img_name,
                        source_alto_member=xml_name,
                        source_alto_sha256=digest(xml),
                        transcription_layer=metadata["Transcription Layer Name"],
                        transcriber=metadata["Transcription"],
                        vetting=metadata["Vetting"],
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


def read_page(xml: bytes, image_name: str):
    """Page size, text and line count; unlike read_alto, takes JPEG scans and rejects a missing CONTENT."""
    root = ElementTree.fromstring(xml)
    if root.findtext(".//{*}sourceImageInformation/{*}fileName") != image_name:
        raise ValueError(f"{image_name}: ALTO source filename does not identify this image")
    page = root.find("./{*}Layout/{*}Page")
    lines = []
    for line in page.findall(".//{*}TextLine"):
        words = [string.attrib["CONTENT"] for string in line.findall("./{*}String")]
        text = " ".join(" ".join(words).split())
        if not text:
            raise ValueError(f"{image_name}: empty TextLine")
        lines.append((int(line.attrib.get("VPOS", "0")), text))
    lines.sort(key=lambda item: item[0])
    text = unicodedata.normalize("NFC", "\n".join(t for _, t in lines))
    return (int(page.attrib["WIDTH"]), int(page.attrib["HEIGHT"])), text, len(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.archive, args.metadata, args.output, args.stratum)
