#!/usr/bin/env python3
"""Stage the Toledo municipal archive's published procesal scan and edition pairs."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

import extension_manifest as ext
from es_toledo_cortesana import FILES_URL, check_pdf

# Publisher file stem, scan PDF SHA-256, transcription PDF SHA-256, (folio side, scan PDF page).
# Excluded from the 1617 file: fols. 1-5 (humanistic italic), 6 (bastarda royal provision),
# 7v (untranscribed marginal note), 11 (blank and endorsement only).
DRAW = (
    ("1590-04-11",
     "36e6b9f3212b6c4d01b0a7f253b6ddeeba0252892eeb1ec83795ff29e2a90f72",
     "2a1796eb845a278a0fa82f1f10163ad45c56ec7dafa0c4e3073962831e64444e",
     ((None, 1),)),
    ("1600",
     "8de0d67ab7772174703649f99c87d6d863018e31b7d66b5ad071e97e3fc0a584",
     "5742df161c000274905474688c19197a52c4c299ce95393e6162e2e4e914673e",
     ((None, 1),)),
    ("1605-08-19",
     "4d1003b87b2c51d299e2191044d48da44ac44ce0e5b28888c1725706f36c029c",
     "52ceda0d255cfd8c7cb157d38a7b13fffb63723deef3a034f305faa770dd5107",
     ((None, 1), ("1v", 2))),
    ("1617-01-16-1617-08-26",
     "4856cc964a3af4ee27272bd8acf6fd509179b0fdc9bc7117672e0015c49373ab",
     "a5c2306ae9309dba72dfd253ab101e5443c98ffdcdd19055a353a98299c39d7f",
     tuple((f"{folio}{side}", 2 * folio + 1 + (side == "v"))
           for folio in (7, 8, 9, 10, 12, 13, 14, 15, 16, 17) for side in "rv"
           if (folio, side) not in {(7, "v"), (17, "v")})),
)
FOLIO = re.compile(r"\[Fol\. (\d+) (recto|vuelto)\]")
CONVENTION = (
    "One manuscript side per page, split at the publisher's folio markers. Flatten "
    "editorial line breaks, join words split at a line break (a word split across "
    "two sides stays split), and remove line-break slashes, the editorial marks "
    "(Cruz), (rúbrica), (Signo), [Sello de placa], [sic], struck-through text the "
    "publisher reports as tachado, and whole words the publisher supplies in "
    "brackets. Retain letters restored or expanded inside a word, expanded abbreviations, "
    "capitalization, punctuation and orthography. Archivists' later notes on the "
    "page are not part of the edition. NFC."
)


def split_sides(text):
    parts = FOLIO.split(text.replace("\f", "\n"))
    sides = {None: parts[0]}
    for number, side, body in zip(parts[1::3], parts[2::3], parts[3::3]):
        key = f"{number}{side[0]}"
        if key in sides:
            raise ValueError(f"folio marker repeated: {key}")
        sides[key] = body
    return sides


def clean(body):
    body = re.sub(r"\[\s*tachado\s*:[^\]]*\]", " ", body, flags=re.I)
    body = re.sub(r"\[sic[^\]]*\]|\[Sello de placa\]", " ", body)
    body = re.sub(r"\((?:Cruz|rúbrica|Signo)\)", " ", body)
    body = re.sub(r"(?<!\w)\[[^\W\d_]+\](?!\w)", " ", body)
    body = re.sub(r"\[([^\W\d_]+)\]", r"\1", body)
    body = re.sub(r"-\s*/\s*(?=\w)", "", body)
    body = re.sub(r"-\s*/|/", " ", body)
    if re.search(r"[\[\]{}<>|�\d]|-\s*$|-\n", body):
        raise ValueError(f"unsupported editorial notation: {body!r:.200}")
    body = " ".join(body.split())
    if len(body) < 100:
        raise ValueError("transcription side is implausibly short")
    return body


def native_jpeg(scan, number):
    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run(["pdfimages", "-j", "-f", str(number), "-l", str(number),
                        str(scan), f"{scratch}/side"], check=True)
        images = list(Path(scratch).iterdir())
        if len(images) != 1 or images[0].suffix != ".jpg":
            raise ValueError(f"{scan.name} page {number}: expected one native JPEG")
        return images[0].read_bytes()


def page_pairs(source_dir):
    for stem, scan_digest, reference_digest, wanted in DRAW:
        scan = source_dir / f"{stem}_cd.pdf"
        reference = source_dir / f"{stem}_t.pdf"
        check_pdf(scan, scan_digest)
        check_pdf(reference, reference_digest)
        sides = split_sides(subprocess.check_output(
            ["pdftotext", "-layout", str(reference), "-"], text=True))
        for side, number in wanted:
            label = side or "1r"
            yield ext.StagedPage(
                f"toledo-{stem}-{label}", native_jpeg(scan, number), clean(sides[side]), {
                    "item_url": FILES_URL + scan.name,
                    "reference_url": FILES_URL + reference.name,
                    "reference_page_id": f"{stem}:{label}",
                    "facsimile_id": f"{stem}:{number}",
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
        "source": "amt-toledo-procesal",
        "work_id": "amt-toledo-procesal-municipal-papers",
        "edition_id": "amt-toledo-laminario-procesal-2018",
        "collection": "Archivo Municipal de Toledo · Laminario de documentos de Toledo",
        # No edition_url: the Laminario landing page is a portal; each row pins its own edition PDF.
        "language": "Spanish",
        "script": "Latn",
        "era": "1590–1617",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Municipal petitions and a guild ordinance file in letra procesal",
        "licence": "Municipal scans and editorial transcriptions publicly readable. "
                   "No open reuse licence asserted. Page and reference bytes kept private.",
        "convention": CONVENTION,
        "contamination": "Public archive exhibit, so overlap with general training is "
                         "possible. The violeros ordinances may be quoted in "
                         "instrument-history literature. Exclude TRIDIS and other "
                         "CODEA-trained readers pending work-level clearance. Exclude "
                         "readers with confirmed training on the same documents.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 600})


if __name__ == "__main__":
    main()
