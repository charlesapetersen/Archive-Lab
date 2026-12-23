#!/usr/bin/env python3
"""Stage IIP (Brown University) Hebrew-script inscriptions: EpiDoc reading text + project photographs."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
import unicodedata
import xml.etree.ElementTree as ET

SOURCE = "iip_hebrew_epigraphy"
TEXTS_SHA256 = "ae0f6ae815ad15b3de8f09d92e422089b0934f855d6f77e545d512206b1b3c0a"
TEXTS_URL = "https://codeload.github.com/Brown-University-Library/iip-texts/tar.gz/refs/heads/master"
IMAGE = "https://raw.githubusercontent.com/Brown-University-Library/iip-images/master/{name}"
TEI = "{http://www.tei-c.org/ns/1.0}"
EDITORIAL = {"supplied", "gap", "expan", "ex", "abbr", "corr", "reg", "del", "choice", "subst", "add", "rdg", "app"}
# A leading lost-text marker is kept out of the reference and not treated as a restoration.
LOST_BEFORE = {"jeru0543"}
HEBREW = re.compile(r"[א-ת]")

# Visually verified draw: (left, top, right, bottom) fractions of the upright photograph, and degrees of
# clockwise rotation. Crops remove typed captions, museum labels, drawings, scale bars and other objects.
# Capped at 40 by dropping the four smallest crops (sepp0003, sepp0005, masa0398, masa0408).
FULL = (0, 0, 1, 1)
DRAW: dict[str, tuple[tuple[float, float, float, float], int]] = {
    "bguv0105": ((.2, .26, .85, .74), 0), "einn0002": (FULL, 0),
    "eing0001": (FULL, 0), "jera0009": (FULL, 0), "jeru0065": ((0, .12, 1, .73), 0),
    "jeru0097": ((.25, .19, .85, .31), 0), "jeru0099": ((.62, .28, .9, .82), 0),
    "jeru0197": ((.24, .17, .72, .33), 0), "jeru0234": ((.53, .28, 1, .74), 0),
    "jeru0235": ((.28, .33, .72, .41), 0), "jeru0300": ((.04, .13, .96, .25), 0),
    "jeru0311": ((.04, .63, .97, .92), 0), "jeru0460": (FULL, 0), "jeru0534": (FULL, 0),
    "jeru0538": (FULL, 0), "jeru0540": (FULL, 0), "jeru0542": (FULL, 0), "jeru0543": (FULL, 0),
    "jeru0548": (FULL, 0), "jeru0558": (FULL, 0), "jeru0564": (FULL, 0), "jeru0567": (FULL, 0),
    "jeru0602": ((0, .69, 1, 1), 0), "ksus0001": (FULL, 0), "mare0140": (FULL, 0),
    "masa0429": ((.12, .52, .36, .66), 0), "masa0430": ((.12, .46, .39, .61), 0),
    "masa0432": ((.25, .49, .52, .63), 0), "masa0433": ((.09, .49, .36, .64), 0),
    "masa0434": ((.11, .48, .37, .62), 0), "masa0435": ((.13, .50, .34, .66), 0),
    "masa0441": ((.08, .04, .94, .76), 0), "masa0519": ((.10, .20, .86, .80), 0),
    "masa0571": ((0, 0, 1, .80), 0), "masa0577": ((0, 0, 1, .80), 0), "masa0585": (FULL, 0),
    "mero0001": (FULL, 90),
    "tibe0003": ((.04, .58, .68, .91), 0), "unkn0136": ((.18, .04, .76, .82), 0),
    "wham0001": ((.54, .65, .84, .83), 0),
}

CONVENTION = (
    "One visually verified photograph per inscription, cropped by a committed fraction box. Deterministic extraction "
    "of the IIP EpiDoc 'transcription' layer for records with no restorations, expansions, corrections or other "
    "editorial substitutions; where a diplomatic layer exists its letters must be identical. Lines split on lb; "
    "vowel points, dagesh and punctuation removed; word spaces as edited; Hebrew letters only."
)
CONTAMINATION = (
    "Public EpiDoc repository (CC BY-NC 4.0) and public IIP image repository; several ossuaries, the Uzziah plaque "
    "and Masada ostraca are widely reproduced, so a general model may have seen them."
)


def _walk(node: ET.Element, out: list[str]) -> None:
    tag = node.tag.removeprefix(TEI)
    if tag == "lb":
        out.append("" if node.get("break") == "no" else "\n")
    if tag not in {"note", "lb", "gap"}:
        out.append((node.text or "").replace("\n", " "))
        for child in node:
            _walk(child, out)
    out.append((node.tail or "").replace("\n", " "))


def layer_text(div: ET.Element) -> str:
    out: list[str] = []
    for child in div:
        _walk(child, out)
    text = unicodedata.normalize("NFD", "".join(out))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[.,:;+·׃־׀'\"()\[\]<>\-]", " ", text)
    lines = (" ".join(line.split()) for line in unicodedata.normalize("NFC", text).split("\n"))
    return "\n".join(line for line in lines if line)


def record(iip_id: str, data: bytes) -> dict:
    root = ET.fromstring(data)
    layers = {d.get("subtype"): d for d in root.iter(f"{TEI}div") if d.get("type") == "edition"}
    reading = layers["transcription"]
    found = {e.tag.removeprefix(TEI) for e in reading.iter()} & EDITORIAL
    if iip_id in LOST_BEFORE:
        found -= {"gap"}
    if found:
        raise SystemExit(f"{iip_id}: editorial markup {sorted(found)}")
    text = layer_text(reading)
    letters = "".join(text.split())
    if not letters or len(HEBREW.findall(letters)) != len(letters):
        raise SystemExit(f"{iip_id}: reference is not Hebrew letters only: {text!r}")
    if "diplomatic" in layers:
        other = "".join(HEBREW.findall(layer_text(layers["diplomatic"])))
        if other and other != letters:
            raise SystemExit(f"{iip_id}: diplomatic and transcription letters differ")
    lang = root.find(f".//{TEI}textLang").get("mainLang")
    date = root.find(f".//{TEI}history//{TEI}date")
    graphic = next(g.get("url") for g in root.iter(f"{TEI}graphic") if g.get("url"))
    credit = " ".join(" ".join(d.itertext()) for d in root.iterfind(f".//{TEI}facsimile//{TEI}desc"))
    title = root.find(f".//{TEI}titleStmt/{TEI}title")
    return {
        "text": text,
        "language": {"he": "Hebrew", "arc": "Aramaic"}[lang],
        "not_before": int(date.get("notBefore")),
        "not_after": int(date.get("notAfter")),
        "graphic": graphic,
        "credit": " ".join(credit.split()),
        "title": " ".join("".join(title.itertext()).split()) if title is not None else iip_id,
    }


def cropped(data: bytes, box: tuple[float, float, float, float], clockwise: int) -> bytes:
    from PIL import Image, ImageOps

    source = Image.open(BytesIO(data))
    if box == FULL and not clockwise and source.getexif().get(0x0112, 1) == 1:
        return data
    image = ImageOps.exif_transpose(source).convert("RGB")
    width, height = image.size
    image = image.crop((int(box[0] * width), int(box[1] * height), int(box[2] * width), int(box[3] * height)))
    if clockwise:
        image = image.rotate(-clockwise, expand=True)
    out = BytesIO()
    image.save(out, "JPEG", quality=95)
    return out.getvalue()


def year(value: int) -> str:
    return f"{-value} BCE" if value < 0 else f"{value} CE"


def stage(release: Path, images: list[Path], out: Path, stratum: str) -> None:
    if sha256(release.read_bytes()).hexdigest() != TEXTS_SHA256:
        raise SystemExit("iip-texts archive does not match the pinned SHA-256")
    pages = out / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    rows = []
    with tarfile.open(release) as archive:
        for iip_id in sorted(DRAW):
            item = record(iip_id, archive.extractfile(f"iip-texts-master/epidoc-files/{iip_id}.xml").read())
            source = next(d / item["graphic"] for d in images if (d / item["graphic"]).is_file())
            box, clockwise = DRAW[iip_id]
            image = cropped(source.read_bytes(), box, clockwise)
            truth = (item["text"] + "\n").encode()
            page_id = f"iip-{iip_id}"
            (pages / f"{SOURCE}__{page_id}.jpg").write_bytes(image)
            (pages / f"{SOURCE}__{page_id}.txt").write_bytes(truth)
            page = f"https://library.brown.edu/iip/viewinscr/{iip_id}/"
            rows.append({
                "stratum": stratum,
                "source": SOURCE,
                "page_id": page_id,
                "image_sha256": sha256(image).hexdigest(),
                "truth_sha256": sha256(truth).hexdigest(),
                "truth_chars": len(item["text"]),
                "title": item["title"],
                "era": f"{year(item['not_before'])}–{year(item['not_after'])}",
                "item_url": page,
                "reference_url": page,
                "reference_archive_url": TEXTS_URL,
                "image_url": IMAGE.format(name=item["graphic"]),
                "collection": "Inscriptions of Israel/Palestine (Brown University)",
                "kind": "Hebrew-script inscription or ostracon",
                "language": item["language"],
                "script": "Hebr",
                "publication_city": "Jerusalem",
                "publication_country": "Israel/Palestine",
                "work_url": IMAGE.format(name=item["graphic"]),
                "licence_permits_images": False,
                "publish_image": False,
                "over_cap": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "licence": f"EpiDoc text: CC BY-NC 4.0. Photograph: {item['credit'] or 'credited by IIP'}; "
                           "public domain or used by IIP with permission. Private research copy.",
            })
    (out / "source-pairs.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    print(len(rows), "pages")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True, help="iip-texts master tar.gz")
    parser.add_argument("--images", type=Path, required=True, action="append")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.release, args.images, args.out, args.stratum)


if __name__ == "__main__":
    main()
