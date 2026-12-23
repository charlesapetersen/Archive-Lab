#!/usr/bin/env python3
"""Stage Gothic Castilian folio sides from the municipal Fuero de Béjar."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

import extension_manifest as ext

SCAN_URL = "https://www.ilcyl.com/publicaciones/Fuero_de_Bejar.pdf"
SCAN_SHA256 = "f9caa254590f34a990e9cd032d2c26df60b64bfb7df5cc297a9b222911bc10f2"
RELEASE_URL = "https://doi.org/10.5281/zenodo.18931376"
REFERENCE_URL = (
    "https://raw.githubusercontent.com/hispanicseminary/OSTA/"
    "29ee6b04034d84c09a62ac80235617e21292f5bd/transcriptions/TEXT.FBE.txt"
)
REFERENCE_SHA256 = "f6531423bc6ea91695ce8b245c0add8cf536e9fc4a7f2cc458b685070a4b12e7"
FOLIOS = (
    "35r", "35v", "36r", "36v", "37r", "37v", "38r", "39r", "39v", "40r",
    "40v", "41r", "41v", "42r", "42v", "43v", "44r", "46r", "47r", "47v",
)
OPEN_TAG = re.compile(r"\{(?:CB1|RUB|IN[1-4]|CW)\.[ \t]*")
CONVENTION = (
    "Publisher's semi-paleographic Unicode in manuscript line order, including "
    "rubrics, decorated initials and catchwords. OSTA's abbreviation expansions and "
    "superscripts are flattened; its tironian-note ampersand is preserved. Strip "
    "layout tags and continuation markers. Skip pages with editorial emendations, "
    "deletions, uncertain readings or unsupported markup. NFC."
)


def reference_lines(folio, source):
    if not source.strip().startswith("{CB1."):
        raise ValueError(f"{folio}: expected a single-column transcription")
    if source.count("{") != source.count("}") or len(OPEN_TAG.findall(source)) != source.count("{"):
        raise ValueError(f"{folio}: unexpected structural markup")
    text = OPEN_TAG.sub("", source)
    text = re.sub(r"[ \t]+\+(?=\})", "", text).replace("}", "")
    text = re.sub(r"<<([^<>\s]+)>>", r"\1", text)
    text = re.sub(r"<([^<>\s]+)>", r"\1", text).replace("%", "¶")
    if re.search(r"[{}\[\]()<>^|*$+=#@~?\ufffd]|[%¶][23]", text):
        raise ValueError(f"{folio}: unexpected editorial markup")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) not in (17, 18):
        raise ValueError(f"{folio}: unexpected line count ({len(lines)})")
    return "\n".join(lines)


def page_pairs(pdf, reference):
    with pdf.open("rb") as stream:
        if sha256(stream.read()).hexdigest() != SCAN_SHA256:
            raise ValueError("Publisher facsimile PDF digest mismatch")
    raw = reference.read_bytes()
    if sha256(raw).hexdigest() != REFERENCE_SHA256:
        raise ValueError("OSTA TEXT.FBE.txt digest mismatch")
    parts = re.split(r"^\[fol\. (\d+[rv])\][ \t]*$", raw.decode("utf-8-sig"), flags=re.M)
    page_ids = parts[1::2]
    expected = [f"{number}{side}" for number in range(1, 175) for side in "rv"]
    if page_ids != expected:
        raise ValueError("OSTA foliation differs from the publisher inventory")
    references = dict(zip(page_ids, parts[2::2], strict=True))

    for folio in FOLIOS:
        # PDF leaf 484 is 1r. Publisher captions verify every computed offset.
        pdf_page = 484 + 2 * (int(folio[:-1]) - 1) + (folio.endswith("v"))
        limits = ["-f", str(pdf_page), "-l", str(pdf_page)]
        caption = subprocess.check_output(["pdftotext", *limits, "-layout", str(pdf), "-"], text=True)
        if not re.search(rf"\b{folio}\b", caption) or caption.strip().split()[-1] != str(pdf_page - 1):
            raise ValueError(f"PDF leaf {pdf_page}: publisher caption differs from {folio}")
        with tempfile.TemporaryDirectory() as scratch:
            subprocess.run(["pdfimages", *limits, "-j", str(pdf), f"{scratch}/leaf"], check=True)
            images = list(Path(scratch).iterdir())
            if len(images) != 1 or images[0].suffix != ".jpg":
                raise ValueError(f"{folio}: expected one native JPEG facsimile")
            image = images[0].read_bytes()
        yield ext.StagedPage(f"fbe-{folio}", image, reference_lines(folio, references[folio]), {
            "item_url": f"{SCAN_URL}#page={pdf_page}",
            "reference_page_id": folio,
            "facsimile_id": f"pdf-leaf-{pdf_page}",
            "reference_source_sha256": sha256(references[folio].encode("utf-8")).hexdigest(),
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()

    ext.stage_stratum(args.stage, page_pairs(args.pdf, args.reference), fields={
        "stratum": args.stratum,
        "source": "osta-fbe-fuero-de-bejar",
        "work_id": "fuero-de-bejar",
        "edition_id": "fuero-de-bejar-2019-facsimile-osta-fbe-1.0.0",
        "collection": "Fuero de Béjar, Archivo Municipal de Béjar · OSTA FBE (HSMS-0007)",
        "edition_url": SCAN_URL,
        "facsimile_sha256": SCAN_SHA256,
        "reference_url": REFERENCE_URL,
        "reference_release_url": RELEASE_URL,
        "reference_release_sha256": REFERENCE_SHA256,
        "language": "Spanish",
        "script": "Latn",
        "era": "Thirteenth to early fourteenth century",
        "modality": "handwriting",
        "kind": "Municipal law code in Gothic bookhand on parchment",
        "licence": "OSTA reference CC BY-NC-SA 4.0. Publisher facsimile © ILCYL and "
                   "Diputación de Salamanca, open to read; images kept private.",
        "convention": CONVENTION,
        "contamination": "OSTA and CORDE carry scholarly transcriptions of this work. "
                         "Exclude models known to have trained on FBE or this facsimile.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 590})


if __name__ == "__main__":
    main()
