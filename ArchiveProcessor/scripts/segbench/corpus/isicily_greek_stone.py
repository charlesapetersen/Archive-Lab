#!/usr/bin/env python3
"""Screen and stage I.Sicily v1.0.1 ancient Greek stone inscriptions (EpiDoc TEI + CSAD IIIF)."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

RELEASE = "I.Sicily v1.0.1, DOI 10.5281/zenodo.4333916"
SOURCE = "isicily_greek_epigraphy"
ZIP_SHA256 = "877d059cae9aec036b75900b887c3e26ead5465f0296352c0c22fa46768cfd7d"
TEI = "{http://www.tei-c.org/ns/1.0}"
XMLNS = "{http://www.w3.org/XML/1998/namespace}"
SKIP = {"ex", "note", "desc", "figDesc", "corr", "reg", "del", "supplied", "gap", "rdg"}
GREEK = re.compile(r"[Ͱ-Ͽ]")
IMAGE = "https://cantaloupe.classics.ox.ac.uk/iiif/3/ISicily!{id}_tiled.tif/full/{size}/0/default.jpg"


# Visually verified draw: (left, top, right, bottom) fractions of the CSAD photograph. The crop
# removes modern inventory numbers, captions, scale bars and neighbouring stones.
DRAW: dict[str, tuple[float, float, float, float]] = {
    "ISic001130": (0, 0, 1, 1),
    "ISic001151": (0, .36, 1, .65),
    "ISic001225": (0, 0, 1, 1),
    "ISic001231": (0, 0, 1, 1),
    "ISic001256": (0, 0, .72, 1),
    "ISic001362": (0, 0, 1, .74),
    "ISic001532": (0, 0, 1, .85),
    "ISic001872": (.09, 0, .93, .73),
    "ISic003149": (0, 0, 1, .79),
    "ISic003380": (0, .30, 1, 1),
    "ISic003424": (0, 0, .84, 1),
    "ISic004382": (0, 0, 1, .845),
    "ISic004383": (0, 0, 1, .93),
    "ISic004455": (0, 0, 1, .735),
}


CONVENTION = (
    "One visually verified CSAD photograph per inscription, cropped by a committed fraction box to remove modern "
    "numbers, labels, rulers and neighbouring stones. Deterministic extraction from the I.Sicily EpiDoc primary "
    "edition: skip expansions, notes, corrections, regularisations and supplements (tails kept); lines split on lb; "
    "symbols and punctuation removed; diacritics stripped; uppercased; lunate sigma written as Sigma."
)
CONTAMINATION = (
    "Public EpiDoc TEI repository (CC BY 4.0) and public Oxford IIIF images. CHURRO-DS cbeaba69 audit run at freeze: "
    "no manifest duplicate, intra-draw duplicate, image-SHA-256, passage or held-out perceptual match."
)


def cropped(data: bytes, box: tuple[float, float, float, float]) -> bytes:
    from PIL import Image

    image = Image.open(BytesIO(data))
    if box == (0, 0, 1, 1):
        return data
    width, height = image.size
    out = BytesIO()
    image.convert("RGB").crop((int(box[0] * width), int(box[1] * height),
                               int(box[2] * width), int(box[3] * height))).save(out, "JPEG", quality=95)
    return out.getvalue()


def year(value: int) -> str:
    return f"{-value} BCE" if value < 0 else f"{value} CE"


def _walk(node: ET.Element, out: list[str]) -> None:
    tag = node.tag.removeprefix(TEI)
    if tag == "lb":
        out.append("\n")
    elif tag == "g":
        out.append(" ")
    elif tag not in SKIP:
        out.append((node.text or "").replace("\n", " "))
        for child in node:
            _walk(child, out)
    out.append((node.tail or "").replace("\n", " "))


def edition_text(div: ET.Element) -> str:
    """Image-visible carved capitals: no supplements, expansions, accents or breathings."""
    out: list[str] = []
    for child in div:
        _walk(child, out)
    text = unicodedata.normalize("NFD", "".join(out))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = unicodedata.normalize("NFC", text).upper().replace("Ϲ", "Σ")
    text = re.sub(r"[·❦⸱•†✝☧⳨.,:;()\[\]<>\-—]", " ", text)
    lines = (" ".join(line.split()) for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def parse(data: bytes) -> dict | None:
    root = ET.fromstring(data)
    lang = root.find(f".//{TEI}textLang")
    if lang is None or lang.get("mainLang") != "grc" or lang.get("otherLangs"):
        return None
    material = root.find(f".//{TEI}support/{TEI}material")
    if material is None or "stone" not in (material.get("type") or ""):
        return None
    graphic = next((g for g in root.iter(f"{TEI}graphic") if (g.get("url") or "").endswith("_tiled.tif")), None)
    date = root.find(f".//{TEI}origDate")
    div = next((d for d in root.iter(f"{TEI}div")
                if d.get("type") == "edition" and d.get("subtype") in (None, "primary")), None)
    if graphic is None or date is None or div is None:
        return None
    before, after = date.get("notBefore-custom"), date.get("notAfter-custom")
    if not before or not after or int(after) > 1000:
        return None
    text = edition_text(div)
    letters = "".join(text.split())
    if not letters or len(GREEK.findall(letters)) != len(letters):
        return None
    desc = graphic.find(f"{TEI}desc")
    return {
        "lines": text.count("\n") + 1,
        "chars": len(letters),
        "text": text,
        "not_before": int(before),
        "not_after": int(after),
        "width": int((graphic.get("width") or "0px").removesuffix("px")),
        "gaps": sum(1 for _ in div.iter(f"{TEI}gap")),
        "supplied": sum(1 for _ in div.iter(f"{TEI}supplied")),
        "unclear": sum(len("".join(u.itertext())) for u in div.iter(f"{TEI}unclear")),
        "material": material.get("type"),
        "rights": " ".join("".join(desc.itertext()).split()) if desc is not None else "",
        "title": " ".join("".join(root.find(f".//{TEI}titleStmt/{TEI}title").itertext()).split()),
    }


def screen(release: Path) -> list[dict]:
    if sha256(release.read_bytes()).hexdigest() != ZIP_SHA256:
        raise SystemExit("release zip does not match the pinned I.Sicily v1.0.1 SHA-256")
    found = []
    with zipfile.ZipFile(release) as archive:
        for name in sorted(archive.namelist()):
            match = re.search(r"/inscriptions/(ISic\d{6})\.xml$", name)
            if not match:
                continue
            record = parse(archive.read(name))
            if (record and record["lines"] >= 3 and record["chars"] >= 30
                    and not record["gaps"] and not record["supplied"]
                    and record["unclear"] <= record["chars"] // 20):
                found.append({"id": match.group(1), **record})
    return found


def fetch(records: list[dict], dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for record in records:
        path = dest / f"{record['id']}.jpg"
        if path.exists():
            continue
        size = "2000," if record["width"] >= 2000 else "max"
        url = IMAGE.format(id=record["id"], size=size)
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                path.write_bytes(response.read())
        except OSError as error:
            print(record["id"], error)


def stage(records: list[dict], images: Path, out: Path, stratum: str) -> None:
    by_id = {r["id"]: r for r in records}
    pages = out / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    rows = []
    for isic in sorted(DRAW):
        record = by_id[isic]
        page_id = f"isicily-{isic.lower()}"
        image = cropped((images / f"{isic}.jpg").read_bytes(), DRAW[isic])
        truth = (record["text"] + "\n").encode()
        (pages / f"{SOURCE}__{page_id}.jpg").write_bytes(image)
        (pages / f"{SOURCE}__{page_id}.txt").write_bytes(truth)
        size = "2000," if record["width"] >= 2000 else "max"
        rows.append({
            "stratum": stratum,
            "source": SOURCE,
            "page_id": page_id,
            "image_sha256": sha256(image).hexdigest(),
            "truth_sha256": sha256(truth).hexdigest(),
            "truth_chars": len(record["text"]),
            "title": record["title"],
            "era": f"{year(record['not_before'])}–{year(record['not_after'])}",
            "item_url": f"https://sicily.classics.ox.ac.uk/inscription/{isic}",
            "reference_url": f"https://sicily.classics.ox.ac.uk/inscription/{isic}",
            "reference_archive_url": f"https://raw.githubusercontent.com/ISicily/ISicily/v1.0.1/inscriptions/{isic}.xml",
            "image_url": IMAGE.format(id=isic, size=size),
            "collection": "I.Sicily v1.0.1 ancient Greek stone inscriptions (Sicily)",
            "kind": "Carved ancient Greek stone inscription",
            "language": "Ancient Greek",
            "script": "Grek",
            "publication_city": "Sicily",
            "publication_country": "Italy",
            "work_url": IMAGE.format(id=isic, size=size),
            "licence_permits_images": False,
            "publish_image": False,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "licence": f"TEI XML: CC BY 4.0 ({RELEASE}). Photograph: {record['rights']}. Private research copy.",
        })
    (out / "source-pairs.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("screen", "fetch", "stage"))
    parser.add_argument("--release", type=Path, required=True, help="ISicily-1.0.1.zip")
    parser.add_argument("--images", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--stratum")
    args = parser.parse_args()
    records = screen(args.release)
    if args.command == "screen":
        for r in records:
            print(r["id"], r["not_before"], r["not_after"], r["lines"], r["chars"], r["unclear"], r["material"])
        print(len(records))
    elif args.command == "fetch":
        fetch(records, args.images)
    else:
        stage(records, args.images, args.out, args.stratum)


if __name__ == "__main__":
    main()
