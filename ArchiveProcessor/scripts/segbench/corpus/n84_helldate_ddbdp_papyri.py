#!/usr/bin/env python3
"""Freeze 30+ precisely dated Hellenistic Greek documentary papyri (3rd–1st c. BCE, Hell-Date + DDbDP EpiDoc XML)."""
from __future__ import annotations

import argparse
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

import common as corpus
import extension_manifest as ext

STRATUM = "N84"
SOURCE = "helldate-ddbdp-papyri"
HELLDATE_RECORD = "24825907"
HELLDATE_DOI = f"10.5281/zenodo.{HELLDATE_RECORD}"
HELLDATE_URL = f"https://zenodo.org/records/{HELLDATE_RECORD}"
HELLDATE_ARCHIVE = "Hell-Date.zip"
HELLDATE_MD5 = "7d9c30d73dc0c00ae78476ada440e68a"
HELLDATE_SHA256 = "ce8240fb9f1b49934e7e86fb6f946446a43d2efee1f5a04df6ee26cd6c677a9e"
IDP_DATA_URL = "https://github.com/papyri/idp.data"

FAST_HOSTS = {
    "berlpap.smb.museum",
    "quod.lib.umich.edu",
    "api.nakala.fr",
    "digi.ub.uni-heidelberg.de",
}
ZENON_PREFIXES = ("p.cair.zen", "p.lond.7", "p.mich.1.")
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

LICENCE = (
    "Metadata & index: Hell-Date. EGRAPSA Hellenistic Dated Papyri Dataset (Ferretti, Serbaeva Saraogi, "
    "De Gregorio, Marthot-Santaniello; Zenodo doi:10.5281/zenodo.24825907, CC BY-NC 4.0). "
    "Transcriptions: Duke Databank of Documentary Papyri (DDbDP) via papyri/idp.data "
    "(https://github.com/papyri/idp.data, CC BY 3.0). "
    "Digital images: Staatliche Museen zu Berlin — Berliner Papyrusdatenbank (study/research terms), "
    "University of Michigan Papyrus Collection (CC Public Domain 1.0), Sorbonne / Nakala (CC BY-NC 4.0), "
    "and Heidelberg Institute for Papyrology (research terms); publish_image=false."
)
CONVENTION = (
    "Diplomatic original-script Ancient Greek Unicode (NFC-normalized, polytonic accents/breathings as encoded "
    "in DDbDP EpiDoc XML; zero transliteration, zero LLM edits) extracted deterministically from DDbDP EpiDoc XML "
    "(<div type='edition' xml:lang='grc'>) in papyri/idp.data. Leiden editorial markup is handled deterministically: "
    "drops <supplied> editorial restorations, <ex> abbreviation expansions, <reg> regularizations, <corr> corrections, "
    "<rdg> apparatus variants, <del> crossed-out text, <gap>/<space>/<note>/<desc>/<head>/<milestone>/<handShift>/"
    "<certainty>/<figure>/<figDesc>/<g>; retains directly attested diplomatic text (<unclear>, <orig>, <sic>, <lem>, "
    "<abbr>, <num>, <add>, <surplus>, <hi>, <subst>). Line breaks follow <lb/>; per-line spaces/tabs are collapsed "
    "to single spaces and empty lines are dropped. Each distinct Trismegistos (TM) artifact is one page; recto/verso "
    "image side is matched strictly to its <div type='textpart' n='r'|'v'> when multiple textparts exist, and "
    "multi-side/mixed-side XMLs are excluded. Zenon archive series (P.Cair.Zen.*, P.Lond.7.*, P.Mich.1.*) are excluded "
    "to guarantee zero artifact overlap with N57. Original image bytes are copied verbatim without re-encoding."
)
CONTAMINATION = (
    "Clean of CHURRO-DS cbeaba69: full pinned audit (churro_audit_stream.py, 107 shards / 99,491 rows, "
    "434 Greek records, peak RSS 2667.86 MB) over the 33-page superset (tm131 subsequently excluded after "
    "visual inspection) found 0/99,491 exact image SHA-256 hits, 0/1,226 passage hits (48-char anchors, "
    "stride 20), 0/77,220 heldout dev/test perceptual matches (1 borderline; 1,170 dev + 1,170 test), "
    "0/528 intra-draw matches (0 borderline), 0 manifest duplicates, 1 unrelated metadata substring hit "
    "(jcsr/B0020101120135003 matching '13500'), and 1,550 generic short-token text hits. Strictly disjoint "
    "from N57 (Zenon archive P.Cair.Zen.*); P.Cair.Zen.*, P.Lond.7.*, and P.Mich.1.* are excluded. "
    "Exclude any future model trained on DDbDP/Hell-Date image-text pairs if published."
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


def _norm_greek(s: str) -> str:
    lines: list[str] = []
    for raw in s.splitlines():
        ln = re.sub(r"[ \t]+", " ", raw).strip()
        if ln:
            lines.append(ln)
    return unicodedata.normalize("NFC", "\n".join(lines))


def _pick_div(ed: ET.Element, image_name: str) -> tuple[ET.Element, str]:
    tps = [el for el in ed if _local(el.tag) == "div" and el.attrib.get("type") == "textpart"]
    if not tps:
        return ed, "full"
    low = image_name.lower()
    if "_r" in low or "recto" in low:
        for tp in tps:
            if tp.attrib.get("n", "").lower() in ("r", "recto"):
                return tp, f"div:{tp.attrib.get('n')}"
    if "_v" in low or "verso" in low:
        for tp in tps:
            if tp.attrib.get("n", "").lower() in ("v", "verso"):
                return tp, f"div:{tp.attrib.get('n')}"
    ns = [tp.attrib.get("n", "?") for tp in tps]
    return ed, f"multi({','.join(ns)})"


def _fmt_date(yp: int, ya: int) -> str:
    if yp == ya:
        return f"{abs(yp)} BCE"
    return f"{abs(yp)}–{abs(ya)} BCE"


def stage(
    helldate_zip: Path,
    xml_dir: Path,
    img_dir: Path,
    out_dir: Path,
    *,
    exclude_tm: set[str] | None = None,
    keep: bool = False,
) -> list[dict]:
    exclude_tm = exclude_tm or set()
    zip_sha = corpus.sha256(helldate_zip)
    if zip_sha != HELLDATE_SHA256:
        raise ValueError(f"Hell-Date.zip SHA-256 mismatch: {zip_sha} != {HELLDATE_SHA256}")

    with zipfile.ZipFile(helldate_zip) as zf:
        data_rows = list(csv.DictReader(StringIO(zf.read("data.csv").decode("utf-8"))))
        meta_rows = {
            r["image_name"]: {k.strip(): v.strip() for k, v in r.items()}
            for r in csv.DictReader(StringIO(zf.read("metadata.csv").decode("utf-8")))
        }

    by_tm: dict[str, tuple[bool, dict[str, str], dict[str, str]]] = {}
    for raw_r in data_rows:
        r = {k.strip(): v.strip() for k, v in raw_r.items()}
        m = meta_rows.get(r["image_name"], {})
        url = r.get("Image link", "")
        if not url.startswith("http"):
            continue
        host = url.split("/")[2]
        if host not in FAST_HOSTS:
            continue
        cl = m.get("checklist", "")
        if cl.lower().startswith(ZENON_PREFIXES):
            continue
        tm = m.get("TM", "")
        if not tm or tm in exclude_tm:
            continue
        prev = by_tm.get(tm)
        is_recto = ("_r" in r["image_name"].lower()) and "frag" not in r["image_name"].lower()
        if prev is None or (is_recto and not prev[0]):
            by_tm[tm] = (is_recto, r, m)

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = ext.kept_root() / STRATUM
    if keep:
        kept_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    ordered = sorted(
        by_tm.items(),
        key=lambda kv: (int(kv[1][2]["Year post quem"]), int(kv[0])),
    )
    idx = 0
    for tm, (_, r, m) in ordered:
        xml_path = xml_dir / f"tm{tm}.xml"
        if not xml_path.exists():
            continue
        ext_suffix = Path(r["image_name"]).suffix.lower() or ".jpg"
        img_path = img_dir / f"tm{tm}{ext_suffix}"
        if not img_path.exists() or img_path.stat().st_size == 0:
            continue

        root = ET.parse(xml_path).getroot()
        ed = next(
            (el for el in root.iter() if _local(el.tag) == "div" and el.attrib.get("type") == "edition"),
            None,
        )
        if ed is None:
            continue
        target, sel = _pick_div(ed, r["image_name"])
        if sel.startswith("multi(") and any(x in sel.lower() for x in ("r,", ",r", "v,", ",v")):
            continue

        truth = _norm_greek(_extract_text(target))
        lines = truth.splitlines()
        grc = sum(1 for ch in truth if "GREEK" in unicodedata.name(ch, ""))
        pua = [hex(ord(ch)) for ch in truth if 0xE000 <= ord(ch) <= 0xF8FF]
        if pua or len(truth) < 120 or len(lines) < 4 or grc < 80:
            continue

        raw_bytes = img_path.read_bytes()
        with Image.open(BytesIO(raw_bytes)) as im:
            im.load()
            width, height = im.size
            fmt = (im.format or "JPEG").upper()
        if min(width, height) < 300:
            continue

        out_ext = ".png" if fmt == "PNG" else ".jpg"
        idx += 1
        pid = f"tm{tm}"
        dst_img = pages_dir / f"{SOURCE}__{pid}{out_ext}"
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_img.write_bytes(raw_bytes)
        dst_txt.write_bytes((truth + "\n").encode("utf-8"))
        if keep:
            shutil.copy2(dst_img, kept_dir / dst_img.name)
            shutil.copy2(dst_txt, kept_dir / dst_txt.name)

        yp = int(m["Year post quem"])
        ya = int(m["Year ante quem"])
        date_str = _fmt_date(yp, ya)
        bucket = int(tm) // 1000
        ddbdp_url = f"https://raw.githubusercontent.com/papyri/idp.data/master/DDbDP/{bucket}/{tm}.xml"
        nome = m.get("Production Nome (supposed)", "")
        cl = m["checklist"]
        func = m.get("Function", "")
        city = r.get("City", "")
        coll = r.get("Collection", "")
        inv = r.get("Inventory Number", "")

        rows.append(
            {
                "stratum": STRATUM,
                "track": "breadth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "tm_id": tm,
                "checklist": cl,
                "textpart_selection": sel,
                "source_filename": r["image_name"],
                "source_archive": HELLDATE_ARCHIVE,
                "source_archive_sha256": HELLDATE_SHA256,
                "collection": f"{coll} ({inv}; {cl}, TM {tm})",
                "language": "Ancient Greek",
                "script": "Grek",
                "era": "Pre-0 BCE (Hellenistic / Ptolemaic documentary papyri, 310–3 BCE)",
                "document_date": date_str,
                "year_post_quem": yp,
                "year_ante_quem": ya,
                "publication_city": f"{nome} nome, Egypt (held in {city})" if nome else f"Egypt (held in {city})",
                "publication_country": "Egypt",
                "kind": f"Documentary Greek papyrus ({func})" if func else "Documentary Greek papyrus",
                "item_url": f"https://www.trismegistos.org/text/{tm}",
                "image_url": r["Image link"],
                "reference_url": ddbdp_url,
                "source_doi": HELLDATE_DOI,
                "licence": LICENCE,
                "licence_permits_images": True,
                "publish_image": False,
                "image_licence_note": r.get("License name", ""),
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": width,
                "height": height,
                "truth_lines": len(lines),
                "truth_chars": len(truth),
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
    parser.add_argument("--helldate-zip", type=Path, required=True, help="Path to Hell-Date.zip")
    parser.add_argument("--xml-dir", type=Path, required=True, help="Directory with tm<TM>.xml files")
    parser.add_argument("--img-dir", type=Path, required=True, help="Directory with tm<TM>.jpg/.png files")
    parser.add_argument("--out", type=Path, required=True, help="Output staging directory")
    parser.add_argument(
        "--exclude-tm",
        type=str,
        default="",
        help="Comma-separated Trismegistos IDs to exclude after visual/QC review",
    )
    parser.add_argument("--keep", action="store_true", help=f"Copy verified pairs to ext.kept_root()/{STRATUM}")
    args = parser.parse_args()
    excl = {x.strip() for x in args.exclude_tm.split(",") if x.strip()}
    stage(args.helldate_zip, args.xml_dir, args.img_dir, args.out, exclude_tm=excl, keep=args.keep)


if __name__ == "__main__":
    main()
