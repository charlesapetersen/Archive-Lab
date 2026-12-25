#!/usr/bin/env python3
"""Freeze 18 single-column 3c BCE–3c CE Greek literary & sub-literary papyri (Berlpap + DCLP EpiDoc XML)."""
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

STRATUM = "N315"
SOURCE = "berlpap-dclp-greek-literary-papyri"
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

# Selected after visual contact-sheet QC (22 resolved single-image Berlpap DCLP candidates -> 18 clean single-column papyri):
# Excluded:
# - tm60125 (multi-column roll, 130 lines)
# - tm63375 (narrow vertical sliver, Pseudo-Callisthenes fragment)
# - tm63976 (heavily shredded/lacunose Bkt. 9 117)
# - tm63371 (single Latin 'o' typo in published XML)
DEFAULT_EXCLUDE_TM = {
    "60125",
    "63375",
    "63976",
    "63371",
}

LICENCE = (
    "Transcriptions: Digital Corpus of Literary Papyri (DCLP) via papyri/idp.data "
    "(https://github.com/papyri/idp.data, CC BY 3.0). "
    "Digital images & catalog metadata: Staatliche Museen zu Berlin — Berliner Papyrusdatenbank "
    "(https://berlpap.smb.museum/, study/research terms); publish_image=false."
)

CONVENTION = (
    "Diplomatic original-script Greek Unicode (NFC-normalized; zero transliteration, zero LLM edits) "
    "extracted deterministically from DCLP EpiDoc XML (<div type='edition'>) in papyri/idp.data. "
    "Leiden editorial markup is handled deterministically: drops <supplied> editorial restorations, "
    "<ex> abbreviation expansions, <reg> regularizations, <corr> corrections, <rdg> apparatus variants, "
    "<del> crossed-out text, <gap>/<space>/<note>/<desc>/<head>/<milestone>/<handShift>/<certainty>/"
    "<figure>/<figDesc>/<g>; retains directly attested diplomatic text (<unclear>, <orig>, <sic>, <lem>, "
    "<abbr>, <num>, <add>, <surplus>, <hi>, <subst>). Line breaks follow <lb/>; per-line spaces/tabs are "
    "collapsed to single spaces and empty lines are dropped. Each distinct Trismegistos (TM) papyrus leaf "
    "is one page (single-image, single-textpart, single-column XML only; cb=0). "
    "Filtered to non-scriptural classical Greek literary & sub-literary bookhands (3c BCE–3c CE, "
    "100% Greek alphabetic letters vs Latin, 0 PUA, >=180 chars, >=8 lines). "
    "Visual contact-sheet QC excluded tm60125 (multi-column), tm63375 (narrow sliver), "
    "tm63976 (heavily lacunose), and tm63371 (Latin 'o' typo in XML). "
    "Original image bytes are copied verbatim without re-encoding."
)

CONTAMINATION = (
    "Audited against CHURRO-DS cbeaba69 via pinned churro_audit_stream.py "
    "(see ArchiveProcessor/segbench-results/bench-corpus/N315-churro-audit.json). "
    "Strictly disjoint from all documentary Greek papyri/ostraca strata "
    "(N57, N84, N93, N96, N97, N99, N101, N105 — all DDbDP documentary texts) "
    "and later Greek codex/print strata (N73, N214, N311, N312). "
    "Exclude any future model trained on DCLP/Berlpap literary Greek papyrus image-text pairs if published."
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
    kept_pages_dir = kept_dir / "pages"
    if keep:
        kept_pages_dir.mkdir(parents=True, exist_ok=True)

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
        if len(tps) > 1:
            continue
        cbs = [el for el in ed.iter() if _local(el.tag) == "cb"]
        if cbs:
            continue

        truth = _norm_text(_extract_text(ed))
        lines = truth.splitlines()
        grc = sum(1 for ch in truth if "GREEK" in unicodedata.name(ch, ""))
        lat = sum(1 for ch in truth if "LATIN" in unicodedata.name(ch, ""))
        pua = [hex(ord(ch)) for ch in truth if 0xE000 <= ord(ch) <= 0xF8FF]
        if pua or lat != 0 or len(truth) < 180 or len(lines) < 8:
            continue

        raw_bytes = img_path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            width, height = im.size
        if min(width, height) < 300:
            continue

        idx += 1
        pid = f"berlpap-dclp-tm{tm}"
        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_img.write_bytes(raw_bytes)
        dst_txt.write_bytes((truth + "\n").encode("utf-8"))
        if keep:
            shutil.copy2(dst_img, kept_pages_dir / dst_img.name)
            shutil.copy2(dst_txt, kept_pages_dir / dst_txt.name)

        nb = int(it.get("not_before", 0))
        era_bucket = "pre_0" if nb < 0 else "0_1000"
        date_str = re.sub(r"\s+", " ", it.get("date", "")).strip()
        origin_str = re.sub(r"\s+", " ", it.get("provenance", "")).strip() or "Egypt"
        content_str = re.sub(r"\s+", " ", it.get("title", "")).strip()
        dclp_hyb = it.get("dclp_hybrid", f"tm;;{tm}")
        img_url = it["image_url"]
        bucket = int(tm) // 1000
        dclp_url = f"https://raw.githubusercontent.com/papyri/idp.data/master/DCLP/{bucket}/{tm}.xml"

        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "tm_id": tm,
                "ldab_id": it.get("ldab", ""),
                "dclp_hybrid": dclp_hyb,
                "source_filename": Path(img_url).name,
                "collection": f"Staatliche Museen zu Berlin — Berlpap / DCLP (TM {tm})",
                "language": "Greek (Ancient)",
                "script": "Grek",
                "era": "3rd c. BCE–3rd c. CE (Greek literary & sub-literary papyri, bookhand)",
                "era_bucket": era_bucket,
                "document_date": date_str,
                "publication_city": f"{origin_str} (held in Berlin)",
                "publication_country": "Egypt",
                "kind": f"Literary Greek papyrus ({content_str[:80]})" if content_str else "Literary Greek papyrus",
                "item_url": f"https://www.trismegistos.org/text/{tm}",
                "image_url": img_url,
                "reference_url": dclp_url,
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
    if keep:
        shutil.copy2(out_dir / "source-pairs.jsonl", kept_dir / "source-pairs.jsonl")
    digest = corpus.sha256(out_dir / "source-pairs.jsonl")
    total_lines = sum(r["truth_lines"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {out_dir}")
    print(f"source-pairs.jsonl sha256: {digest}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True, help="Path to selected_18.json")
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
