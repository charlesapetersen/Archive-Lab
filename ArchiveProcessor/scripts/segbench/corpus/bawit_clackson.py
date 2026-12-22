#!/usr/bin/env python3
"""Stage one photographed face per documentary papyrus in Clackson's Bawit edition."""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET

from PIL import Image

import common
import extension_manifest as ext
from n105_berlpap_late_roman_byzantine_ostraca import DROP_TAGS, _extract_text, _norm_text

REVISION = "a2b77b8f5f745b9eb5f0de6d81dc5626fecce815"
REPOSITORY = f"https://raw.githubusercontent.com/papyri/idp.data/{REVISION}"
EDITION = "https://doi.org/10.3998/mpub.9749755"
FACSIMILE = "https://mc.dlib.nyu.edu/files/books/isaw_asp000043/isaw_asp000043_lo.pdf"
PDF_SHA256 = "006a8c44cb9b065caf774b9562caa00cd130273f9d4d0a958b8f4f60f722e2ed"

# Clackson entry, plate, full embedded JPEG crop (per mille), EpiDoc textpart,
# Trismegistos identifier and SHA-256 of the exact pinned Historical XML.
DRAW = (
    (4, 2, (335, 515, 726, 876), None, "87694", "eeb02429d874a302711cc8d7e019ef1357d8c6eb969c91aad95cbcccf78e9100"),
    (6, 3, (172, 526, 781, 864), None, "118060", "7aeca173ac89285c06374fd1517033094e3d534725770b8882f849aa53e10ad9"),
    (8, 4, (319, 242, 742, 558), None, "118062", "db69a1143e94998a78a0b1521fd48b264a49f374de2f6a2e80d25effd0b00be0"),
    (10, 5, (172, 340, 766, 606), None, "118063", "f8b528db9b86359b3e207eabd679d7756b4ee010a5dd55fa4061a55530f759cb"),
    (11, 5, (131, 667, 816, 863), None, "87745", "4389a06ab531cd48b1aa257318cb5c0778f0947e6bdff101e31a2e4d87c7bb79"),
    (12, 6, (343, 131, 673, 464), None, "118064", "95183ac54649bfc812520732133c23c5fc31b09c5280925c73aeae404ad84e84"),
    (14, 7, (156, 143, 795, 396), None, "85334", "f181d8fcba99fd929b73ab12f1f261ce4cb9d3a3e1854cd0663b90d47ab62210"),
    (15, 7, (113, 589, 846, 822), "r", "118066", "99043b5664d6eb60c81f60d5db4d58decad6f7b4262724d73b9981a41733e199"),
    (22, 11, (188, 543, 763, 892), None, "118075", "9fd526de27a02e364f81742964f371a487062bbc5f0467f75405c7e8e65dbd90"),
    (25, 13, (159, 116, 807, 435), "r", "118078", "2933fef537e2d65b4177eee4d757573934299fe0061d5297c7cb07beb882df65"),
    (27, 14, (354, 110, 703, 643), None, "118079", "a6a52cd9b86651b62cc5d4b66062cf64f48538fa8ea56e6a31ec95d0aaf87d0b"),
    (29, 15, (244, 124, 733, 464), None, "88024", "82316fcd91cad66c90160b8594f58426dbc5783d7aa39dfd0052c1735e9a5a05"),
    (30, 15, (234, 552, 758, 869), None, "118082", "a98427d066939413a7f95c3c495dc1e6aaac87b17be0fb6bf8498e70dd6639a3"),
    (35, 17, (260, 467, 706, 853), None, "118085", "5ae686ca12dc274d14d768437691c6740be88e4d9bd61eaeb886fb53353328be"),
    (37, 18, (313, 144, 729, 849), "r", "87741", "288ac2d4fda986bd0e2608d12b3f8ec643b18b7fa439b5fa2b0d0d966b3e9391"),
    (40, 20, (250, 113, 821, 334), None, "118089", "53bf78666bb0fd8565168c57c5c34b909ae95837c54139b24e24db21f22f2edb"),
    (47, 23, (85, 449, 883, 818), "r", "118096", "12a0efe0b8484781291d8ecfde92ca07f76d15c3318592abc230122421c6a330"),
    (55, 25, (184, 116, 773, 389), None, "88021", "a7ba3f0842dfab9b336b4621637736d3bc1faa31f38e3c70c92c7d06fefd0a9e"),
    (58, 25, (267, 558, 706, 869), None, "118101", "8223f17abf3d7dfec3eee91fce12cc5129996d9bf0a8773a88a01839673cd5f2"),
    (79, 33, (287, 105, 720, 404), None, "118120", "459e0a58d143d610f677256b8cb79a6265bc2b36317a0c5a3cea587ab9932f42"),
    (81, 34, (191, 120, 839, 568), None, "118122", "4083a2a4640340ce7040a63bee4cd3581f64796065784209fbc0724a32602faf"),
)


def diplomatic_text(xml: bytes, entry: int, tm: str, part: str | None) -> str:
    root = ET.fromstring(xml)
    if (
        root.findtext(".//{*}idno[@type='ddb-hybrid']") != f"p.bawit.clackson;;{entry}"
        or root.findtext(".//{*}idno[@type='TM']") != tm
    ):
        raise ValueError(f"Edition or catalogue ID mismatch for entry {entry}")
    editions = root.findall(".//{*}div[@type='edition']")
    if len(editions) != 1:
        raise ValueError(f"Expected one edition for entry {entry}")
    edition, = editions
    parts = edition.findall(".//{*}div[@type='textpart']")
    targets = [p for p in parts if p.get("n") == part] if part else ([] if parts else [edition])
    if len(targets) != 1:
        raise ValueError(f"Photographed face has no unique textpart for entry {entry}")
    target, = targets
    if any(
        element.tag.rsplit("}", 1)[-1] in DROP_TAGS and element.find(".//{*}lb") is not None
        for element in target.iter()
    ):
        raise ValueError(f"Editorial markup crosses a physical line boundary for entry {entry}")
    text = _norm_text(_extract_text(target))
    letters = sum(ch.isalpha() for ch in text)
    coptic = sum(ch.isalpha() and (0x2C80 <= ord(ch) <= 0x2CFF or 0x03E2 <= ord(ch) <= 0x03EF) for ch in text)
    if len(text) < 100 or len(text.splitlines()) < 4 or not letters or coptic * 5 < letters * 4:
        raise ValueError(f"Entry {entry} falls below the Coptic text screen")
    return text


def stage(pdf: Path, editions: Path, output: Path, stratum: str) -> list[dict]:
    if common.sha256(pdf) != PDF_SHA256:
        raise ValueError("Unexpected Clackson facsimile bytes")
    pages = []
    for entry, plate, bounds, part, tm, expected in DRAW:
        xml = (editions / f"{entry}.xml").read_bytes()
        if sha256(xml).hexdigest() != expected:
            raise ValueError(f"Unexpected Clackson XML bytes for entry {entry}")
        text = diplomatic_text(xml, entry, tm, part)
        page = 170 + plate
        scan, = common.pdf_extract_jpegs(pdf, page)
        buffer = BytesIO()
        with Image.open(BytesIO(scan)) as image:
            box = tuple(round(value * size / 1000) for value, size in zip(bounds, image.size * 2))
            image.crop(box).save(buffer, format="PNG")
        pages.append(ext.StagedPage(f"tm{tm}", buffer.getvalue(), text, {
            "source_page": page,
            "item_url": f"https://papyri.info/hgv/{tm}",
            "reference_url": f"{REPOSITORY}/Historical/p.bawit.clackson/{entry}.xml",
        }, suffix=".png"))

    return ext.stage_stratum(output, pages, fields={
        "stratum": stratum,
        "source": "clackson-bawit-documentary-papyri",
        "collection": "P.Bawit Clackson, It Is Our Father Who Writes",
        "track": "breadth",
        "language": "Coptic",
        "script": "Copt",
        "era": "7th–8th centuries CE",
        "kind": "Handwritten documentary papyri",
        "edition_url": EDITION,
        "source_pdf_sha256": PDF_SHA256,
        "licence": (
            "Photographic plates in Sarah J. Clackson, It Is Our Father Who Writes "
            "(2008), digitized by NYU Libraries. Photograph rights retained. "
            "Papyri.info EpiDoc CC BY 3.0. Private evaluation; publish_image=false."
        ),
        "convention": (
            "One physical papyrus and photographed face per page, cropped losslessly from the "
            "scanned edition's embedded JPEG. Original-script historical EpiDoc transcriptions "
            "retain attested readings and edition line breaks with NFC. Remove Leiden restorations, "
            "expansions, variants, crossed-out text, gaps and editorial annotations."
        ),
        "contamination": (
            "The edition and scholarly references are public. Exposure in undisclosed model "
            "pretraining is unknown. Exclude script specialists with unverified source inventories "
            "and any reader trained on these witnesses."
        ),
    }, image_checks={"fmt": "PNG", "min_side": 180})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("editions", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum", help="Extension stratum ID")
    args = parser.parse_args()
    stage(args.pdf, args.editions, args.output, args.stratum)


if __name__ == "__main__":
    main()
