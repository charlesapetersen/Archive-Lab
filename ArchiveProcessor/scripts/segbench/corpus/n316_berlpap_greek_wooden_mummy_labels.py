#!/usr/bin/env python3
"""Freeze 20 single-side 1st–4th c. CE Greek wooden mummy labels (Berlpap + DDbDP EpiDoc XML)."""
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

STRATUM = "N316"
SOURCE = "berlpap-greek-wooden-mummy-labels"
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

# 20 visually QC'd single-side pure-Greek wooden mummy labels from BerlPap (Holz, Griechisch, non-forgery)
# selected from top 26 single-image DDbDP-paired candidates after contact-sheet inspection:
# Excluded from top 26:
# - tm40274 (very faint brown ink on dark paddle-shaped wood)
# - tm40409 (faint/worn red-brown ink)
# - tm40280 (tiny bottom-edge lines 4-6 potentially clipped/ambiguous)
# - tm40454 (very small text on narrow vertical portrait tag)
# - tm40159 (faint vertical ink)
# - tm40161 (contains non-BMP ancient Greek half-symbol U+10175)
SELECTED_TMS = [
    "40173",
    "23057",
    "40174",
    "40147",
    "40217",
    "32078",
    "40214",
    "40420",
    "40416",
    "40170",
    "40215",
    "40216",
    "40152",
    "40414",
    "40419",
    "40166",
    "40206",
    "40202",
    "40408",
    "40447",
]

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
    "collapsed to single spaces, whitespace before punctuation is stripped, and empty lines are dropped. "
    "Each distinct Trismegistos (TM) wooden mummy label (single-side, single-image, single-textpart XML, "
    "cb=0, non-forgery) is one page. 100% BMP pure Greek alphabetic text (0 Latin, 0 PUA, 0 non-BMP). "
    "Mix of inked and carved/incised hands on wood (including tabula ansata funerary tags). "
    "Original museum JPEG bytes are copied verbatim without re-encoding."
)

CONTAMINATION = (
    "Audited against CHURRO-DS cbeaba69 via pinned churro_audit_stream.py "
    "(see ArchiveProcessor/segbench-results/bench-corpus/N316-churro-audit.json). "
    "Strictly disjoint from all papyrus/ostraca/codex Greek strata "
    "(N3, N57, N73, N84, N93, N96, N97, N99, N101, N105, N135, N214, N311, N312, N315): "
    "distinct wooden funerary label support (T.Berl.Möller / SB I). "
    "Exclude any future model trained on BerlPap/DDbDP mummy label image-text pairs if published."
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
        ln = re.sub(r"\s+([.,;·])", r"\1", ln)
        if ln:
            lines.append(ln)
    return unicodedata.normalize("NFC", "\n".join(lines))


def _era_bucket(date_str: str) -> str:
    d = date_str.lower()
    if "v.chr" in d or "bce" in d:
        return "pre_0"
    return "0_1000"


def stage(
    metadata_json: Path,
    xml_dir: Path,
    img_dir: Path,
    out_dir: Path,
    *,
    keep: bool = False,
) -> list[dict]:
    items = json.loads(metadata_json.read_text(encoding="utf-8"))
    by_tm = {str(it["tm"]): it for it in items}

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = ext.kept_root() / STRATUM
    kept_pages_dir = kept_dir / "pages"
    if keep:
        kept_pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for idx, tm in enumerate(SELECTED_TMS, 1):
        it = by_tm[tm]
        xml_path = xml_dir / f"tm{tm}.xml"
        img_path = img_dir / f"tm{tm}.jpg"
        root = ET.parse(xml_path).getroot()
        ed = next(
            (el for el in root.iter() if _local(el.tag) == "div" and el.attrib.get("type") == "edition"),
            None,
        )
        assert ed is not None, f"missing edition div for TM {tm}"
        tps = [el for el in ed if _local(el.tag) == "div" and el.attrib.get("type") == "textpart"]
        assert len(tps) <= 1, f"multiple textparts for TM {tm}"
        cbs = [el for el in ed.iter() if _local(el.tag) == "cb"]
        assert not cbs, f"column break in TM {tm}"

        truth = _norm_text(_extract_text(ed))
        lines = truth.splitlines()
        grc = sum(1 for ch in truth if "GREEK" in unicodedata.name(ch, ""))
        lat = sum(1 for ch in truth if "LATIN" in unicodedata.name(ch, ""))
        pua = [ch for ch in truth if 0xE000 <= ord(ch) <= 0xF8FF]
        non_bmp = [ch for ch in truth if ord(ch) > 0xFFFF]
        assert not pua and not non_bmp and lat == 0 and len(lines) >= 2 and len(truth) >= 35, (
            f"validation failed for TM {tm}: {truth!r}"
        )

        # Pull DDbDP hybrid ID from XML header
        ddb_hybrid = ""
        for idno in root.iter():
            if _local(idno.tag) == "idno" and idno.attrib.get("type") == "ddb-hybrid" and idno.text:
                ddb_hybrid = idno.text.strip()
                break

        raw_bytes = img_path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            width, height = im.size
        assert min(width, height) >= 1000, f"low-res image for TM {tm}: {width}x{height}"

        pid = f"berlpap-mummy-tm{tm}"
        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_img.write_bytes(raw_bytes)
        dst_txt.write_bytes((truth + "\n").encode("utf-8"))
        if keep:
            shutil.copy2(dst_img, kept_pages_dir / dst_img.name)
            shutil.copy2(dst_txt, kept_pages_dir / dst_txt.name)

        date_str = re.sub(r"\s+", " ", it.get("date", "")).strip()
        origin_str = re.sub(r"\s+", " ", it.get("provenance", "")).strip() or "Egypt"
        pub_str = re.sub(r"\s+", " ", it.get("publication", "")).strip()
        bp_id = str(it.get("bp_id", ""))
        img_url = it["images"][0]
        bucket = int(tm) // 1000
        xml_url = f"https://raw.githubusercontent.com/papyri/idp.data/master/DDbDP/{bucket}/{tm}.xml"

        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "tm_id": tm,
                "berlpap_id": bp_id,
                "ddb_hybrid": ddb_hybrid,
                "source_filename": Path(img_url).name,
                "collection": f"Staatliche Museen zu Berlin — Berlpap / DDbDP (TM {tm}, bp {bp_id})",
                "language": "Greek (Ancient)",
                "script": "Grek",
                "era": "1st–4th c. CE (Greek wooden mummy labels, inked & incised wood)",
                "era_bucket": _era_bucket(date_str),
                "document_date": date_str,
                "publication_city": f"{origin_str} (held in Berlin)",
                "publication_country": "Egypt",
                "kind": f"Wooden mummy label ({pub_str[:80]})" if pub_str else "Wooden mummy label",
                "item_url": f"https://www.trismegistos.org/text/{tm}",
                "image_url": img_url,
                "reference_url": xml_url,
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
    parser.add_argument("--metadata", type=Path, required=True, help="Path to top26.json")
    parser.add_argument("--xml-dir", type=Path, required=True, help="Directory with tm<TM>.xml files")
    parser.add_argument("--img-dir", type=Path, required=True, help="Directory with tm<TM>.jpg files")
    parser.add_argument("--out", type=Path, required=True, help="Output staging directory")
    parser.add_argument("--keep", action="store_true", help=f"Copy verified pairs to ext.kept_root()/{STRATUM}")
    args = parser.parse_args()
    stage(args.metadata, args.xml_dir, args.img_dir, args.out, keep=args.keep)


if __name__ == "__main__":
    main()
