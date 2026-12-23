#!/usr/bin/env python3
"""Stage the pinned National Archives of Latvia presidential orders selection."""

import argparse
from hashlib import file_digest, md5
from pathlib import Path
import unicodedata

from pyarrow import parquet

import extension_manifest as ext


REVISION = "dfeb8e670fe1570b78f4a11647037ee9992c7ec8"
DEPOSIT = "https://huggingface.co/datasets/LatvijasNacionalaisArhivs/latvian-htr"
REFERENCE = f"{DEPOSIT}/blob/{REVISION}/README.md"
PARQUET_SHA256 = "ec20cd9d1f20e3d1f95e09b863b64e5068dd554db29ac6de2c545cbdd1a76913"
SCANS = frozenset(
    "0007 0008 0012 0013 0022 0023 0024 0051 0068 0069 0070 0071 0096 "
    "0097 0098 0099 0100 0104 0105 0106 0107 0111 0112 0118".split()
)
SOURCE = "lna-lvva-presidential-orders"
ARCHIVAL_UNIT = "LV_LVVA_F1303_US1_GV1"
CONVENTION = (
    "Original double-page scans. Publisher's exported PAGE XML line-order text, "
    "main-text-plus scope. Edit-distance scoring can count running matter or "
    "marginal marks outside the publisher's reference as insertions."
)
CONTAMINATION = (
    "Source deposit uses a train split with no independent holdout. Exclude ArchXAI Latvian "
    "HTR models, including Kansallisarkisto/latvian-large-handwritten, derivatives, and "
    "every reader known to have trained on this deposit or the same source pages. "
    "General-reader pretraining exposure is unknown."
)


def stage(deposit: Path, output: Path):
    with deposit.open("rb") as handle:
        if file_digest(handle, "sha256").hexdigest() != PARQUET_SHA256:
            raise ValueError("Parquet bytes differ from the pinned publisher deposit")

    columns = [
        "archival_reference", "image_number", "transkribus_page_id", "transcription_method",
        "transcription_status", "transcription_scope", "image_type", "language", "region_count",
        "line_count", "transcribed_line_count", "qc_issues", "image_md5", "mets_image_md5",
        "page_xml", "page_xml_md5", "image", "text",
    ]
    pages = []
    seen = set()
    for batch in parquet.ParquetFile(deposit).iter_batches(batch_size=4, columns=columns):
        for row in batch.to_pylist():
            number = row["image_number"]
            if row["archival_reference"] != ARCHIVAL_UNIT or number not in SCANS:
                continue
            if number in seen:
                raise ValueError(f"Duplicate publisher scan {number}")
            seen.add(number)
            if (
                row["transcription_method"] != "manual"
                or row["transcription_status"] != "GT"
                or row["transcription_scope"] != "main-text-plus"
                or row["language"] != "Latvian"
                or row["image_type"] != "double-page-spread"
                or row["region_count"] != 2
                or row["qc_issues"] != "xml_checksum"
            ):
                raise ValueError(f"Source metadata differs for scan {number}")
            image = row["image"]["bytes"]
            image_md5 = md5(image, usedforsecurity=False).hexdigest()
            xml_md5 = md5(row["page_xml"].encode("utf-8"), usedforsecurity=False).hexdigest()
            if image_md5 != row["image_md5"] or image_md5 != row["mets_image_md5"]:
                raise ValueError(f"Image checksum mismatch for scan {number}")
            if xml_md5 != row["page_xml_md5"]:
                raise ValueError(f"Released XML checksum mismatch for scan {number}")
            truth = row["text"]
            lines = truth.rstrip("\n").split("\n")
            if len(lines) != row["line_count"] or len(lines) != row["transcribed_line_count"]:
                raise ValueError(f"Inconsistent line counts for scan {number}")
            if any(not line.strip() for line in lines) or any(
                unicodedata.category(char) in {"Cc", "Co", "Cs"} or char == "\ufffd"
                for line in lines
                for char in line
            ):
                raise ValueError(f"Unexpected empty line or character in scan {number}")
            pages.append(ext.StagedPage(
                f"f1303-i1-u1-{number}", image, truth,
                {"scan_number": number, "publisher_page_id": row["transkribus_page_id"]},
            ))
    if seen != SCANS:
        raise ValueError(f"Missing publisher scans {sorted(SCANS - seen)}")

    return ext.stage_stratum(output, sorted(pages, key=lambda page: page.page_id), fields={
        "stratum": "N138",
        "source": SOURCE,
        "collection": "Presidential order books, Latvian State Historical Archives, F1303 I1 U1",
        "track": "breadth",
        "language": "Latvian",
        "script": "Latn",
        "era": "1922–1925",
        "document_date": "1922-11-07 / 1925-11-10 (volume catalogue)",
        "document_type": "handwritten administrative orders",
        "kind": "Interwar Latvian cursive in presidential order books",
        "item_url": "https://dom.lndb.lv/data/obj/1056787",
        "reference_url": REFERENCE,
        "licence": "National Archives of Latvia, CC BY 4.0 to the extent it holds rights.",
        "licence_permits_images": False,
        "convention": CONVENTION,
        "contamination": CONTAMINATION,
        "source_revision": REVISION,
        "source_parquet_sha256": PARQUET_SHA256,
    }, image_checks={"min_side": 1000}, normalize=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet", type=Path, help="Pinned publisher Parquet file")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.parquet, args.output)
