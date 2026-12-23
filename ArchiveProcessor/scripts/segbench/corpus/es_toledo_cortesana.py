#!/usr/bin/env python3
"""Stage the Toledo municipal archive's published cortesana scan and edition pairs."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

import extension_manifest as ext

EDITION_URL = "https://www.toledo.es/toledo-siempre/laminario-de-documentos-con-sus-transcripciones/"
FILES_URL = "https://www.toledo.es/wp-content/uploads/2018/07/"
# Date in the publisher's index, digital-copy PDF SHA-256, transcription PDF SHA-256.
DRAW = (
    ("1467-04-15",
     "574507913f1a11500fe6cae1557b47da767d6168b8c57061f0429d6f304442b1",
     "3516636b950c57e53c3ccb2d79b487b4b25c445167f2926311330d3682136f54"),
    ("1475-06-05",
     "7fa4bfe9fa3fb792effbbcf4a10d047579e461e068b1d69c7c687454022c23e4",
     "ed7452e85d4e7cc772e809d786954df3c555fdf63af9cd8f4a18bde8481366d9"),
    ("1475-08-25",
     "f3dd558fbe5696a07d09ba6758577dffe95e8ebb3f06032e86fb9f5da0bb1ca6",
     "7717fe3fd812796a2aeb1bc358047a2d8970b1e7b42c8977a8bceea1ce7ef927"),
    ("1477-07-03",
     "fcfe9628edd07f5dccd5b018e34a9aa0729d2c849f804c823c1bb5aa9f2e393a",
     "1b46553397bc7e6860205fe6fb1a3a298794f5ac6cda85d33d7088d0744e4212"),
    ("1477-08-22",
     "d23a84b3dbe0b67859d2b2eab3ebdd27d117295ddde18c3ed2b17dc7ce5ef742",
     "c26d890ecac3ad2b935d39f0f6b31ccd99ea7694020dd9a5ded295e47beb0e15"),
    ("1478-05-04",
     "8899b5c91d1383781373cbacb61ce05c0dcc63aaa31676dcea7a134320f85fab",
     "091e45be46bdf60ba705c03e2dbb2e774f30f49b9051f19bb274f7133e8a50c2"),
    ("1481-02-26",
     "6f0e6701e3eaa2ac529057f8ffc81fb97e918552de474ea405ccbe14eccb0ec7",
     "ba6da640fcd82e4a2e9833c5d637d763d7d474318854055454a1acf4f1073fae"),
    ("1481-10-27",
     "20f5fd6308efa22d90db2f33968831a004dee62920ecdd29df4923c50a9bcc3d",
     "f548f71bb84a22f0e18eb4a44e1a116f76309eacc9dff6ec51e16db8427f475a"),
    ("1482-08-10",
     "6e9f64325133ba0694099088f94cfd1b7e35b50b35f745e6a83d9fd89d05eb8d",
     "9f0069e49141967e150d04e857b9dd7ea10724d34b9741089b66c2135934d110"),
    ("1482-12-15",
     "ba89763f634dd4a4e625aee7f7625e92723153c0fc15df8dea76f94d532fde2c",
     "cdd388c0ab8df0aaad6914fe15d33bccc8adf4868fd0888c9a8f64639400a1fa"),
    ("1483-12-10",
     "929b271deb8d9db8c6f9122f86931859e7e20f267a8fb501ff95876aecc5873e",
     "adaec2f43b94d246f9e39b9a995f2c96d9ca422b77226813708cd1bbfe2446b3"),
    ("1485-01-20",
     "43803640b18615804c78515c1c5fe71cb966e990de3029601f837c52bce7164b",
     "f1028e69a03b3d6409eba6eb24436ee398b04059812a8775dcb7ed499fdb6c58"),
    ("1492-03-20",
     "7e9087f90ddbe0787aef879a8c2a8fb86154f12e2a1a0b20828961a4a7fba613",
     "16e59499b5235bbb2f68531dcf564291a8b3d20085eb0603005b69e484ed8e23"),
    ("1492-07-21",
     "f25a6dc5b91e225571bf79a470f46e909a00174ee577a903ef4381203890d2bc",
     "a9fce9fba2a7a73ee39c4bd0982316a0f175e4a2e68d4f20b4cd559113c0454f"),
    ("1495-10-12",
     "0d0c4c24e312d3724991c0180a599b39435eb4397741067ff855fb1a9860b2c3",
     "e66c1cec52ae6e330151c34ba3a03d7ec8a325eb43eaf75f0bf7ff806b1c0b6c"),
)
CONVENTION = (
    "Flatten the archive's editorial line breaks for whole-page reading, join words "
    "split at a manuscript line break, remove descriptions of nontextual marks "
    "and the separate editorial footnote and its callout. Retain publisher's "
    "single-letter restorations, capitalization, punctuation and orthography. NFC."
)


def check_pdf(path, expected_digest):
    if sha256(path.read_bytes()).hexdigest() != expected_digest:
        raise ValueError(f"{path.name}: publisher PDF digest mismatch")


def extract_reference(path):
    layout = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    pages = [page for page in layout.split("\f") if page.strip()]
    if len(pages) != 1:
        raise ValueError(f"{path.name}: expected a single transcription page")
    parts = re.split(r"\n[ \t]*\n[ \t]*\n[ \t]*\n", pages[0].strip())
    if len(parts) != 2 or not re.match(r"^\s*1\s", parts[1]):
        raise ValueError(f"{path.name}: expected one separately typeset footnote")
    body, count = re.subn(r"(?<=/)\s*1\b", "", parts[0])
    if count != 1 or body.count("/") < 8 or re.search(r"\d", body):
        raise ValueError(f"{path.name}: unexpected callout or line notation")
    body = re.sub(r"^\s*\(cruz\)\s*/", "", body, flags=re.I)
    body = re.sub(r"\s*\(rúbrica\)", "", body, flags=re.I)
    body = re.sub(r"\[([^\W\d_])\]", r"\1", body)
    if re.search(r"[\[\]{}()<>|�]", body):
        raise ValueError(f"{path.name}: unsupported editorial notation")
    body = re.sub(r"-[ \t]*/\s*", "", body)
    return " ".join(body.replace("/", " ").split())


def page_pairs(source_dir):
    for date, scan_digest, reference_digest in DRAW:
        scan = source_dir / f"{date}_cd.pdf"
        reference = source_dir / f"{date}_t.pdf"
        check_pdf(scan, scan_digest)
        check_pdf(reference, reference_digest)
        with tempfile.TemporaryDirectory() as scratch:
            subprocess.run(["pdfimages", "-j", str(scan), f"{scratch}/document"], check=True)
            images = list(Path(scratch).iterdir())
            if len(images) != 1 or images[0].suffix != ".jpg":
                raise ValueError(f"{scan.name}: expected one native JPEG")
            image = images[0].read_bytes()
        yield ext.StagedPage(f"toledo-{date}", image, extract_reference(reference), {
            "item_url": FILES_URL + scan.name,
            "reference_url": FILES_URL + reference.name,
            "reference_page_id": date,
            "facsimile_id": date,
            "facsimile_sha256": scan_digest,
            "reference_source_sha256": reference_digest,
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    ext.stage_stratum(args.stage, page_pairs(args.source_dir), fields={
        "stratum": args.stratum,
        "source": "amt-toledo-cortesana",
        "work_id": "amt-toledo-cortesana-royal-documents",
        "edition_id": "amt-toledo-laminario-cortesana-2018",
        "collection": "Archivo Municipal de Toledo · Laminario de documentos de Toledo",
        "edition_url": EDITION_URL,
        "language": "Spanish",
        "script": "Latn",
        "era": "1467–1495",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Royal Castilian chancery documents in letra cortesana",
        "licence": "Municipal scans and editorial transcriptions publicly readable. "
                   "No open reuse licence asserted. Page and reference bytes kept private.",
        "convention": CONVENTION,
        "contamination": "Archive exhibit and Galende Díaz and Salamanca López (2012) "
                         "document textual exposure and possible overlap with general training. "
                         "Exclude TRIDIS, MEDUSA and other "
                         "CODEA-trained readers pending work-level clearance. Exclude readers "
                         "with confirmed training on the same documents.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 600})


if __name__ == "__main__":
    main()
