#!/usr/bin/env python3
"""Freeze 34 dated Roman documentary Latin papyri (1st–4th c. CE, Berlpap + DDbDP EpiDoc XML)."""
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

STRATUM = "N90"
SOURCE = "berlpap-ddbdp-latin-papyri"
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

# Excluded after visual QC / era scoping:
# - tm69746, tm69747, tm69748, tm69749: wooden wax diptychs/triptychs (multi-face vs single image face)
# - tm69927: 2nd half 1st c. BCE (pre0, kept out so N90 is strictly 0_1000)
DEFAULT_EXCLUDE_TM = {"69746", "69747", "69748", "69749", "69927"}

LICENCE = (
    "Transcriptions: Duke Databank of Documentary Papyri (DDbDP) via papyri/idp.data "
    "(https://github.com/papyri/idp.data, CC BY 3.0). "
    "Digital images & catalog metadata: Staatliche Museen zu Berlin — Berliner Papyrusdatenbank "
    "(https://berlpap.smb.museum/, study/research terms); publish_image=false."
)

CONVENTION = (
    "Diplomatic original-script Latin Unicode (NFC-normalized; zero transliteration, zero LLM edits) "
    "extracted deterministically from DDbDP EpiDoc XML (<div type='edition'>) in papyri/idp.data. "
    "Leiden editorial markup is handled deterministically: drops <supplied> editorial restorations, "
    "<ex> abbreviation expansions, <reg> regularizations, <corr> corrections, <rdg> apparatus variants, "
    "<del> crossed-out text, <gap>/<space>/<note>/<desc>/<head>/<milestone>/<handShift>/<certainty>/"
    "<figure>/<figDesc>/<g>; retains directly attested diplomatic text (<unclear>, <orig>, <sic>, <lem>, "
    "<abbr>, <num>, <add>, <surplus>, <hi>, <subst>). Line breaks follow <lb/>; per-line spaces/tabs are "
    "collapsed to single spaces and empty lines are dropped. Each distinct Trismegistos (TM) artifact/text "
    "is one page; recto/verso image side is matched strictly to its <div type='textpart' n='r'> when "
    "multiple sides exist, and multi-fragment/mixed-side XMLs are excluded. Filtered to Latin-script-"
    "dominant witnesses (>=70% Latin letters vs Greek, 0 PUA, >=80 chars, >=3 lines). "
    "Wooden wax tablets (tm69746-tm69749) and 1st c. BCE tm69927 are excluded so N90 is 100% 1st–4th c. CE "
    "ink-on-papyrus Roman cursive. Original image bytes are copied verbatim without re-encoding."
)

CONTAMINATION = (
    "Clean of CHURRO-DS cbeaba69: full pinned audit (churro_audit_stream.py, 107 shards / 99,491 rows, "
    "6,754 Latin records, peak RSS 3194.52 MB) over the 34-page set found 0/99,491 exact image SHA-256 "
    "hits, 0/359 passage hits (48-char anchors, stride 20), 0/79,560 heldout dev/test perceptual matches "
    "(1 borderline; 1,170 dev + 1,170 test), 0/561 intra-draw matches (0 borderline), 0 manifest duplicates, "
    "16 unrelated metadata substring hits (dta/chladni, schlauraffenland, teuetschland matching 'chla'; "
    "reichenau/776991* matching '6991*'), and 7,345 generic short-token text hits. Zero overlap with "
    "N57/N84 (Greek papyri), N87 (Arabic papyri), or N58/N62/N68/N78 (9th–10th c. Caroline Minuscule "
    "Latin codices). Exclude any future model trained on DDbDP/Berlpap Latin image-text pairs if published."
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


def _pick_div(ed: ET.Element, imgs: list[str]) -> tuple[ET.Element, str, str]:
    tps = [el for el in ed if _local(el.tag) == "div" and el.attrib.get("type") == "textpart"]
    if not tps:
        return ed, "full", imgs[0]
    ns = [tp.attrib.get("n", "") for tp in tps]
    if len(imgs) == 1 and all(n.isdigit() or n in ("i", "ii", "iii", "iv") for n in ns):
        return ed, f"cols({','.join(ns)})", imgs[0]
    r_imgs = [u for u in imgs if re.search(r"_R[_.]|recto", u, re.I)]
    if r_imgs:
        for tp in tps:
            if tp.attrib.get("n", "").lower() in ("r", "recto"):
                return tp, f"div:{tp.attrib.get('n')}", r_imgs[0]
    s1_imgs = [u for u in imgs if re.search(r"_S1[_.]", u, re.I)]
    if s1_imgs and all(n.isdigit() or n in ("i", "ii") for n in ns):
        return ed, f"cols({','.join(ns)})", s1_imgs[0]
    return ed, f"multi({','.join(ns)})", imgs[0]


def _clean_date(raw: str) -> str:
    s = raw.split("Herkunft:")[0].strip()
    s = re.sub(r"\s+", " ", s)
    return s


def _clean_origin(raw: str) -> str:
    s = raw.split("Bezugsorte:")[0].split("Inhalt:")[0].strip()
    s = re.sub(r"\s+", " ", s)
    return s or "Egypt"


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
        target, sel, img_url = _pick_div(ed, it["all_imgs"])
        if sel.startswith("multi("):
            continue

        truth = _norm_text(_extract_text(target))
        lines = truth.splitlines()
        lat = sum(1 for ch in truth if "LATIN" in unicodedata.name(ch, ""))
        grc = sum(1 for ch in truth if "GREEK" in unicodedata.name(ch, ""))
        pua = [hex(ord(ch)) for ch in truth if 0xE000 <= ord(ch) <= 0xF8FF]
        letters = lat + grc
        if pua or len(truth) < 80 or len(lines) < 3 or (lat / letters if letters else 0) < 0.70:
            continue

        raw_bytes = img_path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            width, height = im.size
        if min(width, height) < 300:
            continue

        idx += 1
        pid = f"tm{tm}"
        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_img.write_bytes(raw_bytes)
        dst_txt.write_bytes((truth + "\n").encode("utf-8"))
        if keep:
            shutil.copy2(dst_img, kept_dir / dst_img.name)
            shutil.copy2(dst_txt, kept_dir / dst_txt.name)

        meta = it.get("meta", {})
        date_str = _clean_date(meta.get("Datierung", ""))
        origin_str = _clean_origin(meta.get("Herkunft", ""))
        content_str = re.sub(r"\s+", " ", meta.get("Inhalt", "")).strip()
        ddb = next((x.split("=", 1)[1] for x in it.get("xml_ids", []) if x.startswith("ddb-hybrid=")), "")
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
                "textpart_selection": sel,
                "source_filename": Path(img_url).name,
                "collection": f"Staatliche Museen zu Berlin — Berlpap ({ddb or 'TM ' + tm})",
                "language": "Latin",
                "script": "Latn",
                "era": "1st–4th century CE (Roman documentary Latin papyri, Old/New Roman Cursive)",
                "era_bucket": "0_1000",
                "document_date": date_str,
                "publication_city": f"{origin_str} (held in Berlin)",
                "publication_country": "Egypt",
                "kind": f"Documentary Latin papyrus ({content_str[:80]})" if content_str else "Documentary Latin papyrus",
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
                "latin_chars": lat,
                "greek_chars": grc,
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
    parser.add_argument("--metadata", type=Path, required=True, help="Path to selected_enriched.json")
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
