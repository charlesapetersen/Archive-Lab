#!/usr/bin/env python3
"""Stage N300: Vilne Yiddish Handwritten Dataset (1914-1935 Eastern Yiddish cursive, 15 pages).

Source:
  Sergii Gurbych (Vilnius University, CAPADHY project), *Vilne Yiddish Handwritten
  Dataset (HTR, 205 pages)*, Zenodo v1.0 (published 2025-11-13,
  https://doi.org/10.5281/zenodo.17602362, `VilneYiddish_dataset_v1.zip`,
  565,951,310 bytes, SHA-256
  `7429bea3a80962759dae4fbc8982dabf7d33a29fda6c01528e11cc3caf53c079`).
  Zenodo metadata license field and README.txt state CC-BY-4.0 (the HTML
  description footer contains a boilerplate CC-BY-NC-SA 4.0 line; noted here
  and images remain non-published with `publish_image: false`).

Archival repositories represented in this 15-page multi-writer draw:
  - YIVO Institute for Jewish Research (New York), RG 4 *Autobiographies of
    Jewish Youth in Poland* (files `3607_*`, `page_*_3614`, `page_Gitelman*`,
    `page_10`, `page_12`).
  - Martynas Mažvydas National Library of Lithuania, Department of Jewish
    Manuscripts (Vilnius; files `20240508_*`, `20250303_*`).
  - Central State Historical Archives of Ukraine (Lviv), Fond 342, Ahwa
    Zionist Youth Organization correspondence, 1935 (files `242-*`).

Language & Script:
  Eastern Yiddish in handwritten Hebrew cursive script (ISO 639-3 `yid`/`ydd`,
  BCP-47 `yi-Hebr`, Tier 1.b coverage slot `yi-hw-19c-20c-cursive`).
  Distinct 20th-century Eastern Yiddish archival cursive hands from N179
  (early modern Western Yiddish cursive) and E11 (Vaybertaytsh print).

Truth:
  Manually corrected line-level Unicode transcriptions in eScriptorium PAGE-XML
  (`TextRegion > TextLine > TextEquiv > Unicode`), NFC-normalized.
  Kept conservatively at Tier 2 (`external-human-unreviewed`).

Mechanical transforms:
  - Order `TextRegion` blocks top-to-bottom by each region's minimum line `y`
    coordinate (fixing out-of-order address header regions such as `242_69_7`),
    preserving document line order inside each region.
  - Extract non-empty `TextEquiv/Unicode` strings, strip trailing/leading line
    whitespace, join lines with `\\n`, and NFC-normalize.

Exposure note:
  The companion Kraken model `vilne_yiddish_8a.mlmodel`
  (`doi:10.5281/zenodo.18368111`, CC-BY-NC-SA 4.0) was trained on this dataset.
  Treat `Vilne Yiddish Hand 1` / `vilne_yiddish_8a` as exposed / excluded on
  N300.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET
from typing import Any

from PIL import Image

STRATUM = "N300"
SOURCE = "zenodo-17602362-vilne-yiddish-htr"
DOI_URL = "https://doi.org/10.5281/zenodo.17602362"
ZIP_URL = "https://zenodo.org/api/records/17602362/files/VilneYiddish_dataset_v1.zip/content"
EXPECTED_ZIP_SHA256 = "7429bea3a80962759dae4fbc8982dabf7d33a29fda6c01528e11cc3caf53c079"
DEFAULT_UNZIP_DIR = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/w52-yi-vilne-unzip/VilneYiddish_dataset_v1"
)

# (stem, image_filename, expected_image_sha256, expected_xml_sha256, collection_label)
PAGES: list[tuple[str, str, str, str, str]] = [
    (
        "20240508_143939213",
        "20240508_143939213.jpg",
        "4f41a202a37fda1f5a06e2b130d862e6975dc5dd390e3b9bcb2e3318b7c5d87c",
        "9dce54992eb41dbeb9f0a40c8ccb725a89ebbb874507e094ec9c90c2fbd9fa4a",
        "NLL Vilnius — WWI memoir (Tisha b'Av p. 1)",
    ),
    (
        "20240508_145544237",
        "20240508_145544237.jpg",
        "e1b05c1baa53f22cdeb836dd9d7496d3512ef075a29a05c580533ddd8e8511d8",
        "1cca1984982772a4962e36ac556cc236c99282802068a96d0dd03f76794fbc60",
        "NLL Vilnius — WWI occupation memoir",
    ),
    (
        "20250303_161033367",
        "20250303_161033367.jpg",
        "6ac889c0feca6d29a944489c11535864d702a06abacaff354baa43e8203aab60",
        "0149287cd20289a6e42a3ae06775f6ce1edb051fd3333eab879dd2888ac74a68",
        "NLL Vilnius — 1914 war memoir p. 1",
    ),
    (
        "20250303_161133765",
        "20250303_161133765.jpg",
        "ed65f3752265ed7a82d9247f1cd70365a76c5268514a53ccfbf2baa9ec7ab383",
        "ea19aa579c69164f7ebc4d6701c4a73b158d4b97d2c03dd58ccb818b15ed3ea8",
        "NLL Vilnius — 1914 war memoir",
    ),
    (
        "242-1-64-14",
        "242-1-64-14.jpg",
        "cfecf1d323b90d3485c8e3bd4e97cffc45f59b4da116f3300e5282d6b66367d7",
        "1d62867af45dee4e739fe4317fd4f61d81dd78c8f08f399cd36ac1e5965b44b0",
        "CDIAK Lviv Fond 342 — Ahwa letter (Targowiska, 8.IV.1935)",
    ),
    (
        "242-1-64-57",
        "242-1-64-57.jpg",
        "1fe92debc81eed0d448cde38a2ec2e85678003670d7b329f28834b99763debd8",
        "ac52d7e233d974322541b1336cff9f317a98672004222a803d62767e0c0627b2",
        "CDIAK Lviv Fond 342 — Ahwa letter (Tartaków)",
    ),
    (
        "242_69_7",
        "242_69_7.jpg",
        "499760f8ebc3783ec316356f85bfebcfcfe716f74c87253ccba1d1d3994d3a5c",
        "1ecaa07d8438b5048f904e13321b9f698cb5336f4ed122bf70338f819a9f8a39",
        "CDIAK Lviv Fond 342 — Ahwa letter (27.5.1935)",
    ),
    (
        "3607_page10",
        "3607_page10.png",
        "62ed6e7ef65885b9a821edd5324a40a294c3865c4a50ea80de8be60e0a42edbb",
        "82e7cb354e78d75ead3af89fbda8c2129cf3eeef5f9b35bc4a9211ab0001f1d6",
        "YIVO RG 4 #7 (Chernigov, 1932) stamped 135653",
    ),
    (
        "3607_page11",
        "3607_page11.png",
        "b51e194202f895a8490c0b22b7ade35f7d644769cc1c9879b8696e4546a4d3c5",
        "0df72c9f306e98f831e2671258f31d880a07acb291a16c419af2eebb05c13ede",
        "YIVO RG 4 #7 (Chernigov, 1932)",
    ),
    (
        "page_10_3614",
        "page_10_3614.png",
        "851f474fcbd340595976d81a89f921a056682ee0b67d03c4e4dd354b51608187",
        "9a25fb98f84d29d04bb9e7efd9c4c8278ac76a750702210211e2d84aa2c1143e",
        "YIVO RG 4 #26 (Eyner fun folk, 1932)",
    ),
    (
        "page_11_3614",
        "page_11_3614.png",
        "a8c5a9c369777bb323ff418b55d3728189c111c22184db43c70fe8d8bb2ccdd5",
        "9e657757cfc9a2147e4829e3188463b1758930b4c9e1af4cd3c22a6704167942",
        "YIVO RG 4 #26 (Eyner fun folk, 1932) stamped 136244",
    ),
    (
        "page_Gitelman10",
        "page_Gitelman10.png",
        "f068f36fe6b50ea173cae67079deaf3b0d74bab114196b9881f519c9cf576100",
        "399cd71de397fdf94289819f60a569433b76435bbc41cdab0a646075ac360288",
        "YIVO RG 4 #206 (Z. Gitelman, 1934-1935) stamped 130228",
    ),
    (
        "page_Gitelman11",
        "page_Gitelman11.png",
        "cb873f8378a79165c012aa0ad9badc737943365aa3d455f65658845e70e79d65",
        "77b0f8a568318c4d33fef714d73526d37ee0cdbb17e494f85ab7d7c9d796ad62",
        "YIVO RG 4 #206 (Z. Gitelman, 1934-1935)",
    ),
    (
        "page_10",
        "page_10.png",
        "0a461423dcd3558a6a69ee4867031bf5a79d4c6db26f4c6ec7fc682a6de38604",
        "fff71eaa414faec07c484440850ccfa7f39b2f854766a7cab412ce922660cfca",
        "YIVO RG 4 #192 (Ben-Tikvah, 1934) stamped 136655",
    ),
    (
        "page_12",
        "page_12.png",
        "cf055c23a5fcb3c21402251c5ef941cd112747b6d871c5826902593921cead53",
        "8b3b8491ea0e743902ea17ac75dfad1c1806ceaee09541c6c6d2d935b5dae3c0",
        "YIVO RG 4 #192 (Ben-Tikvah, 1934)",
    ),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def line_min_y(line_el: ET.Element) -> int:
    ys: list[int] = []
    for ch in line_el:
        if ch.tag.endswith("Coords"):
            pts = ch.attrib.get("points", "")
            for tok in pts.split():
                parts = tok.split(",")
                if len(parts) == 2:
                    try:
                        ys.append(int(float(parts[1])))
                    except ValueError:
                        pass
    return min(ys) if ys else 0


def extract_pagexml_text(xml_path: pathlib.Path) -> str:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    regions: list[tuple[int, int, list[str]]] = []
    for idx, region in enumerate(root.iter()):
        if not region.tag.endswith("TextRegion"):
            continue
        lines: list[str] = []
        region_ys: list[int] = []
        for el in region:
            if not el.tag.endswith("TextLine"):
                continue
            txt = ""
            for ch in el:
                if ch.tag.endswith("TextEquiv"):
                    for sub in ch:
                        if sub.tag.endswith("Unicode") and sub.text:
                            txt = sub.text.strip()
            if txt:
                lines.append(txt)
                region_ys.append(line_min_y(el))
        if lines:
            regions.append((min(region_ys), idx, lines))
    regions.sort(key=lambda t: (t[0], t[1]))
    all_lines = [line for _, _, rlines in regions for line in rlines]
    return unicodedata.normalize("NFC", "\n".join(all_lines))


def stage(data_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []

    for idx, (stem, img_name, exp_img_sha, exp_xml_sha, label) in enumerate(PAGES, start=1):
        img_src = data_dir / img_name
        xml_src = data_dir / f"{stem}.xml"
        if not img_src.is_file():
            raise FileNotFoundError(f"Missing image: {img_src}")
        if not xml_src.is_file():
            raise FileNotFoundError(f"Missing XML: {xml_src}")

        img_bytes = img_src.read_bytes()
        img_sha = sha256_bytes(img_bytes)
        if img_sha != exp_img_sha:
            raise ValueError(f"{img_name}: image sha256 mismatch: {img_sha} != {exp_img_sha}")

        xml_sha = sha256_file(xml_src)
        if xml_sha != exp_xml_sha:
            raise ValueError(f"{stem}.xml: xml sha256 mismatch: {xml_sha} != {exp_xml_sha}")

        txt = extract_pagexml_text(xml_src)
        if not txt.strip():
            raise ValueError(f"{stem}: empty extracted text")
        txt_bytes = (txt + "\n").encode("utf-8")

        page_id = f"{idx:02d}_{stem}"
        ext = img_src.suffix.lower()
        img_dst = pages_dir / f"{SOURCE}__{page_id}{ext}"
        txt_dst = pages_dir / f"{SOURCE}__{page_id}.txt"
        img_dst.write_bytes(img_bytes)
        txt_dst.write_bytes(txt_bytes)

        with Image.open(img_dst) as im:
            w, h = im.size

        rec: dict[str, Any] = {
            "collection": "Vilne Yiddish Handwritten Dataset (Zenodo 10.5281/zenodo.17602362; YIVO RG 4, NLL Vilnius, CDIAK Lviv Fond 342)",
            "collection_label": label,
            "contamination": "Companion Kraken model vilne_yiddish_8a.mlmodel (doi:10.5281/zenodo.18368111) trained on this dataset; excluded from evaluation. Pinned CHURRO-DS cbeaba69 audit clean: 0 metadata/passage/image/heldout-perceptual hits.",
            "convention": "Manually corrected line-level eScriptorium PAGE-XML Unicode transcriptions ordered top-to-bottom by TextRegion min-y, NFC-normalized.",
            "edition_url": DOI_URL,
            "era": "1914-1935",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_file": f"pages/{img_dst.name}",
            "image_sha256": img_sha,
            "image_url": ZIP_URL,
            "item_url": DOI_URL,
            "kind": "20th-century interwar Eastern Yiddish handwritten correspondence & memoirs",
            "language": "Yiddish",
            "licence": "CC-BY-4.0 (Zenodo metadata & README; HTML description footer notes CC-BY-NC-SA 4.0)",
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": idx,
            "publish_image": False,
            "reference_url": DOI_URL,
            "reference_xml_sha256": xml_sha,
            "script": "Hebr",
            "source": SOURCE,
            "source_page": idx,
            "source_zip_sha256": EXPECTED_ZIP_SHA256,
            "stratum": STRATUM,
            "truth_chars": len(txt),
            "truth_file": f"pages/{txt_dst.name}",
            "truth_lines": len(txt.splitlines()),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
        }
        records.append(rec)

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode(
            "utf-8"
        )
    )
    return {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(records),
        "total_chars": sum(r["truth_chars"] for r in records),
        "total_lines": sum(r["truth_lines"] for r in records),
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest": draw_digest,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=pathlib.Path, default=DEFAULT_UNZIP_DIR)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.data_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
