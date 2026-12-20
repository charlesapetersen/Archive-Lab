#!/usr/bin/env python3
"""Freeze 21 dated 4th–5th c. CE Late Antique Greek documentary papyri (Berlpap + DDbDP EpiDoc XML)."""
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

STRATUM = "N101"
SOURCE = "berlpap-ddbdp-late-antique-greek-papyri"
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

# Excluded after visual contact-sheet QC (31 candidates -> 21 clean real ancient papyri):
# Modern handwritten BGU/Wilcken lithograph transcripts ("Original verbrannt"):
# - tm20083 (bgu;3;936), tm20091 (bgu;3;944), tm20085 (bgu;3;938), tm20090 (bgu;3;943)
# Large masked/conservation overlays (40–70% obscured):
# - tm47245 (bgu;12;2168), tm219282 (p.aktenbuch;;pag25), tm47243 (sb;22;15318),
#   tm47242 (sb;22;15317), tm219280 (p.aktenbuch;;pag20)
# Ambiguous Berlpap date field ("v.Chr." typo on a 4th c. CE letter):
# - tm33056 (zpe;212;197)
DEFAULT_EXCLUDE_TM = {
    "20083", "20091", "20085", "20090",
    "47245", "219282", "47243", "47242", "219280",
    "33056",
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
    "collapsed to single spaces and empty lines are dropped. Each distinct Trismegistos (TM) papyrus leaf "
    "is one page (single-image, single-textpart XML only; multi-textpart/multi-face items are excluded). "
    "Filtered to 4th–5th c. CE Late Antique (302–492 CE, strictly n.Chr.) Greek-script-dominant witnesses "
    "(>=80% Greek letters vs Latin, 0 PUA, >=180 chars, >=6 lines). Visual contact-sheet QC excluded "
    "4 modern Wilcken lithograph copies of burnt papyri (tm20083, tm20091, tm20085, tm20090), "
    "5 masked/conservation-overlayed papyri (tm47245, tm219282, tm47243, tm47242, tm219280), "
    "and 1 item with an ambiguous 'v.Chr.' date field (tm33056). "
    "Original image bytes are copied verbatim without re-encoding."
)

CONTAMINATION = (
    "Clean of CHURRO-DS cbeaba69: full pinned audit (churro_audit_stream.py, 107 shards / 99,491 rows, "
    "434 Greek records, 1,964 script-regex records, peak RSS 3091.58 MB) over the 21-page set found "
    "0/99,491 exact image SHA-256 hits, 0/633 passage hits (48-char anchors, stride 20), "
    "0/49,140 heldout dev/test perceptual matches (0 borderline; 1,170 dev + 1,170 test), "
    "0/210 intra-draw matches (0 borderline), 0 manifest duplicates, 26 unrelated metadata substring hits "
    "(all 3rd c. BCE Zenon papyri p_cair_zen_* matching generic 'papyri' regex; 0 berlpap/ddbdp/trismegistos/"
    "bgu/wilck/abinnaeus/hermupolis/antinoupolis/askalon/philadelpheia/arsinoit/ptolemais/karanis/aktenbuch/"
    "late.antique hits), and 81 generic text hits. "
    "Zero overlap with N57/N84 (Pre-0 BCE Greek papyri), N93 (Pre-0 BCE Greek ostraca), "
    "N96 (6th–7th c. Byzantine Greek papyri), N97 (Roman Greek ostraca), N99 (1st–4th c. Roman Greek papyri), "
    "N90 (Roman Latin papyri), or N73 (10th c. Byzantine Greek codex). Exclude any future model trained on "
    "DDbDP/Berlpap Late Antique Greek papyrus image-text pairs if published."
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
        if pua or len(truth) < 180 or len(lines) < 6 or (grc / letters if letters else 0) < 0.80:
            continue

        raw_bytes = img_path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            width, height = im.size
        if min(width, height) < 300:
            continue

        idx += 1
        pid = f"berlpap-lapap-tm{tm}"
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
        img_url = it["image_url"]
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
                "collection": f"Staatliche Museen zu Berlin — Berlpap ({ddb or 'TM ' + tm})",
                "language": "Greek (Ancient)",
                "script": "Grek",
                "era": "4th–5th century CE (Late Antique documentary Greek papyri)",
                "era_bucket": "0_1000",
                "document_date": date_str,
                "publication_city": f"{origin_str} (held in Berlin)",
                "publication_country": "Egypt",
                "kind": f"Documentary Greek papyrus ({content_str[:80]})" if content_str else "Documentary Greek papyrus",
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
    parser.add_argument("--metadata", type=Path, required=True, help="Path to selected_22_clean.json")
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
