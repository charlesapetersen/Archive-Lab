#!/usr/bin/env python3
"""Stage photographed rectos from Geoffrey Khan's 2024 edition of Qaṣr Ibrīm letters."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess

from bs4 import BeautifulSoup

import common
import extension_manifest as ext

DOI = "https://doi.org/10.11647/obp.0391"
PDF = "https://books.openbookpublishers.com/10.11647/obp.0391.pdf"
PDF_SHA256 = "50fb27c3d8dfc98e9ec6f11b179561f4bfae2269b094ed1f92bb837d3a4c09ac"
APD = "https://www.apd.gwi.uni-muenchen.de/apd/papyrustext.jsp?papname="
BIDI = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
RECTO = re.compile(r"(?:margin |top margin )?[1-9][0-9]*", re.IGNORECASE)
ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff ]+")

# Edition number, PDF page, APD record ID, inventory, pinned APD HTML SHA-256.
DRAW = (
    (1, 721, 'P_Cair_IslArt_inv_23973_66', 'P.Cair.IslArt inv. 23973 .66',
     'b81ce428cef2df3c3b55c5b6cb0612c9fe6e71f627ea2db06dd91dd69fefae21'),
    (3, 727, '_Sartain_Add_01_recto_and_verso', 'Sartain Add. 01',
     '3d5f84bbe26203d4f44eaeff305e276d5269ef5f223c013c6c7e7650eee0bbfd'),
    (7, 738, 'P_Cair_IslArt_inv_23973_44_recto_and_verso', 'P.Cair.IslArt inv. 23973 .44',
     'ec19efcd4c8de9643961a29074dc454864d83433ce88d83604da74bb693c74d0'),
    (10, 748, 'P_Cair_IslArt_inv_23973_63_recto_and_verso', 'P.Cair.IslArt inv. 23973 .63',
     'e84682a59544768d199d507fdd5b40d6cd9f96d1dd22f645beb8ce90ee747f20'),
    (11, 750, 'P_Cair_IslArt_inv_23973_67_recto_and_verso', 'P.Cair.IslArt inv. 23973 .67',
     '02d0ce40927ccc15f9f4d375681452417be448cda4d5457b07f6fac0a47fc8ee'),
    (12, 752, 'P_Cair_IslArt_inv_23973_69_recto_and_verso', 'P.Cair.IslArt inv. 23973 .69',
     '97e64946f9c1bab44720b1343075954c9cccfc3852f65026eb40e0830381b218'),
    (14, 758, 'P_Cair_IslArt_inv_23973_22', 'P.Cair.IslArt inv. 23973 .22',
     '132cfe509cda330ed5daa979002233894d291dc87643f1a3852a3ef2a9bb093c'),
    (15, 760, 'P_Cair_IslArt_inv_23973_25', 'P.Cair.IslArt inv. 23973 .25',
     'a1880cfb73ef7c58c4905231b0166e15699e9295ea1df67d7ae1a811a6ce161d'),
    (16, 763, 'P_Cair_IslArt_inv_23973_26', 'P.Cair.IslArt inv. 23973 .26',
     '241599b2cd34cfcfeadd43e7a60b8ad0e75ce87e9091bd5a6467da4adb0c831e'),
    (17, 765, 'P_Cair_IslArt_inv_23973_36', 'P.Cair.IslArt inv. 23973 .36',
     '6cadc8466ec4790d5e6c3bd86a745e1f3007000093dde9d1c74d9cdcebe7b5c9'),
    (23, 781, 'P_Cair_IslArt_inv_23973_24', 'P.Cair.IslArt inv. 23973 .24',
     '27ec670206c94b070a1a352cb6080e19e8a7eccc5d78a84edcd1fd9893cc0668'),
    (24, 783, 'P_Cair_IslArt_inv_23973_95', 'P.Cair.IslArt inv. 23973 .95',
     '3435fe09798ee623618e226c4e39fdd9b8b81d71644bc8ad527f32d8bb6bdbda'),
    (27, 790, '_Object_number_74_1_29_11_7', 'Object number 74.1.29/11.7',
     'b27321ce3a8c6c443534edd44ec80248b4af947a64eb524aee9125b0976bb4ff'),
    (29, 795, '_Object_number_74_1_29_11_1', 'Object number 74.1.29/11.1',
     '799c92519be3515a4569578030567527f575dea5c605ff5b88dd198a209168c6'),
    (31, 801, '_Sartain_inv_Add_Add_03_recto_and_verso', 'Sartain inv. Add. Add. 03',
     '760a254131882692259485960668927038d7a82edb8afd6e3d05c74b3c0db894'),
)


def recto_text(raw: bytes, number: int, inventory: str) -> str:
    soup = BeautifulSoup(raw.decode("utf-8"), "html.parser")
    title = soup.select_one("td.papyrustitle")
    metadata = soup.select_one("td.metadata")
    if (
        title is None or not re.match(fr"P\.Nubia {number}\b", title.get_text(strip=True))
        or metadata is None or inventory not in " ".join(metadata.get_text().split())
    ):
        raise ValueError(f"P.Nubia {number}: APD edition number or inventory mismatch")

    lines = []
    seen_verso = False
    for cell in soup.select("td.lineno"):
        label = cell.get_text(" ", strip=True)
        if label.lower().startswith("verso "):
            seen_verso = True
        if seen_verso:
            if not label.lower().startswith("verso "):
                raise ValueError(f"P.Nubia {number}: unexpected line after verso: {label!r}")
            continue
        if not RECTO.fullmatch(label):
            raise ValueError(f"P.Nubia {number}: ambiguous recto label {label!r}")
        source = cell.find_previous_sibling("td").select_one("span.linetxt")
        if source is None:
            raise ValueError(f"P.Nubia {number}: missing manuscript line {label!r}")
        line = " ".join(BIDI.sub("", source.get_text(" ", strip=True)).split())
        if not ARABIC.fullmatch(line):
            raise ValueError(f"P.Nubia {number}: recto line {label!r} contains a gap or non-Arabic text")
        lines.append(line)
    if not seen_verso or len(lines) < 4 or sum(len(line.replace(" ", "")) for line in lines) < 100:
        raise ValueError(f"P.Nubia {number}: missing side boundary or insufficient recto text")
    return "\n".join(lines)


def stage(pdf: Path, editions: Path, output: Path, stratum: str) -> list[dict]:
    if common.sha256(pdf) != PDF_SHA256:
        raise ValueError("Unexpected Khan facsimile bytes")
    pages = []
    for number, page, apd_id, inventory, expected in DRAW:
        raw = (editions / f"{apd_id}.html").read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"P.Nubia {number}: unexpected APD HTML bytes")
        captions = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(pdf), "-"],
            check=True, capture_output=True, text=True,
        ).stdout
        if not re.search(fr"^\s*{number} recto:", captions, re.MULTILINE):
            raise ValueError(f"PDF page {page}: missing P.Nubia {number} recto caption")
        image, = common.pdf_extract_jpegs(pdf, page)
        text = recto_text(raw, number, inventory)
        pages.append(ext.StagedPage(f"nubia-{number:02d}-recto", image, text, {
            "source_page": page,
            "item_url": f"{PDF}#page={page}",
            "reference_url": APD + apd_id,
            "shelfmark": inventory,
            "truth_lines": len(text.splitlines()),
        }))
    return ext.stage_stratum(output, pages, fields={
        "stratum": stratum,
        "source": "khan-qasr-ibrim-letters",
        "collection": "Arabic Documents from Medieval Nubia, Geoffrey Khan (2024)",
        "track": "breadth",
        "language": "Arabic",
        "script": "Arab",
        "era": "1151–1200 CE",
        "era_bucket": "1000_1500",
        "kind": "Handwritten documentary correspondence on paper",
        "edition_url": DOI,
        "source_pdf_sha256": PDF_SHA256,
        "licence": "Open Book Publishers CC BY-NC 4.0 volume; photographic rights as credited "
                   "in the volume. LMU Arabic Papyrology Database scholarly edition. Sealed evaluation.",
        "convention": "One recto from each distinct letter, using the publisher's embedded JPEG "
                      "without the typeset caption. Preserve the APD manuscript-line reading and "
                      "its margins through the first explicitly labeled verso line. Normalize "
                      "whitespace, bidi formatting and NFC without changing scholarly readings.",
        "contamination": "The edition, APD transcriptions and PGP text mirrors are public. Exposure in undisclosed "
                         "pretraining is unknown. Exclude readers trained on these witnesses, including PGP copies, and "
                         "withhold Arabic manuscript specialists with unresolved source lists.",
    }, image_checks={"fmt": "JPEG", "min_side": 300})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("editions", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum")
    args = parser.parse_args()
    stage(args.pdf, args.editions, args.output, args.stratum)


if __name__ == "__main__":
    main()
