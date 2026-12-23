#!/usr/bin/env python3
"""Stage photographs and mechanically extract the pinned ECG Asomtavruli edition."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image, ImageOps

REVISION = "9bff2765a0090cf9dd5e6e241436427193ecd9ab"
RAW = f"https://raw.githubusercontent.com/Tamarae/ECG_static/{REVISION}/webapps/ROOT/content"
CATALOGUE = "https://epigraphy.iliauni.edu.ge/inscriptions"
SOURCE = "ecg_georgian_epigraphy"
TEI = "{http://www.tei-c.org/ns/1.0}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# SHA-256 of the linked EpiDoc and original photograph at REVISION.
DRAW = {
    "ECG012": ("6fded5ab63ae686a6ab8cc4c06d38fd575f2e2f6902a687bfc9a4fcb9a32610d", "c27e0e64bb587f2b44650403b220abf216746276b83c3685dfe71a1a21f36bc3"),
    "ECG024": ("b95f02cb8fbdc45f51dd0684dfcd579af050e85fb08e0d726dbbaacbf987b4cb", "2fa90ca48436da631b9473b20ccf12c21391fc906b377b4387463f95e3c7a32e"),
    "ECG033": ("66d551b85bd9953507f64418afb4bfe45302c84937b99251af5b7d9b8a2afd90", "3760919d52ff71b1193bd3495198056c5093f1b6b4dfc265cfb97378a65619d2"),
    "ECG036": ("15e51f047568c4f6915905eb59bd0f103311b7bd92f8057105dc727aacebcab3", "7fb60bc3ac00c1cfa3492b8654669c30273a8b83c581c8b35f0be33259f0e49b"),
    "ECG038": ("428b9ababeeb618b749a792947e5d33145048634d1a82fcdfbc404f215abb6e3", "2db513fa2fd5b4a85da6244e786c845fb7460531ea51432a06eef7866c6ebaf6"),
    "ECG080": ("ae858bde040db26c7bb82f3e15eb762c01ded5d25426c185244202ab5886934f", "3e05c1bd0c623748c6773154a83df1d5243c3014731fb2ae8d7a3efce25eefff"),
    "ECG083": ("88b3b318eaf044dbe98506334a0ee7b87d163b20d0d605a456c83d8596ac577d", "28aa423f980fbcc8505f77c26d9e6772269da48bfd21e0feaf6ab6c3cc33a515"),
    "ECG103": ("e352981bacd4e597c6617eea19208fc59069d1233d9063f05016c8f9de8462b3", "140a5404d930cdbfba307e4ce36580a7b28c1e36cd4f2c3391dacec1dc3f7c24"),
    "ECG105": ("b50805ab519b780db0967b765c56a5b530658efb521b3246323833a98500d229", "410301033ece8e10757e3d3e50642c558cf84de265c15bd005bb0e7ee4dc9a6e"),
    "ECG107": ("b26a79c04f24666d6f01f2737aa632cbfd26aadd750e0e0e736ddd81579d9711", "452854995734a9371fb2c560ab0e0d60ad1b9258c227c08e9b33dc23b6231bee"),
}
# Pixel coordinates after EXIF orientation. Isolate the catalogue's target panel.
CROPS = {
    "ECG036": (78, 211, 343, 364),
    "ECG080": (225, 195, 865, 650),
}

# ECG uses the Mkhedruli code points in its TEI and renders Asomtavruli for ana="mtavruli".
# The historical counterparts are consecutive through U+10F5 with these two later pairs.
ASOMTAVRULI = {chr(cp): chr(cp - 0x30) for cp in range(0x10D0, 0x10F6)}
ASOMTAVRULI.update({"ჷ": "Ⴧ", "ჽ": "Ⴭ"})
ORIGINAL = set(ASOMTAVRULI.values())
SKIP = {"ex", "supplied", "note", "g"}
INLINE = {"abbr", "ab", "expan", "name", "num", "persName", "placeName", "roleName", "rs", "w"}
CONVENTION = (
    "One photo per carved witness with bounded panel crops where needed. Letters-only diplomatic "
    "reference from pinned ECG EpiDoc. Export the visible-letter branch, omit editorial expansions "
    "and supplements, retain line breaks, and encode the Georgian letters in Asomtavruli. "
    "Ignore spacing, punctuation, ornaments and abbreviation marks when scoring."
)


def walk(node: ET.Element, pieces: list[str]) -> None:
    tag = node.tag.removeprefix(TEI)
    if tag == "lb":
        pieces.append("\n")
    elif tag in INLINE:
        pieces.append((node.text or "").replace("\n", " "))
        for child in node:
            walk(child, pieces)
    elif tag not in SKIP:
        raise ValueError(f"unexpected edition element {tag!r}")
    pieces.append((node.tail or "").replace("\n", " "))


def edition_text(edition: ET.Element) -> str:
    if edition.get(XML_LANG) != "ka" or edition.get("ana") != "mtavruli":
        raise ValueError("expected the Georgian Asomtavruli edition")
    pieces = [(edition.text or "").replace("\n", " ")]
    for child in edition:
        walk(child, pieces)
    lines = []
    for raw in unicodedata.normalize("NFC", "".join(pieces)).split("\n"):
        letters = []
        for char in raw:
            if char in ASOMTAVRULI:
                letters.append(ASOMTAVRULI[char])
            elif char in ORIGINAL:
                letters.append(char)
            elif char.isalnum():
                raise ValueError(f"unexpected alphanumeric code point U+{ord(char):04X}")
        if letters:
            lines.append("".join(letters))
    if not lines:
        raise ValueError("empty diplomatic edition")
    return "\n".join(lines)


def era_label(date: ET.Element) -> str:
    exact = date.get("when-custom") or date.get("when")
    before = date.get("notBefore-custom") or date.get("notBefore") or exact
    after = date.get("notAfter-custom") or date.get("notAfter") or exact
    if before is None and after is None:
        label = re.fullmatch(r"(\d{3,4}) AD", (date.text or "").strip())
        if label:
            before = after = label[1]
    if not before or not after or not 0 < int(before) <= int(after) <= 1000:
        raise ValueError("edition does not bound the date within 0–1000 CE")
    return f"{int(before)} CE" if before == after else f"{int(before)}–{int(after)} CE"


def photo_bytes(data: bytes, crop: tuple[int, int, int, int] | None) -> bytes:
    if crop is None:
        return data
    with Image.open(BytesIO(data)) as original:
        oriented = ImageOps.exif_transpose(original)
        left, top, right, bottom = crop
        if not (0 <= left < right <= oriented.width and 0 <= top < bottom <= oriented.height):
            raise ValueError("crop extends outside the oriented photograph")
        out = BytesIO()
        oriented.crop(crop).convert("RGB").save(out, "JPEG", quality=95)
        return out.getvalue()


def stage(source_dir: Path, out: Path, stratum: str) -> None:
    pages = out / "pages"
    pages.mkdir(parents=True)
    rows = []
    for code, (xml_sha, original_sha) in DRAW.items():
        xml = (source_dir / "xml" / f"{code}.xml").read_bytes()
        if sha256(xml).hexdigest() != xml_sha:
            raise ValueError(f"{code}: EpiDoc hash mismatch")
        root = ET.fromstring(xml)
        [edition] = root.findall(f".//{TEI}div[@type='edition']")
        [graphic] = root.findall(f".//{TEI}facsimile//{TEI}graphic")
        image_name = f"{code.lower()}.jpg"
        if graphic.get("url") != image_name:
            raise ValueError(f"{code}: photograph link mismatch")
        image = (source_dir / "images" / image_name).read_bytes()
        if sha256(image).hexdigest() != original_sha:
            raise ValueError(f"{code}: original photograph hash mismatch")
        image = photo_bytes(image, CROPS.get(code))
        text = edition_text(edition)
        truth = (text + "\n").encode()
        page_id = code.lower()
        (pages / f"{SOURCE}__{page_id}.jpg").write_bytes(image)
        (pages / f"{SOURCE}__{page_id}.txt").write_bytes(truth)
        image_url = f"{RAW}/images/{image_name}"
        item_url = f"{CATALOGUE}/{code}.html"
        title = root.find(f".//{TEI}titleStmt/{TEI}title")
        rows.append({
            "stratum": stratum,
            "source": SOURCE,
            "page_id": page_id,
            "title": " ".join("".join(title.itertext()).split()),
            "era": era_label(root.find(f".//{TEI}origDate")),
            "item_url": item_url,
            "reference_url": item_url,
            "reference_archive_url": f"{RAW}/xml/epidoc/{code}.xml",
            "image_url": image_url,
            "work_url": item_url,
            "image_sha256": sha256(image).hexdigest(),
            "truth_sha256": sha256(truth).hexdigest(),
            "truth_chars": len(text),
            "collection": "Epigraphic Corpus of Georgia, Ilia State University",
            "kind": "Old Georgian Asomtavruli stone inscription",
            "language": "Old Georgian",
            "script": "Geor",
            "publication_country": "Georgia",
            "licence": "EpiDoc CC BY-NC-SA 3.0. Source photography retained for private research.",
            "licence_permits_images": False,
            "publish_image": False,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": "Public scholarly edition. TITUS shares some textual witnesses; model exposure is unknown.",
        })
    (out / "source-pairs.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True, help="Pinned local xml/ and images/ files")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source_dir, args.out, args.stratum)


if __name__ == "__main__":
    main()
