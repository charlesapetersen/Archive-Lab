#!/usr/bin/env python3
"""Deterministic extractor for N392: Cartulaire de la seigneurie de Nesle (1269-1282).

Extracts 12 pure Old French two-page open spreads (11 seigneurial charters +
the dated 1271 censier opening) from the HOME-Alcar corpus (Zenodo 5600884,
CC-BY-4.0; Chantilly, Bibliotheque du chateau, Archives, serie GB, Reg. 12 /
14 F 22; TELMA edition by Xavier Helary & Christophe Jacobs, IRHT, 2006).

ALTO-XML ground truth files are extracted selectively via HTTP Range from
HOME-Alcar Database.zip (or read from --fetch-dir/alto cache). Full-resolution
JPEG images are downloaded directly from the IRHT BVMM IIIF server recorded in
HOME-Alcar_image_name_iiif_url_concordance.json.

Stages pages/ and source-pairs.jsonl under
~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-nesle-cartulary-13c/.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import pathlib
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

STRATUM = "N392"
SOURCE = "fr-nesle-cartulary-13c"
ZENODO_RECORD = "5600884"
ZENODO_DB_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD}/files/Database.zip/content"
CONCORDANCE_URL = (
    f"https://zenodo.org/api/records/{ZENODO_RECORD}"
    "/files/HOME-Alcar_image_name_iiif_url_concordance.json/content"
)
CARTULARY_FOLDER = "Nesle_Chantilly_GB_Reg12_14F22"
ITEM_URL = "https://zenodo.org/records/5600884"
EDITION_URL = "https://zenodo.org/records/5600884"

# 12 non-adjacent, bracket-free, pure Old French two-page spreads (1269-1282).
CHOSEN_PAGES = [20, 33, 36, 40, 54, 85, 88, 92, 96, 100, 104, 112]

DEFAULT_FETCH_DIR = (
    pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/fr-nesle-cartulary-13c"
)
DEFAULT_STAGE_DIR = (
    pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/fr-nesle-cartulary-13c"
)
USER_AGENT = "ArchiveSuiteBench/1.0 (https://github.com/cp1/archive-suite)"


class RemoteRangeFile(io.RawIOBase):
    """Minimal seekable read-only HTTP Range wrapper for selective zip extraction."""

    def __init__(self, url: str) -> None:
        self.url = url
        req = urllib.request.Request(
            url, headers={"Range": "bytes=0-0", "User-Agent": USER_AGENT}
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            self.size = int(r.headers["Content-Range"].split("/")[1])
        self.pos = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            self.pos = offset
        elif whence == io.SEEK_CUR:
            self.pos += offset
        elif whence == io.SEEK_END:
            self.pos = self.size + offset
        return self.pos

    def read(self, n: int | None = -1) -> bytes:
        if self.pos >= self.size:
            return b""
        end = (
            self.size - 1
            if (n is None or n < 0)
            else min(self.size - 1, self.pos + n - 1)
        )
        req = urllib.request.Request(
            self.url,
            headers={"Range": f"bytes={self.pos}-{end}", "User-Agent": USER_AGENT},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        self.pos += len(data)
        return data


def ensure_alto_and_concordance(fetch_dir: pathlib.Path, pages: list[int]) -> dict[str, str]:
    alto_dir = fetch_dir / "alto"
    alto_dir.mkdir(parents=True, exist_ok=True)
    conc_path = fetch_dir / "concordance.json"

    if not conc_path.is_file():
        req = urllib.request.Request(CONCORDANCE_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
        nesle_conc = data[CARTULARY_FOLDER]
        conc_path.write_text(json.dumps(nesle_conc, indent=2) + "\n", encoding="utf-8")
    else:
        nesle_conc = json.loads(conc_path.read_text(encoding="utf-8"))

    missing = [p for p in pages if not (alto_dir / f"{p}.xml").is_file()]
    if missing:
        rf = RemoteRangeFile(ZENODO_DB_URL)
        with zipfile.ZipFile(rf) as zf:
            for p in missing:
                member = f"Database/{CARTULARY_FOLDER}/OtherFormats/alto/{p}.xml"
                (alto_dir / f"{p}.xml").write_bytes(zf.read(member))

    return {entry["image_name"]: entry["IIIF_link"] for entry in nesle_conc}


def parse_alto_text(xml_path: pathlib.Path) -> tuple[str, int]:
    root = ET.parse(xml_path).getroot()
    ns = root.tag.split("}")[0] + "}" if root.tag.startswith("{") else ""
    lines: list[str] = []
    for tl in root.findall(f".//{ns}TextLine"):
        strs = [s.attrib.get("CONTENT", "") for s in tl.findall(f"{ns}String")]
        line = re.sub(r"[ \t]+", " ", " ".join(strs)).strip()
        if line:
            lines.append(line)
    # Join soft line-break hyphens (¬) across consecutive lines cleanly
    text = "\n".join(lines)
    text = re.sub(r"¬\s*\n\s*", "", text)
    text = text.replace("¬", "")
    text = unicodedata.normalize("NFC", text).strip()
    return text, len([ln for ln in text.splitlines() if ln.strip()])


def build_stage(fetch_dir: pathlib.Path, stage_dir: pathlib.Path, refresh_images: bool = False) -> None:
    fetch_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    iiif_by_name = ensure_alto_and_concordance(fetch_dir, CHOSEN_PAGES)
    alto_dir = fetch_dir / "alto"

    rows = []
    for pnum in CHOSEN_PAGES:
        pid = f"p{pnum:03d}"
        img_name = f"{SOURCE}__{pid}.jpg"
        txt_name = f"{SOURCE}__{pid}.txt"
        img_path = pages_dir / img_name
        txt_path = pages_dir / txt_name
        xml_path = alto_dir / f"{pnum}.xml"
        iiif_url = iiif_by_name[f"{pnum}.jpg"]

        if refresh_images or not img_path.is_file():
            req = urllib.request.Request(iiif_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                img_bytes = r.read()
            img_path.write_bytes(img_bytes)
        else:
            img_bytes = img_path.read_bytes()

        with Image.open(img_path) as im:
            width, height = im.size

        truth, n_lines = parse_alto_text(xml_path)
        txt_path.write_text(truth + "\n", encoding="utf-8")
        txt_bytes = txt_path.read_bytes()

        xml_sha = hashlib.sha256(xml_path.read_bytes()).hexdigest()
        img_sha = hashlib.sha256(img_bytes).hexdigest()
        txt_sha = hashlib.sha256(txt_bytes).hexdigest()

        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": pid,
                "source_image_name": f"{pnum}.jpg",
                "image_file": f"pages/{img_name}",
                "truth_file": f"pages/{txt_name}",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "source_alto_sha256": xml_sha,
                "width": width,
                "height": height,
                "truth_chars": len(truth),
                "truth_lines": n_lines,
                "image_url": iiif_url,
                "item_url": ITEM_URL,
                "reference_url": EDITION_URL,
                "language": "Old French",
                "script": "Latn",
                "document_date": "1269-1282",
                "era": "13c French seigneurial cartulary (Burgundy, 1269-1282)",
                "era_bucket": "1000_1500",
                "kind": "13c Old French seigneurial cartulary charters (handwritten Gothic documentary cursive)",
                "document_type": "Medieval manuscript cartulary (two-page open parchment spread, single-column seigneurial charters and dated 1271 censier opening)",
                "publication_city": "Chantilly",
                "publication_country": "France",
                "collection": "HOME-Alcar (Zenodo 5600884, CC-BY-4.0) / Chantilly, Musee Conde, Archives, serie GB, Reg. 12 (14 F 22) via IRHT BVMM IIIF",
                "contamination": (
                    "Pending CHURRO-DS audit (precheck on metadata identifiers showed 0 hits for "
                    "HOME-Alcar, Nesle, Reg 12 / 14 F 22, Zenodo 5600884; Teklia/pylaia-himanis "
                    "trained on HOME-Alcar must be excluded on this stratum)."
                ),
                "licence": "CC-BY-4.0 (HOME-Alcar Zenodo 5600884); IRHT BVMM IIIF manuscript scan",
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "Semi-diplomatic scholarly edition (TELMA, Helary & Jacobs 2006) aligned "
                    "line-by-line to manuscript spreads in HOME-Alcar ALTO-XML; abbreviations "
                    "expanded, modern punctuation/capitalization added, 13c Old French orthography "
                    "preserved; soft line-break hyphens (¬) joined across line breaks; NFC-normalized."
                ),
                "data_source": (
                    "Cartulaire de la seigneurie de Nesle (1269-1282), Chantilly MS GB Reg. 12 "
                    "(14 F 22), HOME-Alcar Zenodo 5600884 (CC-BY-4.0). Extracted deterministically "
                    "by n392_fr_nesle_cartulary_13c.py."
                ),
            }
        )

    sp = stage_dir / "source-pairs.jsonl"
    sp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"Staged {len(rows)} spreads ({sum(r['truth_chars'] for r in rows)} chars) to {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch-dir", type=pathlib.Path, default=DEFAULT_FETCH_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    ap.add_argument("--refresh-images", action="store_true")
    args = ap.parse_args()
    build_stage(args.fetch_dir, args.stage_dir, refresh_images=args.refresh_images)


if __name__ == "__main__":
    main()
