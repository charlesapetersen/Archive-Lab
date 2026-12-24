#!/usr/bin/env python3
"""Stage N212: Guanxin lun (Treatise on Observing the Mind), Dunhuang MS Pelliot chinois 4646.

Images: 17 full-size Gallica double-page openings (views 159-175 of btv1b83002060),
split cleanly at the central gray background gutter. View N holds edition pages
2N-2 (right) and 2N-1 (left). View 159's right half is blank; view 175's left half
(page 349) contains only two columns of this treatise before another text begins,
so both are excluded, leaving 32 full single manuscript pages (P-4646-317..348).

Text: TEI edition `guanxinlun-P-4646.xml` from Marcus Bingenheimer and Chang Po-Yung,
"Four Early Chan Texts from Dunhuang - A TEI-based Edition" (Chung-hwa Institute of
Buddhist Studies, 2017-12-28). Because ~25% of characters in P.4646 (1,076 of 4,326)
are unencoded variant glyphs (<g ref="..."/> inside <orig reg="..."/>), every <orig>
element is rendered with the editors' regularized Unicode form (@reg). Modern editorial
punctuation (<pc>), footnote pointers (<ptr>), spacing markers (<space>), and deleted
characters (<del>) are omitted; <choice> keeps <sic> (what is written on the page);
<add> inside <subst> and inline <reg> characters are kept.
"""
from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
import sys
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extension_manifest as ext

STRATUM = "N212"
SOURCE = "dunhuang_guanxinlun_p4646"
TEI_NS = "http://www.tei-c.org/ns/1.0"
WORK_URL = "https://gallica.bnf.fr/ark:/12148/btv1b83002060/f159.item"
EDITION_URL = "https://zenodo.org/records/1133490"
SKIP_TAGS = {"pc", "ptr", "note", "space", "del"}
FIRST_PAGE = 317
LAST_PAGE = 348


def _local(tag: str) -> str:
    return tag.split("}", 1)[-1]


def _render_element(el: ET.Element, out: list[str], current_page: list[str | None],
                    pages: dict[str, list[str]]) -> None:
    tag = _local(el.tag)
    if tag in SKIP_TAGS:
        return
    if tag == "milestone" and el.attrib.get("unit") == "page":
        pid = el.attrib["n"]
        current_page[0] = pid
        pages.setdefault(pid, [])
        return
    if tag == "lb":
        pid = current_page[0]
        if pid is not None and pages[pid] and not pages[pid][-1].endswith("\n"):
            pages[pid].append("\n")
        return
    if tag == "orig":
        reg = el.attrib.get("reg")
        if not reg:
            raise ValueError(f"<orig> missing @reg on {current_page[0]}: {ET.tostring(el, encoding='unicode')}")
        if current_page[0] is not None:
            pages[current_page[0]].append(reg)
        return
    if tag == "choice":
        sic = el.find(f"{{{TEI_NS}}}sic")
        if sic is not None:
            _render_children(sic, out, current_page, pages)
        else:
            _render_children(el, out, current_page, pages)
        return
    _render_children(el, out, current_page, pages)


def _render_children(el: ET.Element, out: list[str], current_page: list[str | None],
                     pages: dict[str, list[str]]) -> None:
    pid = current_page[0]
    if el.text and pid is not None:
        pages[pid].append(el.text)
    for child in el:
        _render_element(child, out, current_page, pages)
        pid = current_page[0]
        if child.tail and pid is not None:
            pages[pid].append(child.tail)


def parse_tei_pages(xml_path: Path) -> dict[str, str]:
    root = ET.parse(xml_path).getroot()
    body = root.find(f".//{{{TEI_NS}}}body")
    if body is None:
        raise ValueError(f"No TEI <body> in {xml_path}")
    raw: dict[str, list[str]] = {}
    _render_element(body, [], [None], raw)
    result: dict[str, str] = {}
    for pid, chunks in raw.items():
        text = "".join(chunks)
        lines = [line.strip() for line in text.splitlines()]
        lines = [line for line in lines if line]
        result[pid] = unicodedata.normalize("NFC", "\n".join(lines))
    return result


def find_gutter_mid(im: Image.Image) -> int:
    """Locate the midpoint of the central neutral-gray Gallica background gutter."""
    w, h = im.size
    small = im.crop((0, int(0.05 * h), w, int(0.95 * h))).resize((w, 120)).convert("RGB")
    px = small.load()
    lo, hi = int(0.42 * w), int(0.58 * w)
    bg_cols = []
    for x in range(lo, hi):
        rs = [px[x, y][0] for y in range(120)]
        gs = [px[x, y][1] for y in range(120)]
        bs = [px[x, y][2] for y in range(120)]
        spread = max(max(rs) - min(rs), max(gs) - min(gs), max(bs) - min(bs))
        chroma = max(abs(sum(rs) - sum(gs)), abs(sum(rs) - sum(bs)), abs(sum(gs) - sum(bs))) / 120.0
        if spread < 35 and chroma < 8.0:
            bg_cols.append(x)
    if not bg_cols:
        raise ValueError(f"Could not detect central gutter in opening of size {im.size}")
    return (bg_cols[0] + bg_cols[-1]) // 2


def stage(input_dir: Path, output: Path, *, verify: bool = False) -> dict:
    xml_path = input_dir / "guanxinlun-P-4646.xml"
    tei_pages = parse_tei_pages(xml_path)
    pages = []

    for view in range(159, 176):
        jpg_path = input_dir / f"p4646-f{view}.jpg"
        with Image.open(jpg_path) as im:
            im = im.convert("RGB")
            w, h = im.size
            mid = find_gutter_mid(im)
            # View N: right half = 2N-2, left half = 2N-1.
            halves = [
                (2 * view - 2, (mid, 0, w, h), "right"),
                (2 * view - 1, (0, 0, mid, h), "left"),
            ]
            for page_num, box, side in halves:
                if page_num < FIRST_PAGE or page_num > LAST_PAGE:
                    continue
                pid = f"P-4646-{page_num}"
                if pid not in tei_pages:
                    raise ValueError(f"Missing TEI page {pid}")
                text = tei_pages[pid]
                crop = im.crop(box)
                buf = BytesIO()
                crop.save(buf, format="JPEG", quality=95)
                pages.append(ext.StagedPage(
                    f"p{page_num}",
                    buf.getvalue(),
                    text,
                    {
                        "source_page": page_num,
                        "item_url": f"https://gallica.bnf.fr/ark:/12148/btv1b83002060/f{view}.item",
                        "reference_url": EDITION_URL,
                        "collection": f"Pelliot chinois 4646 (view f{view} {side}, edition page {page_num})",
                    },
                    suffix=".jpg",
                ))

    if len(pages) != (LAST_PAGE - FIRST_PAGE + 1):
        raise ValueError(f"Expected {LAST_PAGE - FIRST_PAGE + 1} pages, got {len(pages)}")

    return ext.stage_stratum(output, pages, fields={
        "stratum": STRATUM,
        "source": SOURCE,
        "track": "depth",
        "language": "Chinese (Classical)",
        "script": "Hant",
        "era": "8th–10th century (Tang–Five Dynasties)",
        "kind": "Dunhuang manuscript bookhand (early kaishu / xiejingti): Chan treatise",
        "work_url": WORK_URL,
        "edition_url": EDITION_URL,
        "publication_city": "not published (manuscript)",
        "publication_country": "China (Dunhuang; held in Paris, BnF)",
        "licence": (
            "TEI edition (Bingenheimer & Chang 2017): CC BY-SA 4.0 per README/headers (Zenodo record notes CC BY 4.0); "
            "BnF Gallica manuscript scans: non-commercial research/private study per Gallica conditions of use. "
            "Private evaluation, publish_image=false."
        ),
        "convention": (
            "Image: single manuscript page cropped from Gallica double-page opening (btv1b83002060 views f159-f175) "
            "at the central gray background gutter. View 159 right (blank) and view 175 left (page 349, which has only "
            "two columns before another text) are excluded, leaving 32 full pages (317-348). "
            "Truth: TEI transcription of P.4646 by Marcus Bingenheimer and Chang Po-Yung (Chung-hwa Institute of Buddhist "
            "Studies, 2017), NFC, one column per line. About 25% of P.4646 characters (1,076 of 4,326) are unencoded "
            "variant glyphs (<g ref='...'/> inside <orig reg='...'/>), so every <orig> is rendered with the editors' "
            "standard Unicode form (@reg). Modern editorial punctuation (<pc>), footnote pointers (<ptr>), spacing "
            "markers (<space>), and deleted characters (<del>) are omitted; <choice> keeps <sic> (as written); "
            "<add> in <subst> and inline <reg> characters are kept."
        ),
        "contamination": (
            "The Guanxin lun (attributed to Shenxiu) is a known early Chan text (also printed in Taisho T48n2009), "
            "so language-model prior knowledge is possible, though P.4646 is a distinct Dunhuang witness with variant "
            "orthography and the BnF images require Gallica navigation. "
            "Proprietary model exposure is unknown."
        ),
    }, image_checks={"min_side": 600}, verify=verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.input, args.output, verify=args.verify)
