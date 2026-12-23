#!/usr/bin/env python3
"""Stage 20 held-out 19c-20c German Lateinschrift (Latin-script cursive) letter pages.

Source: Arthur Schnitzler: Briefwechsel mit Autorinnen und Autoren
(Österreichische Akademie der Wissenschaften / ACDH-CH; editors Martin Anton Müller,
Gerd-Hermann Susen, Laura Untner, Selma Jahnke).
TEI-XML transcriptions: https://github.com/arthur-schnitzler/schnitzler-briefe-data
  (CC BY 4.0; pinned commit 052566cbe7fcdd1ddb8f4421bdbf6280fae04fb8).
Images: ACDH-CH IIIF Image API (holding archives: Cambridge University Library and
  Deutsches Literaturarchiv Marbach). Per the edition imprint, third-party archival
  copyright restrictions apply to facsimiles, so `publish_image` is False.

Selection:
- 20 completely distinct German/Austrian writers, 1 page per writer (1893–1931;
  19 of 20 pages dated 1900–1931), single-hand TEI `style="lateinische-kurrent"`.
- Every single page visually verified to be genuine handwritten German Lateinschrift
  (Latin-script cursive) — excluding typescripts, pure Kurrent/Sütterlin, and
  half-blank bifolia.
- Clean `pb_cnt == 1` per selected `facs` image, zero `<unclear>`, zero `<gap>`.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET

from PIL import Image

STRATUM = "L95"
SOURCE = "schnitzler-briefe-de-lateinschrift"
REPO_URL = "https://github.com/arthur-schnitzler/schnitzler-briefe-data"
REPO_COMMIT = "052566cbe7fcdd1ddb8f4421bdbf6280fae04fb8"
EDITION_URL = "https://schnitzler-briefe.acdh.oeaw.ac.at/"
IIIF_BASE = "https://iiif.acdh-dev.oeaw.ac.at/iiif/images/schnitzler-briefe"

NS = {"tei": "http://www.tei-c.org/ns/1.0"}

# 20 distinct writers, visually verified pure German Lateinschrift (1893–1931).
# Tuple: (letter_id, facs_id, iiif_subpath, author, date_iso, repository)
SELECTED = [
    ("L00160", "HS.NZ85.1.2956_0002", "DLA_HS.NZ/HS.NZ85.1.2956_0002.jp2", "Fels, Friedrich M.", "1893-01-20", "DLA Marbach"),
    ("L01016", "MS-SCHNITZLER-B-0008-B-00001-000-00337", "CUL_MS_B8/MS-SCHNITZLER-B-0008-B-00001-000-00337.jp2", "Beer-Hofmann, Richard", "1900-02-22", "Cambridge UL"),
    ("L03873", "MS-SCHNITZLER-B-00039-000-00135", "CUL_MS_B39/MS-SCHNITZLER-B-00039-000-00135.jp2", "Herzl, Theodor", "1900-11-16", "Cambridge UL"),
    ("L01135", "MS-SCHNITZLER-B-00017-A-00001-000-00047", "CUL_MS_B17/MS-SCHNITZLER-B-00017-A-00001-000-00047.jp2", "Brandes, Edith", "1901-06-26", "Cambridge UL"),
    ("L04233", "HS00043433_0041", "DLA_HS000/HS00043433_0041.jp2", "Sosnosky, Theodor von", "1901-10-09", "DLA Marbach"),
    ("L04338", "HS00040271_0020", "DLA_HS000/HS00040271_0020.jp2", "Marriot, Emil", "1903-02-09", "DLA Marbach"),
    ("L03431", "MS-SCHNITZLER-B-00089-B-00001-000-00044-R", "CUL_MS_B89/MS-SCHNITZLER-B-00089-B-00001-000-00044-R.jp2", "Salten, Felix", "1906-07-17", "Cambridge UL"),
    ("L02592", "D20210927-118-1", "DLA_D2021/D20210927-118-1.jp2", "Herzfeld, Marie", "1908-01-16", "DLA Marbach"),
    ("L02586", "D20210927-106_a", "DLA_D2021/D20210927-106_a.jp2", "Hauschner, Auguste", "1908-06-17", "DLA Marbach"),
    ("L01793", "MS-SCHNITZLER-B-00030-000-00039", "CUL_MS_B30/MS-SCHNITZLER-B-00030-000-00039.jp2", "Ehrenstein, Albert", "1908-10-20", "Cambridge UL"),
    ("L01905", "MS-SCHNITZLER-B-00014-000-00009", "CUL_MS_B14/MS-SCHNITZLER-B-00014-000-00009.jp2", "Blei, Franz", "1909-12-17", "Cambridge UL"),
    ("L03540", "HS.NZ85.1.3160_0002", "DLA_HS.NZ/HS.NZ85.1.3160_0002.jp2", "Goldmann, Eva Marie", "1911-09-21", "DLA Marbach"),
    ("L02051", "MS-SCHNITZLER-B-00017-A-00001-000-00072", "CUL_MS_B17/MS-SCHNITZLER-B-00017-A-00001-000-00072.jp2", "Brandes, Georg", "1912-02-03", "Cambridge UL"),
    ("L02084", "HS.71.73_0001", "DLA_HS.71/HS.71.73_0001.jp2", "Dehmel, Richard", "1912-08-14", "DLA Marbach"),
    ("L03729", "HS000409661_0085-2", "DLA_HS000/HS000409661_0085-2.jp2", "Plessner, Elsa", "1915-11-15", "DLA Marbach"),
    ("L02305", "MS-B-00005-B-000-00324", "CUL_MS_B5/MS-B-00005-B-000-00324.jp2", "Buschbeck, Erhard", "1918-09-24", "Cambridge UL"),
    ("L02321", "HS.NZ85.1.2889_0009", "DLA_HS.NZ/HS.NZ85.1.2889_0009.jp2", "Engländer, Georg", "1919-02-27", "DLA Marbach"),
    ("L03667", "MS-SCHNITZLER-B-00118-000-00107", "CUL_MS_B118/MS-SCHNITZLER-B-00118-000-00107.jp2", "Zweig, Stefan", "1923-07-23", "Cambridge UL"),
    ("L02479", "MS-SCHNITZLER-B-0008-B-00002-000-00248", "CUL_MS_B8/MS-SCHNITZLER-B-0008-B-00002-000-00248.jp2", "Beer-Hofmann, Gabriel", "1926-10-12", "Cambridge UL"),
    ("L04007", "MS-SCHNITZLER-B-00200-000-00046", "CUL_MS_B200/MS-SCHNITZLER-B-00200-000-00046.jp2", "Zuckerkandl, Berta", "1931-07-27", "Cambridge UL"),
]

FIELDS = {
    "stratum": STRATUM,
    "source": SOURCE,
    "collection": (
        "Arthur Schnitzler: Briefwechsel mit Autorinnen und Autoren "
        "(Österreichische Akademie der Wissenschaften / ACDH-CH; "
        "Müller, Susen, Untner & Jahnke), GitHub "
        f"arthur-schnitzler/schnitzler-briefe-data @ {REPO_COMMIT[:8]}; "
        "facsimiles via ACDH-CH IIIF (Cambridge University Library & DLA Marbach)."
    ),
    "language": "German",
    "script": "Latn",
    "era": "1893–1931 (late 19c–early 20c German/Austrian literary correspondence)",
    "kind": "German Lateinschrift (Latin-script cursive) correspondence across 20 distinct writers",
    "licence": "TEI transcriptions CC BY 4.0 (ÖAW/ACDH-CH); facsimile images third-party archival rights (publish_image=false)",
    "edition_url": EDITION_URL,
    "paper_url": REPO_URL,
    "publication_city": "Vienna / Cambridge / Marbach",
    "publication_country": "Austria",
    "publish_image": False,
    "licence_permits_images": False,
    "doc_type": "handwriting",
    "gt_origin": "external-human-verified",
    "primary_slot": "de-hw-lateinschrift-20c",
    "convention": (
        "20 German/Austrian literary correspondence pages (1 page per distinct writer; "
        "19 dated 1900–1931, 1 dated 1893), each single-hand TEI style='lateinische-kurrent' "
        "and visually verified to be genuine handwritten German Lateinschrift (Latin-script "
        "cursive; excluding typescripts, pure Kurrent, and half-blank bifolia). "
        "Ground truth extracted strictly from the page slice bounded by `<pb facs='...'>` in "
        "the scholarly CC BY 4.0 TEI-XML edition: retains printed letterheads when encoded "
        "in `<seg type='letterhead'>`, `<opener>`, `<p>`, `<closer>`, `<signed>`, `<add>`, "
        "`<supplied>` (excluding editorial notes `<note>`, struck-through `<del>`, `<fw>`, "
        "and stamps). `<c rendition='#kaufmannsund'/>` renders as `&`; `<c rendition='#langesS'>` "
        "and gemination markers use the edition's normalized text. NFC-normalized; zero PUA; "
        "zero U+FFFD. Note: TEI prose contains line breaks at `<lb/>` and structural block "
        "boundaries (not every visual line break is encoded in TEI)."
    ),
    "contamination": (
        "TEI transcriptions CC BY 4.0 from ÖAW/ACDH-CH (arthur-schnitzler/schnitzler-briefe-data); "
        "facsimile images held by Cambridge UL (11 pp.) and DLA Marbach (9 pp.). "
        "Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py. "
        "Exclude any model trained on schnitzler-briefe from scoring on L95."
    ),
}

BLOCK_TAGS = {
    "p", "div", "closer", "opener", "salute", "dateline",
    "signed", "addrLine", "address", "postscript", "seg",
}


def extract_pb_page(xml_path: Path, target_facs: str) -> str:
    root = ET.parse(xml_path).getroot()
    body = root.find(".//tei:text/tei:body", NS)
    if body is None:
        raise ValueError(f"No <body> in {xml_path}")

    pages: list[tuple[str | None, list[str]]] = []
    cur_facs: str | None = None
    cur_parts: list[str] = []

    def emit(text: str | None) -> None:
        if text:
            cur_parts.append(text)

    def walk(el: ET.Element) -> None:
        nonlocal cur_facs, cur_parts
        tag = el.tag.split("}")[-1]
        if tag in ("note", "del", "fw", "figure", "stamp"):
            emit(el.tail)
            return
        if tag == "pb":
            if cur_facs is not None:
                pages.append((cur_facs, cur_parts))
            cur_facs = el.attrib.get("facs", "")
            cur_parts = []
            emit(el.tail)
            return
        if tag == "lb":
            emit("\n")
            emit(el.tail)
            return
        if tag == "space":
            emit(" ")
            emit(el.tail)
            return
        if tag == "c":
            rend = el.attrib.get("rendition", "")
            if rend == "#kaufmannsund" and not (el.text and el.text.strip()):
                emit("&")
            else:
                emit(el.text)
            emit(el.tail)
            return
        if tag in BLOCK_TAGS:
            emit("\n")
            emit(el.text)
            for child in el:
                walk(child)
            emit("\n")
            emit(el.tail)
            return
        emit(el.text)
        for child in el:
            walk(child)
        emit(el.tail)

    walk(body)
    if cur_facs is not None:
        pages.append((cur_facs, cur_parts))

    matches = [parts for facs, parts in pages if facs == target_facs]
    if len(matches) != 1:
        raise ValueError(f"{xml_path.name}: expected 1 pb for {target_facs}, got {len(matches)}")

    raw = "".join(matches[0])
    # Replace NBSP and normalize whitespace per line
    raw = raw.replace("\u00a0", " ").replace("\u00ad", "")
    lines = []
    for ln in raw.splitlines():
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if ln:
            lines.append(ln)
    text = unicodedata.normalize("NFC", "\n".join(lines))
    for ch in text:
        cp = ord(ch)
        if 0xE000 <= cp <= 0xF8FF or cp == 0xFFFD:
            raise ValueError(f"{xml_path.name}: forbidden codepoint U+{cp:04X}")
    return text


def build_pack(repo_dir: Path, sample_dir: Path, out_dir: Path, cands_json: Path) -> None:
    ed_dir = repo_dir / "data" / "editions"
    img_out = out_dir / "images"
    gt_out = out_dir / "gt"
    img_out.mkdir(parents=True, exist_ok=True)
    gt_out.mkdir(parents=True, exist_ok=True)

    # Load resolved IIIF URLs from candidates.json
    cands = {c["lid"]: c for c in json.loads(cands_json.read_text(encoding="utf-8"))}

    rows = []
    total_chars = 0
    total_lines = 0
    for idx, (lid, facs, iiif_sub, author, date_iso, repo_name) in enumerate(SELECTED, 1):
        xml_path = ed_dir / f"{lid}.xml"
        text = extract_pb_page(xml_path, facs)
        if len(text) < 350:
            raise ValueError(f"{lid} ({author}): extracted text too short ({len(text)} chars)")

        info_url = cands.get(lid, {}).get("info_url") or f"{IIIF_BASE}/{iiif_sub}/info.json"
        img_url = info_url.replace("/info.json", "/full/1600,/0/default.jpg")

        # Prefer already-downloaded verified sample image
        src_img = sample_dir / f"{lid}_{facs}.jpg"
        dst_name = f"l95-{idx:02d}-{lid.lower()}.jpg"
        dst_img = img_out / dst_name
        if src_img.exists():
            dst_img.write_bytes(src_img.read_bytes())
        else:
            req = urllib.request.Request(img_url, headers={"User-Agent": "ArchiveSuiteBench/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                dst_img.write_bytes(r.read())

        with Image.open(dst_img) as im:
            w, h = im.size
        img_bytes = dst_img.read_bytes()
        img_sha = sha256(img_bytes).hexdigest()

        gt_name = f"l95-{idx:02d}-{lid.lower()}.txt"
        gt_path = gt_out / gt_name
        gt_path.write_text(text + "\n", encoding="utf-8")
        gt_sha = sha256((text + "\n").encode("utf-8")).hexdigest()

        n_lines = len(text.splitlines())
        total_chars += len(text)
        total_lines += n_lines

        page_id = f"l95-{idx:02d}-{lid.lower()}"
        row = {
            **FIELDS,
            "id": page_id,
            "image": str(dst_img),
            "gt": str(gt_path),
            "image_filename": dst_name,
            "gt_filename": gt_name,
            "image_sha256": img_sha,
            "gt_sha256": gt_sha,
            "width": w,
            "height": h,
            "chars": len(text),
            "lines": n_lines,
            "source_letter_id": lid,
            "source_facs_id": facs,
            "source_url": f"{EDITION_URL}{lid}.html",
            "source_iiif_url": info_url,
            "author": author,
            "date": date_iso,
            "holding_repository": repo_name,
        }
        rows.append(row)
        print(f"  [{idx:02d}/20] {page_id} | {date_iso} | {author:22s} | {w}x{h} | {n_lines:2d}L {len(text):4d}ch | {repo_name}")

    manifest_path = out_dir / "l95-manifest.jsonl"
    manifest_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )

    pair_draw_sha = sha256(
        "\n".join(f"{r['image_sha256']}:{r['gt_sha256']}" for r in rows).encode("utf-8")
    ).hexdigest()
    draw_digest = sha256(
        "\n".join(f"{r['id']}:{r['gt_sha256']}" for r in rows).encode("utf-8")
    ).hexdigest()

    meta = {
        "stratum": STRATUM,
        "source": SOURCE,
        "n_pages": len(rows),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "repo_commit": REPO_COMMIT,
        "draw_digest": draw_digest,
        "pair_draw_sha256": pair_draw_sha,
        "distinct_authors": len({r["author"] for r in rows}),
        "date_range": f"{min(r['date'] for r in rows)}..{max(r['date'] for r in rows)}",
    }
    (out_dir / "l95-meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nStaged {len(rows)} pages, {total_lines} lines, {total_chars} chars, {meta['distinct_authors']} distinct authors")
    print(f"draw_digest:      {draw_digest}")
    print(f"pair_draw_sha256: {pair_draw_sha}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--sample", type=Path, required=True)
    ap.add_argument("--cands", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    build_pack(args.repo, args.sample, args.out, args.cands)


if __name__ == "__main__":
    main()
