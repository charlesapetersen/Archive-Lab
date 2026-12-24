#!/usr/bin/env python3
"""Stage I.Sicily v1.0.1 Elymian ceramic inscriptions (500-480 BCE, archaic Greek script)."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

RELEASE = "I.Sicily v1.0.1, DOI 10.5281/zenodo.23210545"
ZIP_SHA256 = None  # checked and printed at runtime if --expected-sha256 passed
SOURCE = "isicily_elymian_ceramic"
TEI = "{http://www.tei-c.org/ns/1.0}"
SKIP = {"ex", "note", "desc", "figDesc", "corr", "reg", "del", "supplied", "gap", "rdg"}
IMAGE_URL = "https://cantaloupe.classics.ox.ac.uk/iiif/3/ISicily!{id}_tiled.tif/full/2400,/0/default.jpg"

# Visually verified draw: (left, top, right, bottom) fractions of the CSAD photograph.
# Crops remove DAI color charts, rulers, plastic display labels, and museum inventory marks.
DRAW: dict[str, tuple[float, float, float, float]] = {
    "ISic020288": (0.18, 0.56, 0.49, 0.96),
    "ISic020292": (0.02, 0.52, 0.45, 0.94),
    "ISic020298": (0.02, 0.34, 0.46, 0.86),
    "ISic020300": (0.05, 0.60, 0.44, 0.95),
    "ISic020304": (0.12, 0.24, 0.46, 0.95),
    "ISic020306": (0.12, 0.58, 0.48, 0.95),
    "ISic020313": (0.10, 0.30, 0.78, 0.82),
    "ISic020317": (0.00, 0.00, 1.00, 1.00),
    "ISic020319": (0.14, 0.04, 0.92, 0.98),
    "ISic020320": (0.04, 0.24, 0.56, 0.92),
    "ISic020322": (0.19, 0.49, 0.41, 0.81),
    "ISic020323": (0.24, 0.20, 0.56, 0.72),
    "ISic020368": (0.06, 0.20, 0.96, 0.94),
    "ISic020370": (0.06, 0.14, 0.90, 0.83),
    "ISic020371": (0.14, 0.58, 0.51, 0.95),
}

# Multi-fragment / multi-face entries: select only the textpart visible in the primary photograph.
TEXTPART_FILTER: dict[str, tuple[str, str]] = {
    "ISic020323": ("fragment-physical", "b"),
    "ISic020371": ("section", "a"),
}

CONVENTION = (
    "One visually verified Oxford CSAD photograph per incised ceramic sherd (15 distinct artifacts from Segesta, "
    "500-480 BCE), cropped by a committed fraction box to remove DAI color charts, rulers, plastic display labels, "
    "and modern inventory numbers. Deterministic extraction from I.Sicily v1.0.1 EpiDoc primary edition "
    "(fragment b only for ISic020323; section a only for ISic020371, matching the primary photo): skip expansions, "
    "notes, corrections, regularisations, supplements, and gaps (tails kept); split lines on <lb>; strip combining "
    "diacritics; uppercase archaic Greek letters (preserving digamma Ϝ and heta Ͱ/H as encoded in EpiDoc); NFC."
)


def sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def normalize_line(raw: str) -> str:
    # Decompose to strip editorial combining marks (macron, breathing, accents), then uppercase.
    decomposed = unicodedata.normalize("NFD", raw)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    kept = "".join(ch for ch in stripped if ch.isalpha() or ch.isspace())
    kept = re.sub(r"[ \t]+", " ", kept).strip()
    return unicodedata.normalize("NFC", kept.upper())


def extract_visible_text(root: ET.Element, iid: str) -> str:
    ed = root.find(f".//{TEI}div[@type='edition']")
    if ed is None:
        raise ValueError(f"{iid}: missing edition div")
    target = ed
    if iid in TEXTPART_FILTER:
        subtype, n_val = TEXTPART_FILTER[iid]
        found = ed.find(f".//{TEI}div[@type='textpart'][@subtype='{subtype}'][@n='{n_val}']")
        if found is None:
            raise ValueError(f"{iid}: missing textpart {subtype}={n_val}")
        target = found

    parts: list[str] = []

    def walk(node: ET.Element) -> None:
        tag = node.tag.split("}")[-1]
        if tag in SKIP:
            if node.tail:
                parts.append(node.tail)
            return
        if tag == "lb":
            parts.append("\n")
        if node.text:
            parts.append(node.text)
        for child in node:
            walk(child)
        if node.tail:
            parts.append(node.tail)

    walk(target)
    lines = [normalize_line(line) for line in "".join(parts).splitlines()]
    lines = [line for line in lines if line]
    if not lines:
        raise ValueError(f"{iid}: empty visible text")
    return "\n".join(lines) + "\n"


def crop_image(data: bytes, box: tuple[float, float, float, float]) -> bytes:
    with Image.open(BytesIO(data)) as im:
        im = im.convert("RGB")
        w, h = im.size
        left, top, right, bottom = (
            int(round(box[0] * w)),
            int(round(box[1] * h)),
            int(round(box[2] * w)),
            int(round(box[3] * h)),
        )
        cropped = im.crop((left, top, right, bottom))
        out = BytesIO()
        cropped.save(out, format="JPEG", quality=92, optimize=True)
        return out.getvalue()


def extract_title(root: ET.Element, iid: str) -> str:
    t = root.find(f".//{TEI}titleStmt/{TEI}title")
    if t is not None:
        text = re.sub(r"\s+", " ", "".join(t.itertext())).strip()
        if text:
            return text
    return f"Elymian ceramic inscription {iid}"


def extract_credit(root: ET.Element) -> str:
    g = root.find(f".//{TEI}graphic")
    if g is not None:
        d = g.find(f"{TEI}desc")
        if d is not None:
            txt = re.sub(r"\s+", " ", "".join(d.itertext())).strip()
            if txt:
                return txt
    return "Oxford CSAD IIIF photograph (private research copy)"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", type=Path, required=True)
    ap.add_argument("--images-dir", type=Path, required=True)
    ap.add_argument("--stage-dir", type=Path, required=True)
    ap.add_argument("--stratum", type=str, default="N214")
    ap.add_argument("--expected-zip-sha256", type=str, default=None)
    args = ap.parse_args()

    zip_bytes = args.zip.read_bytes()
    actual_sha = sha256_bytes(zip_bytes)
    if args.expected_zip_sha256 and actual_sha != args.expected_zip_sha256:
        raise SystemExit(f"ZIP SHA-256 mismatch: {actual_sha} != {args.expected_zip_sha256}")
    print(f"ZIP SHA-256: {actual_sha}")

    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    with zipfile.ZipFile(BytesIO(zip_bytes)) as zf:
        for iid, box in sorted(DRAW.items()):
            xml_member = f"ISicily-1.0.1/inscriptions/{iid}.xml"
            root = ET.fromstring(zf.read(xml_member))
            truth = extract_visible_text(root, iid)
            truth_bytes = truth.encode("utf-8")

            img_path = args.images_dir / f"{iid}.jpg"
            if not img_path.exists():
                raise FileNotFoundError(f"Missing image: {img_path}")
            cropped_bytes = crop_image(img_path.read_bytes(), box)

            with Image.open(BytesIO(cropped_bytes)) as cim:
                cw, ch = cim.size

            page_id = f"isicily-{iid.lower()}"
            img_name = f"{SOURCE}__{page_id}.jpg"
            txt_name = f"{SOURCE}__{page_id}.txt"
            (pages_dir / img_name).write_bytes(cropped_bytes)
            (pages_dir / txt_name).write_bytes(truth_bytes)

            date_el = root.find(f".//{TEI}origDate")
            date_text = (date_el.text or "").strip() if date_el is not None else "500–480 BCE"
            if not date_text:
                date_text = "500–480 BCE"
            url = IMAGE_URL.format(id=iid) if iid != "ISic020317" else IMAGE_URL.format(id=iid).replace("/2400,/", "/max/")
            ref_url = f"https://sicily.classics.ox.ac.uk/inscription/{iid}"
            credit = extract_credit(root)
            rows.append({
                "collection": "I.Sicily v1.0.1 Elymian incised ceramic inscriptions (Segesta, Sicily)",
                "contamination": (
                    "Public EpiDoc TEI repository (CC BY 4.0) and public Oxford IIIF images. "
                    "CHURRO-DS cbeaba69 audit run at freeze: no manifest duplicate, intra-draw duplicate, "
                    "image-SHA-256, passage or held-out perceptual match."
                ),
                "convention": CONVENTION,
                "era": "500–480 BCE",
                "image_file": f"pages/{img_name}",
                "image_sha256": sha256_bytes(cropped_bytes),
                "image_url": url,
                "item_url": ref_url,
                "kind": "Incised archaic Greek-script Elymian ceramic inscription",
                "language": "Elymian",
                "licence": f"TEI XML: CC BY 4.0 ({RELEASE}). Photograph: {credit}. Private research copy.",
                "licence_permits_images": False,
                "over_cap": False,
                "page_id": page_id,
                "publication_city": "Segesta, Sicily",
                "publication_country": "Italy",
                "publish_image": False,
                "reference_archive_url": f"https://raw.githubusercontent.com/ISicily/ISicily/v1.0.1/inscriptions/{iid}.xml",
                "reference_url": ref_url,
                "script": "Grek",
                "source": SOURCE,
                "stratum": args.stratum,
                "title": extract_title(root, iid),
                "truth_chars": len(truth),
                "truth_file": f"pages/{txt_name}",
                "truth_sha256": sha256_bytes(truth_bytes),
                "work_url": url,
            })
            print(f"  {iid}: {cw:4d}x{ch:<4d} | {len(truth.splitlines())}L {len(truth):2d}ch | {truth.strip().replace(chr(10), ' / ')}")

    sp_path = args.stage_dir / "source-pairs.jsonl"
    sp_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    total_lines = sum(len((pages_dir / f"{SOURCE}__{r['page_id']}.txt").read_text(encoding="utf-8").splitlines()) for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"\nStaged {len(rows)} artifacts, {total_lines} lines, {total_chars} chars -> {sp_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
