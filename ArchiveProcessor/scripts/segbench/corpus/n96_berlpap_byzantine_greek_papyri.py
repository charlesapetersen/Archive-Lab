#!/usr/bin/env python3
"""Freeze N96: 24 Byzantine Egyptian Greek documentary papyri (6th–7th c. CE, Berlpap + DDbDP EpiDoc XML)."""
from __future__ import annotations

import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import common as corpus
import extension_manifest as ext

STRATUM = "N96"
SOURCE = "berlpap-ddbdp-byzantine-greek-papyri"
IDP_DATA_URL = "https://github.com/papyri/idp.data"
BERLPAP_URL = "https://berlpap.smb.museum/"

DROP_TAGS = {
    "supplied",
    "ex",
    "reg",
    "corr",
    "rdg",
    "note",
    "desc",
    "figDesc",
    "head",
    "certainty",
    "gap",
    "space",
    "handShift",
    "milestone",
    "figure",
    "g",
    "del",
}

# Excluded after visual contact-sheet QC:
# - tm37087: heavily fragmented center
# - tm43017: faint ink with large diagonal cancellation cross
# Excluded after exact-date audit (not 6th–7th c. CE):
# - tm30792 (3rd c.), tm28107 (2nd c.), tm28246 (2nd–3rd c.), tm28106 (2nd c.),
#   tm30948 (3rd c.), tm34036 (early 4th c.)
DEFAULT_EXCLUDE_TM = {
    "37087",
    "43017",
    "30792",
    "28107",
    "28246",
    "28106",
    "30948",
    "34036",
}

LICENCE = (
    "Transcriptions: Duke Databank of Documentary Papyri (DDbDP) via papyri/idp.data "
    "(https://github.com/papyri/idp.data, CC BY 3.0). "
    "Digital images & catalog metadata: Staatliche Museen zu Berlin — Berliner Papyrusdatenbank "
    "(https://berlpap.smb.museum/, study/research terms); publish_image=false."
)

CONVENTION = (
    "Diplomatic original-script Greek Unicode (NFC-normalized; zero transliteration, zero LLM edits) "
    "extracted deterministically from DDbDP EpiDoc XML (<div type='edition'>) in papyri/idp.data. "
    "Leiden editorial markup is handled deterministically: drops <supplied> editorial restorations, "
    "<ex> abbreviation expansions, <reg> regularizations, <corr> corrections, <rdg> apparatus variants, "
    "<del> crossed-out text, <gap>/<space>/<note>/<desc>/<head>/<milestone>/<handShift>/<certainty>/"
    "<figure>/<figDesc>/<g>; retains directly attested diplomatic text (<unclear>, <orig>, <sic>, <lem>, "
    "<abbr>, <num>, <add>, <surplus>, <hi>, <subst>). Line breaks follow <lb/>; per-line spaces/tabs are "
    "collapsed to single spaces and empty lines are dropped. Each witness is a single-image, single-textpart "
    "6th–7th century CE Byzantine Egyptian Greek documentary papyrus (24 documentary sides across 23 physical "
    "sheets; P. 11844 contributes recto tm35946 and verso tm69793 as distinct texts and images). "
    "Filtered to >=85% Greek letters vs Latin, 0 PUA, >=100 chars, >=3 lines, min dimension >=300 px. "
    "Original image bytes are copied verbatim without re-encoding."
)

CONTAMINATION = (
    "Clean of CHURRO-DS cbeaba69: full pinned audit (churro_audit_stream.py, 107 shards / 99,491 rows, "
    "434 Greek records, 1,964 script-regex records, peak RSS 2,704.73 MB) over the 24-page set found "
    "0 metadata identifier hits, 0/238 passage hits (48-char anchors, stride 20), 0/99,491 exact image "
    "SHA-256 hits, 0/276 intra-draw matches (0 borderline), 0 manifest duplicates, 0/56,160 held-out "
    "dev/test perceptual matches (0 borderline; 1,170 dev + 1,170 test), and 100 generic text hits "
    "(unrelated books such as stavronikita/dta matching 'byzantine'/'bgu'). "
    "Zero overlap with N57/N84 (Ptolemaic/Hellenistic Greek papyri), N93 (Hellenistic Greek ostraca), "
    "N97 (Roman Greek ostraca), or N90 (Roman Latin papyri). Exclude any future model trained on "
    "DDbDP/Berlpap Byzantine Greek papyri image-text pairs if published."
)


def _local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _extract_text(el: ET.Element) -> str:
    out: list[str] = []
    if el.text:
        out.append(el.text)
    for child in el:
        t = _local(child.tag)
        if t == "lb":
            out.append("\n")
        elif t in DROP_TAGS:
            pass
        else:
            out.append(_extract_text(child))
        if child.tail:
            out.append(child.tail)
    return "".join(out)


def _norm_text(s: str) -> str:
    lines: list[str] = []
    for raw in s.splitlines():
        ln = re.sub(r"[ \t]+", " ", raw).strip()
        if ln:
            lines.append(ln)
    return unicodedata.normalize("NFC", "\n".join(lines))


def stage(
    metadata_json: Path,
    xml_dir: Path,
    img_dir: Path,
    out_dir: Path,
    *,
    exclude_tm: set[str] | None = None,
    keep: bool = False,
) -> list[dict]:
    excl = set(DEFAULT_EXCLUDE_TM) | (exclude_tm or set())
    items = json.loads(metadata_json.read_text(encoding="utf-8"))
    items = [it for it in items if str(it["tm"]) not in excl]
    items.sort(key=lambda x: (-x["chars"], int(x["tm"])))

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = ext.kept_root() / STRATUM
    if keep:
        kept_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    idx = 0
    for it in items:
        tm = str(it["tm"])
        xml_path = xml_dir / f"tm{tm}.xml"
        img_path = img_dir / f"tm{tm}.jpg"
        if not xml_path.exists() or not img_path.exists() or img_path.stat().st_size == 0:
            continue

        root = ET.parse(xml_path).getroot()
        ed = next(
            (el for el in root.iter() if _local(el.tag) == "div" and el.attrib.get("type") == "edition"),
            None,
        )
        if ed is None:
            continue
        tps = [el for el in ed if _local(el.tag) == "div" and el.attrib.get("type") == "textpart"]
        if tps:
            continue

        truth = _norm_text(_extract_text(ed))
        lines = truth.splitlines()
        grc = sum(1 for ch in truth if "GREEK" in unicodedata.name(ch, ""))
        lat = sum(1 for ch in truth if "LATIN" in unicodedata.name(ch, ""))
        pua = [hex(ord(ch)) for ch in truth if 0xE000 <= ord(ch) <= 0xF8FF]
        letters = lat + grc
        if pua or len(truth) < 100 or len(lines) < 3 or (grc / letters if letters else 0) < 0.85:
            continue

        raw_bytes = img_path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            width, height = im.size
        if min(width, height) < 300:
            continue

        idx += 1
        pid = f"berlpap-byz-tm{tm}"
        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_img.write_bytes(raw_bytes)
        dst_txt.write_bytes((truth + "\n").encode("utf-8"))
        if keep:
            shutil.copy2(dst_img, kept_dir / dst_img.name)
            shutil.copy2(dst_txt, kept_dir / dst_txt.name)

        date_str = re.sub(r"\s+", " ", it.get("date", "")).strip()
        origin_str = re.sub(r"\s+", " ", it.get("provenance", "")).strip() or "Egypt"
        content_str = re.sub(r"\s+", " ", it.get("title", "")).strip()
        ddb = it["ddb"]
        img_url = it["img"]
        bucket = int(tm) // 1000
        ddbdp_url = f"https://raw.githubusercontent.com/papyri/idp.data/master/DDbDP/{bucket}/{tm}.xml"

        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "tm_id": tm,
                "ddb_hybrid": ddb,
                "source_filename": Path(img_url).name,
                "collection": f"Staatliche Museen zu Berlin — Berlpap ({ddb})",
                "language": "Greek (Ancient)",
                "script": "Grek",
                "era": "6th–7th century CE (Byzantine/Late Antique Egyptian documentary Greek papyri)",
                "era_bucket": "0_1000",
                "document_date": date_str,
                "publication_city": f"{origin_str} (held in Berlin)",
                "publication_country": "Egypt",
                "kind": f"Documentary Byzantine Greek papyrus ({content_str[:80]})" if content_str else "Documentary Byzantine Greek papyrus",
                "item_url": f"https://www.trismegistos.org/text/{tm}",
                "image_url": img_url,
                "reference_url": ddbdp_url,
                "licence": LICENCE,
                "licence_permits_images": True,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": width,
                "height": height,
                "truth_lines": len(lines),
                "truth_chars": len(truth),
                "greek_chars": grc,
                "latin_chars": lat,
                "image_sha256": corpus.sha256(dst_img),
                "truth_sha256": corpus.sha256(dst_txt),
            }
        )

    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    digest = corpus.sha256(out_dir / "source-pairs.jsonl")
    total_lines = sum(r["truth_lines"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {out_dir}")
    print(f"source-pairs.jsonl sha256: {digest}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True, help="Path to selected_30.json")
    parser.add_argument("--xml-dir", type=Path, required=True, help="Directory with tm<TM>.xml files")
    parser.add_argument("--img-dir", type=Path, required=True, help="Directory with tm<TM>.jpg files")
    parser.add_argument("--out", type=Path, required=True, help="Output staging directory")
    parser.add_argument("--exclude-tm", type=str, default="", help="Extra comma-separated TM IDs to exclude")
    parser.add_argument("--keep", action="store_true", help=f"Copy verified pairs to ext.kept_root()/{STRATUM}")
    args = parser.parse_args()
    excl = {x.strip() for x in args.exclude_tm.split(",") if x.strip()}
    stage(args.metadata, args.xml_dir, args.img_dir, args.out, exclude_tm=excl, keep=args.keep)


if __name__ == "__main__":
    main()
