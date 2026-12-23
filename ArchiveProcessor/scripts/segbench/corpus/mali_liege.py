#!/usr/bin/env python3
"""Stage photographed Qur'an-free medieval Arabic epitaphs from Mali, read from the Liège epigraphy thesaurus."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re
import unicodedata

from bs4 import BeautifulSoup

import common
import extension_manifest as ext

BASE = "https://www.epigraphie-islamique.uliege.be/thesaurus/"
PRINT = BASE + "User/EpigraphyPrint.aspx?id="

# Fiche number, Christian-era date, findspot, holding, pinned print-page and photograph SHA-256.
DRAW = (
    (25806, '1106/1107', 'Gao', "Dakar-Institut d'Afrique Noire, SO 50-50",
     '4d61538207f10d52ab9609772429abeef7d2ee25fa7c30f9d48ade942e952fba',
     '85253a42f9d01f839e9eb841696644727b7e81c5212364aaaf97c129bc157a8e'),
    (25982, '1110/1111', 'Essuk', "Dakar-Institut d'Afrique Noire, SO 50-65",
     'b1b6530b95c0092109c7e19ef125507e3b7eb22c5e25c64b1fabbbed49ec7dce',
     '13894ee966c4d3aa1315e95e857f822ba0cde877287da7008ef9b3ab55fff525'),
    (25839, '1139/1140', 'Gao', "Dakar-Institut d'Afrique Noire, SO 50-54",
     '9dae6cad9e77c9a3318e17c208a25509eb6a3aae1c61cf46944d089d80b8bf45',
     '4172c0548540898bd05b8a2d2ef1d2ff31904e9bd22a677010a1f136b126767e'),
    (25841, '1147/1148', 'Gao', "Dakar-Institut d'Afrique Noire, SO 50-53",
     '35c804359e605d0c4cba896f54a86d18697e32761c2ea1e3650f40da29d41352',
     '48d2b21d38823e7ffaad6182c3b81ec5ce4abf9ac39d9130ef166afe9908878f'),
    (25842, '1147/1148', 'Gao', "Dakar-Institut d'Afrique Noire, SO 50-55",
     '3cc064306b7fd947ce2c723fa72347d8d3da8692d110d7927bbb21c0f57e19b2',
     '485dbb45034b3208f6fe5a1d37b36aee63586e053b1edbbaff85dba50263b737'),
    (25847, '1203/1204', 'Gao', "Dakar-Institut d'Afrique Noire, SO 50-49",
     'efd9075f2cad3f208630d0172793a78717b4c3df4f516e4d45d1148c986db327',
     '47052f70a8838ddb1926ab798a736b69d0d3cbe357e816c55abe5b17b651b465'),
    (25968, '1300/1301', 'Essuk', "Dakar-Institut d'Afrique Noire, SO 52-63",
     'f7d6398f4f8fdf60c29847faf3716d26da03cf8155e2d83a6d9ae369dd3ad59b',
     '98622f73f90b722e1eb3a8d058409fb21742561a1653093b09a0987da3af74bb'),
    (876, '1364/1365', 'Gao', 'Bamako-Musée',
     'f386906314a2ef508cc8ba4313f68d6e630159f5efd1318be352a15144591d93',
     'ce62ad8a9ffc9338149ab498340289cab00abe05328b03f61c8374dbae0b92cf'),
    (26030, '1407/1408', 'Bentia', "Dakar-Institut d'Afrique Noire, SO 42-18",
     '6e33aac5adfb2db9f85d046c0f9344a367c0ed6b60f6591b65d2bfa925013073',
     'acbebb869374a98a9168ee094a6c43a92ebada3642447cc9c1059ef165cdba61'),
    (26037, '1476/1477', 'Bentia', "Dakar-Institut d'Afrique Noire, SO 42-23",
     'e194cb69e026121ed1f65f8cf2287a03dbab715242c13150342bd3daa032efb1',
     '3238703097d8ed538f1f74b369d0b8c3c50103a96f911af54a8cc6806a669ab2'),
)

BIDI = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
EDITORIAL = re.compile(r"<[^<>]*>|\[[^\[\]]*\]|\([^()]*\)")
GAPS = re.compile(r"\.{3}|\u2026|\u0640")
ARABIC = re.compile(r"[\u0621-\u063f\u0641-\u065f\u0670-\u06d3 ]+")


def edition_text(raw: bytes, number: int) -> str:
    soup = BeautifulSoup(raw.decode("utf-8"), "html.parser")
    blocks = soup.select("div.arabicTextLiteral")
    if len(blocks) != 1:
        raise ValueError(f"{number}: expected one edition text block")
    for br in blocks[0].find_all("br"):
        br.replace_with("\n")
    source = BIDI.sub("", blocks[0].get_text())
    if "قرآن" in source:
        raise ValueError(f"{number}: marked Qur'an quotation")
    lines = []
    for line in source.splitlines():
        previous = None
        while line != previous:
            previous, line = line, EDITORIAL.sub("", line)
        line = " ".join(GAPS.sub("", line).split())
        if not line:
            continue
        line = unicodedata.normalize("NFC", line)
        if not ARABIC.fullmatch(line):
            raise ValueError(f"{number}: unresolved editorial notation in {line!r}")
        lines.append(line)
    if len(lines) < 4:
        raise ValueError(f"{number}: too little edition text")
    return "\n".join(lines)


def stage(cache: Path, output: Path, stratum: str) -> list[dict]:
    pages = []
    for number, date, findspot, holding, page_sha, image_sha in DRAW:
        raw = (cache / "html" / f"print-{number}.html").read_bytes()
        image = (cache / "img" / f"{number}-1.jpg").read_bytes()
        if sha256(raw).hexdigest() != page_sha or sha256(image).hexdigest() != image_sha:
            raise ValueError(f"{number}: source bytes differ from the pinned draw")
        text = edition_text(raw, number)
        pages.append(ext.StagedPage(f"liege-{number:05d}", image, text, {
            "item_url": PRINT + str(number),
            "reference_url": PRINT + str(number),
            "shelfmark": holding,
            "source_artifact_id": f"Thesaurus d'Epigraphie Islamique, fiche {number}",
            "document_date": date,
            "findspot": findspot,
            "source_html_sha256": page_sha,
            "truth_lines": len(text.splitlines()),
        }))
    return ext.stage_stratum(output, pages, fields={
        "stratum": stratum,
        "source": "liege-mali-arabic-epitaphs",
        "collection": "Medieval Arabic epitaphs from Mali, Thesaurus d'Epigraphie Islamique (Liège)",
        "track": "breadth",
        "language": "Arabic",
        "script": "Arab",
        "era": "1106–1477 CE",
        "era_bucket": "1000_1500",
        "kind": "Arabic funerary inscriptions incised on stone, Niger Bend",
        "publication_country": "ML",
        "licence": "Copyrighted scholarly database, editions (chiefly P.F. de Moraes Farias 2003) and "
                   "published photographs. Private research copy, sealed evaluation.",
        "convention": "One photograph per stela. Edition line breaks and spelling. Removes line numbers, "
                      "footnote markers, bracketed restorations, every parenthetical gloss, sic or query, "
                      "gap ellipses and tatweel. Letter pointing, hamza and shadda follow the edition "
                      "and may be editorial. NFC.",
        "contamination": "The database and printed editions are public; exposure in undisclosed pretraining is "
                         "unknown. The texts share funerary formulae. Exclude readers trained on this thesaurus.",
    }, image_checks={"fmt": "JPEG", "min_side": 300})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum")
    args = parser.parse_args()
    stage(args.cache, args.output, args.stratum)


if __name__ == "__main__":
    main()
