#!/usr/bin/env python3
"""Build N426: 8th-century St. Gallen original pre-Caroline parchment charters (736-764 CE).

Pairs 12 visually inspected, unclipped original parchment charter images from
e-chartae.ch (Stiftsarchiv St. Gallen; IIIF Level 2, CC-BY-NC, publish_image=false)
with the corresponding hand-proofread TEI-XML transcriptions of Hermann Wartmann's
Urkundenbuch der Abtei Sanct Gallen, Theil 1 (Zürich, 1863; Public Domain) published
under CC-BY 4.0 by the Formulae - Litterae - Chartae project (Universität Hamburg /
Akademie der Wissenschaften in Hamburg).

Covers Tier 1.a Latin slot `la-hw-merovingian-luxeuil-7c-8c`
("7c-8c Merovingian chancery & pre-Caroline Frankish bookhands").
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

STRATUM = "N426"
SOURCE = "stgallen-echartae-8c"
CLUSTER_ID = "la-stgallen-echartae-8c"
WORK_TITLE = "St. Gallen Abbey early medieval original parchment charters (736–764 CE, ChLA I–II / Wartmann I)"
TEI_NS = {"t": "http://www.tei-c.org/ns/1.0"}

CHARTERS: list[dict[str, object]] = [
    {
        "page_id": "N426_p01",
        "src_jpg": "p01_id69_w0006.jpg",
        "echartae_id": 69,
        "date": "0736-11-22",
        "shelfmark": "Bremen 5",
        "chla": "ChLA 2/161",
        "cs_number": "7",
        "scribe": "Seluester diagonus",
        "wartmann_num": 6,
        "jp2": "StiASG-Urk-Br_005r.jp2",
    },
    {
        "page_id": "N426_p02",
        "src_jpg": "p02_id146_w0007.jpg",
        "echartae_id": 146,
        "date": "0743-11-09",
        "shelfmark": "Bremen 2",
        "chla": "ChLA 2/159",
        "cs_number": "11",
        "scribe": "Hirinchus monacus",
        "wartmann_num": 7,
        "jp2": "StiASG-Urk-Br_002r.jp2",
    },
    {
        "page_id": "N426_p03",
        "src_jpg": "p04_id505_w0015.jpg",
        "echartae_id": 505,
        "date": "0752-04-14",
        "shelfmark": "I 8",
        "chla": "ChLA 1/45",
        "cs_number": "16",
        "scribe": "Bero",
        "wartmann_num": 15,
        "jp2": "StiASG-Urk-I_008r.jp2",
    },
    {
        "page_id": "N426_p04",
        "src_jpg": "p06_id353_w0018.jpg",
        "echartae_id": 353,
        "date": "0754-08-06",
        "shelfmark": "Bremen 7",
        "chla": "ChLA 2/163",
        "cs_number": "21",
        "scribe": "Liutfretus presbiter",
        "wartmann_num": 18,
        "jp2": "StiASG-Urk-Br_007r.jp2",
    },
    {
        "page_id": "N426_p05",
        "src_jpg": "p07_id310_w0019.jpg",
        "echartae_id": 310,
        "date": "0754-10-27",
        "shelfmark": "I 10",
        "chla": "ChLA 1/46",
        "cs_number": "22",
        "scribe": "Liutfritus presbiter",
        "wartmann_num": 19,
        "jp2": "StiASG-Urk-I_010r.jp2",
    },
    {
        "page_id": "N426_p06",
        "src_jpg": "p08_id506_w0021.jpg",
        "echartae_id": 506,
        "date": "0756-12-15",
        "shelfmark": "I 13",
        "chla": "ChLA 1/49",
        "cs_number": "24",
        "scribe": "Arnulfus",
        "wartmann_num": 21,
        "jp2": "StiASG-Urk-I_013r.jp2",
    },
    {
        "page_id": "N426_p07",
        "src_jpg": "p09_id166_w0023.jpg",
        "echartae_id": 166,
        "date": "0758-10-27",
        "shelfmark": "I 16",
        "chla": "ChLA 1/51",
        "cs_number": "26",
        "scribe": "Theotbaldus monachus",
        "wartmann_num": 23,
        "jp2": "StiASG-Urk-I_016r.jp2",
    },
    {
        "page_id": "N426_p08",
        "src_jpg": "p10_id315_w0026.jpg",
        "echartae_id": 315,
        "date": "0760-08-20",
        "shelfmark": "I 22",
        "chla": "ChLA 1/56",
        "cs_number": "27",
        "scribe": "Ilteri presbiter",
        "wartmann_num": 26,
        "jp2": "StiASG-Urk-I_022r.jp2",
    },
    {
        "page_id": "N426_p09",
        "src_jpg": "p11_id141_w0027.jpg",
        "echartae_id": 141,
        "date": "0761-03-27",
        "shelfmark": "I 17",
        "chla": "ChLA 1/52",
        "cs_number": "28",
        "scribe": "Audoinus lector",
        "wartmann_num": 27,
        "jp2": "StiASG-Urk-I_017r.jp2",
    },
    {
        "page_id": "N426_p10",
        "src_jpg": "p12_id508_w0031.jpg",
        "echartae_id": 508,
        "date": "0761-07-29",
        "shelfmark": "I 24",
        "chla": "ChLA 1/58",
        "cs_number": "32",
        "scribe": "Pertcauzus",
        "wartmann_num": 31,
        "jp2": "StiASG-Urk-I_024r.jp2",
    },
    {
        "page_id": "N426_p11",
        "src_jpg": "p14_id317_w0038.jpg",
        "echartae_id": 317,
        "date": "0763-10-11",
        "shelfmark": "I 27",
        "chla": "ChLA 1/59",
        "cs_number": "38",
        "scribe": "Maginratus presbiter",
        "wartmann_num": 38,
        "jp2": "StiASG-Urk-I_027r.jp2",
    },
    {
        "page_id": "N426_p12",
        "src_jpg": "p15_id319_w0041.jpg",
        "echartae_id": 319,
        "date": "0764-04-24",
        "shelfmark": "I 31",
        "chla": "ChLA 1/62",
        "cs_number": "41",
        "scribe": "Elis presbiter",
        "wartmann_num": 41,
        "jp2": "StiASG-Urk-I_031r.jp2",
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def crop_black_backdrop(im: Image.Image, threshold: int = 25, pad: int = 24) -> Image.Image:
    rgb = im.convert("RGB")
    mask = rgb.convert("L").point(lambda p: 255 if p > threshold else 0)
    bbox = mask.getbbox()
    if not bbox:
        return rgb
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(rgb.width, bbox[2] + pad)
    y1 = min(rgb.height, bbox[3] + pad)
    return rgb.crop((x0, y0, x1, y1))


def extract_tei_text(xml_path: Path) -> str:
    root = ET.fromstring(xml_path.read_text(encoding="utf-8"))
    body = root.find(".//t:text/t:body", TEI_NS)
    if body is None:
        raise ValueError(f"Missing TEI body in {xml_path}")
    raw = "".join(body.itertext())
    # Collapse horizontal/vertical XML indentation whitespace cleanly
    text = re.sub(r"\s+", " ", raw).strip()
    # Clean spurious spaces before sentence punctuation introduced by XML word elements
    text = re.sub(r"\s+([.,;:!?])", r"\1", text)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images-dir", type=Path, required=True)
    parser.add_argument("--xml-dir", type=Path, required=True)
    parser.add_argument("--stage-dir", type=Path, required=True)
    args = parser.parse_args()

    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    script_sha = sha256_bytes(Path(__file__).read_bytes())

    pairs = []
    for entry in CHARTERS:
        pid = str(entry["page_id"])
        src_jpg = args.images_dir / str(entry["src_jpg"])
        wnum = int(entry["wartmann_num"])  # type: ignore[arg-type]
        xml_path = args.xml_dir / f"wartmann{wnum:04d}.xml"

        if not src_jpg.exists():
            raise FileNotFoundError(src_jpg)
        if not xml_path.exists():
            raise FileNotFoundError(xml_path)

        im = Image.open(src_jpg)
        cropped = crop_black_backdrop(im)
        out_png_name = f"{SOURCE}__{pid}.png"
        out_png = pages_dir / out_png_name
        cropped.save(out_png, format="PNG")
        img_bytes = out_png.read_bytes()

        truth_text = extract_tei_text(xml_path) + "\n"
        out_txt_name = f"{SOURCE}__{pid}.txt"
        out_txt = pages_dir / out_txt_name
        truth_bytes = truth_text.encode("utf-8")
        out_txt.write_bytes(truth_bytes)

        ech_id = int(entry["echartae_id"])  # type: ignore[arg-type]
        jp2 = str(entry["jp2"])
        image_url = (
            f"https://www.e-chartae.ch/loris/images/documents/{ech_id}/{jp2}/full/2400,/0/default.jpg"
        )
        ref_url = f"https://www.e-chartae.ch/charters/view/{ech_id}"
        tei_url = (
            "https://raw.githubusercontent.com/Formulae-Litterae-Chartae/formulae-open/"
            f"master/data/stgallen/wartmann{wnum:04d}/stgallen.wartmann{wnum:04d}.lat001.xml"
        )

        pairs.append(
            {
                "collection": WORK_TITLE,
                "contamination": (
                    "Checked via churro_audit_stream.py against CHURRO-DS cbeaba69; "
                    f"see {STRATUM}-churro-audit.json for scope and results."
                ),
                "convention": (
                    "Transcribe the single parchment charter recto left-to-right, top-to-bottom "
                    "in Latin following the diplomatic reading of Wartmann (1863) / Formulae-Litterae-Chartae. "
                    "Preserve medieval orthography, personal/place names, and scribal subscriptions "
                    "(crosses † where edited). Omit modern pencil shelfmarks added by the archive. "
                    "Score with extension-v1."
                ),
                "doc_type": "handwriting",
                "document_date": str(entry["date"]),
                "edition_url": f"https://github.com/Formulae-Litterae-Chartae/formulae-open/tree/master/data/stgallen/wartmann{wnum:04d}",
                "era": "8c pre-Caroline / Merovingian-tradition Alemannic documentary hand (736–764 CE)",
                "extraction_script_sha256": script_sha,
                "gt_origin": "external-human-unreviewed",
                "height": cropped.height,
                "image": f"pages/{out_png_name}",
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": image_url,
                "item_url": ref_url,
                "kind": f"8c pre-Caroline original Latin parchment charter — {entry['scribe']} ({entry['date'][:4]})",
                "language": "Latin",
                "licence": (
                    "Scan: Stiftsarchiv St. Gallen via e-chartae.ch (CC BY-NC; publish_image=false). "
                    "Transcription: Urkundenbuch der Abtei Sanct Gallen I (Wartmann 1863, Public Domain) / "
                    "Formulae - Litterae - Chartae Projekt TEI-XML (CC BY 4.0)."
                ),
                "licence_permits_images": False,
                "mode": cropped.mode,
                "page_id": pid,
                "publication_country": "CH",
                "publish_image": False,
                "reference_url": tei_url,
                "script": "Latn",
                "source": SOURCE,
                "source_archive_sha256": sha256_bytes(xml_path.read_bytes()),
                "source_cluster_id": CLUSTER_ID,
                "source_filename": out_png_name,
                "source_page": f"StiASG {entry['shelfmark']} ({entry['chla']}, CS {entry['cs_number']}, Wartmann I nr. {wnum}, {entry['date']}, scribe {entry['scribe']})",
                "source_work": WORK_TITLE,
                "stratum": STRATUM,
                "truth": f"pages/{out_txt_name}",
                "truth_chars": len(truth_text.strip()),
                "truth_lines": sum(1 for ln in truth_text.splitlines() if ln.strip()),
                "truth_sha256": sha256_bytes(truth_bytes),
                "width": cropped.width,
                "echartae_id": ech_id,
                "chla": entry["chla"],
                "cs_number": entry["cs_number"],
                "scribe": entry["scribe"],
                "wartmann_num": wnum,
            }
        )

    pairs_path = args.stage_dir / "source-pairs.jsonl"
    pairs_bytes = (
        "\n".join(json.dumps(r, ensure_ascii=False) for r in pairs) + "\n"
    ).encode("utf-8")
    pairs_path.write_bytes(pairs_bytes)

    digest_items = []
    for r in pairs:
        digest_items.append(f"{r['image']}:{r['image_sha256']}")
        digest_items.append(f"{r['truth']}:{r['truth_sha256']}")
    draw_sha = sha256_bytes(("\n".join(digest_items) + "\n").encode("utf-8"))

    total_chars = sum(r["truth_chars"] for r in pairs)
    print(f"Built {len(pairs)} pages in {args.stage_dir}")
    print(f"Total chars: {total_chars:,}")
    print(f"draw_sha256: {draw_sha}")
    print(f"script_sha256: {script_sha}")
    for r in pairs:
        print(
            f"  {r['page_id']}: {r['width']}x{r['height']} {r['mode']} | "
            f"{r['document_date']} | {r['chla']:10s} | W{r['wartmann_num']:04d} | "
            f"{r['scribe']:20s} | {r['truth_chars']:5d} chars"
        )


if __name__ == "__main__":
    main()
