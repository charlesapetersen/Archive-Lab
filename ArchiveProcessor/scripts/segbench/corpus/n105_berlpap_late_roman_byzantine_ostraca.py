#!/usr/bin/env python3
"""Freeze 22 dated 3rd–7th c. CE Late Roman & Byzantine Greek documentary ostraca (Berlpap + DDbDP EpiDoc XML)."""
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

STRATUM = "N105"
SOURCE = "berlpap-ddbdp-late-roman-byzantine-greek-ostraca"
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

# Excluded after visual contact-sheet QC (27 candidates >=100c,>=4l -> 22 clean readable ostraca):
# Extremely faint / washed-out / nearly illegible ceramic shards:
# - tm77461 (P. 4095, 202 CE)
# - tm34718 (P. 2276, 4th c. CE)
# - tm32971 (4th c. CE)
# - tm77469 (220 CE)
# - tm77478 (240/241 CE)
DEFAULT_EXCLUDE_TM = {
    "77461",
    "34718",
    "32971",
    "77469",
    "77478",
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
    "collapsed to single spaces and empty lines are dropped. Each distinct Trismegistos (TM) ceramic ostracon "
    "is one page (single-image, single-textpart XML only; multi-textpart/multi-face items are excluded). "
    "Filtered to 3rd–7th c. CE Late Roman & Byzantine (201–695 CE, strictly n.Chr.) Greek-script-dominant "
    "witnesses (>=80% Greek letters vs Latin, 0 PUA, >=100 chars, >=4 lines). Visual contact-sheet QC excluded "
    "5 extremely faint/illegible shards (tm77461, tm34718, tm32971, tm77469, tm77478). "
    "Original image bytes are copied verbatim without re-encoding."
)

CONTAMINATION = (
    "Clean of CHURRO-DS cbeaba69: full pinned audit (churro_audit_stream.py, 107 shards / 99,491 rows, "
    "434 Greek records, 1,964 script-regex records, peak RSS 2997.33 MB) over the 22-page set found "
    "0/99,491 exact image SHA-256 hits, 0/87 passage hits (48-char anchors, stride 20), "
    "0/51,480 heldout dev/test perceptual matches (0 borderline; 1,170 dev + 1,170 test), "
    "0/231 intra-draw matches (0 borderline), 0 manifest duplicates, 26 unrelated metadata substring hits "
    "(all 3rd c. BCE Zenon papyri p_cair_zen_* matching generic 'papyri' regex; 0 berlpap/ddbdp/trismegistos/"
    "ostrac/ostrak/wilck/o.wilck/bgu/memnoneia/diospolis/theben/charax/notos/nesoi/philadelpheia/tebtynis/"
    "ibion/aithiopon/hermonth/keramik hits), and 259 generic text hits. "
    "Zero overlap with N57/N84 (Pre-0 BCE Greek papyri), N93 (Pre-0 BCE Greek ostraca), "
    "N96 (6th–7th c. Byzantine Greek papyri), N97 (1st–2nd c. Roman Greek ostraca), "
    "N99 (1st–4th c. Roman Greek papyri), N101 (4th–5th c. Late Antique Greek papyri), "
    "N90 (Roman Latin papyri), or N73 (10th c. Byzantine Greek codex). Exclude any future model trained on "
    "DDbDP/Berlpap Late Roman & Byzantine Greek ostraca image-text pairs if published."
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
        xml_path = xml_dir / f"xml_{tm}.xml"
        if not xml_path.exists():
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
        if pua or len(truth) < 100 or len(lines) < 4 or (grc / letters if letters else 0) < 0.80:
            continue

        raw_bytes = img_path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            width, height = im.size
        if min(width, height) < 300:
            continue

        idx += 1
        pid = f"berlpap-lrbost-tm{tm}"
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
        ddb = it.get("ddbdp", "")
        inv = it.get("inv", "")
        img_url = it["image_url"]
        bucket = int(tm) // 1000
        ddbdp_url = f"https://raw.githubusercontent.com/papyri/idp.data/master/DDbDP/{bucket}/{tm}.xml"

        kind_desc = f"{inv}: {content_str[:70]}" if (inv and content_str) else (content_str[:80] or f"TM {tm}")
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
                "collection": f"Staatliche Museen zu Berlin — Berlpap ({ddb or inv or 'TM ' + tm})",
                "language": "Greek (Ancient)",
                "script": "Grek",
                "era": "3rd–7th century CE (Late Roman & Byzantine documentary Greek ostraca)",
                "era_bucket": "0_1000",
                "document_date": date_str,
                "publication_city": f"{origin_str} (held in Berlin)",
                "publication_country": "Egypt",
                "kind": f"Documentary Greek ostracon ({kind_desc})",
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
    parser.add_argument("--metadata", type=Path, required=True, help="Path to selected_27.json")
    parser.add_argument("--xml-dir", type=Path, required=True, help="Directory with xml_<TM>.xml files")
    parser.add_argument("--img-dir", type=Path, required=True, help="Directory with tm<TM>.jpg files")
    parser.add_argument("--out", type=Path, required=True, help="Output staging directory")
    parser.add_argument("--exclude-tm", type=str, default="", help="Extra comma-separated TM IDs to exclude")
    parser.add_argument("--keep", action="store_true", help=f"Copy verified pairs to ext.kept_root()/{STRATUM}")
    args = parser.parse_args()
    excl = {x.strip() for x in args.exclude_tm.split(",") if x.strip()}
    stage(args.metadata, args.xml_dir, args.img_dir, args.out, exclude_tm=excl, keep=args.keep)


if __name__ == "__main__":
    main()
