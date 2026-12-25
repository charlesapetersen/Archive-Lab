#!/usr/bin/env python3
"""Stage N363: A Short Narrative of the Horrid Massacre in Boston (1770).

Closes Tier 1.a slot ``en-type-18c-colonial-americas`` (18c Colonial North
American & Caribbean English letterpress & newspapers, 1700–1810) with 12 clean,
spotless octavo pages printed in Boston by Edes and Gill in Queen-Street and
T. & J. Fleet in Cornhill, 1770 (Bowdoin, Warren & Pemberton committee report
plus Appendix depositions).

Sources:
- Images: Boston Public Library, Rare Books Department (H.89.215S; Ezra Stiles
  copy, acquired Dec. 3, 1925), digitized in full color via Internet Archive
  ``shortnarrativeof00bost``
  (https://archive.org/details/shortnarrativeof00bost). Public domain, 500 ppi
  physical leaf scans (NOT microfilm).
- Transcriptions: Evans Early American Imprints Text Creation Partnership
  (Evans-TCP) Phase I, ``N09070.xml`` (Evans 11580, Readex Image Set 11580),
  CC0 1.0 Public Domain
  (https://raw.githubusercontent.com/textcreationpartnership/N09070/master/N09070.xml).

GT policy (Tier 2 reference, external-human-unreviewed):
- Original-spelling diplomatic 18c colonial American English transcription
  preserving long-s (U+017F), original capitalization, italic/roman spelling
  variants, and punctuation.
- Line-end hyphenation (``<g ref="char:EOLhyphen"/>``) joined; catchwords and
  running headers omitted (Evans-TCP convention); NFC normalized.
- Footnote on p. 11 (``<note n="*" place="bottom">``) moved to bottom of page
  to match physical reading order.
- Three pixel-verified micro-fixes against the BPL color scans:
  - p. 15: ``withdrew`` -> ``with-`` (TCP appended catchword ``draw``)
  - p. 26: ``depoſitions,`` -> ``depoſitions.`` (clear period on scan)
  - app. p. 11: ``Margaret Swanſborough, her mark. ✚`` ->
    ``Margaret ✚ Swanſborough, her mark.`` (exact printed order)
- One Readex microcard ``<gap>`` across the 12 selected pages (app. p. 31,
  ``30 & <gap/>0``) was read directly off the crisp BPL color scan as ``4``
  (``30 & 40``) and restored verbatim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata
from PIL import Image

STRATUM = "N363"
SOURCE = "en-boston-massacre-1770"
IA_ITEM = "shortnarrativeof00bost"
WORK_URL = f"https://archive.org/details/{IA_ITEM}"
TCP_URL = "https://raw.githubusercontent.com/textcreationpartnership/N09070/master/N09070.xml"
LICENCE = (
    "Images: Boston Public Library Rare Books Department via Internet Archive "
    "(shortnarrativeof00bost, public domain, 1770); Transcription: Evans-TCP Phase I "
    "N09070 CC0 1.0 Public Domain."
)

# (tcp_pb_index, ia_jp2_frame, label, source_page_desc, topic)
PAGES = [
    (4, 7, "p003", "unnumbered p. [3] (IA frame 0007, TCP pb 4)", "Town Meeting warrant (12 March 1770) appointing Bowdoin, Warren & Pemberton"),
    (7, 10, "p006", "p. 6 (IA frame 0010, TCP pb 7)", "Commissioners of the Customs residence in Boston and commerce impact"),
    (12, 15, "p011", "p. 11 (IA frame 0015, TCP pb 12)", "Capt. Wilson, evening of 5 March victims incl. Crispus Attucks, with footnote"),
    (16, 19, "p015", "p. 15 (IA frame 0019, TCP pb 16)", "Custom-House gun flashes, Benjamin Andrews & Samuel Drowne accounts"),
    (22, 25, "p021", "p. 21 (IA frame 0025, TCP pb 22)", "Robert Pierpont, Henry Bass & Samuel Atwood King-street encounters"),
    (27, 30, "p026", "p. 26 (IA frame 0030, TCP pb 27)", "Royal Exchange lane, King-street & meeting-house bell ringing"),
    (33, 36, "p032", "p. 32 (IA frame 0036, TCP pb 33)", "Removal of troops to Castle-Island and town message to Lt.-Governor"),
    (39, 53, "app001", "Appendix p. [1] (IA frame 0053, TCP pb 39)", "Appendix heading and Deposition No. 1 (John Wilme)"),
    (49, 63, "app011", "Appendix p. 11 (IA frame 0063, TCP pb 49)", "Depositions: Matthew Adams, Caleb Swan (No. 19), Margaret Swansborough (No. 20)"),
    (69, 83, "app031", "Appendix p. 31 (IA frame 0083, TCP pb 69)", "Depositions: William Tant and Thomas Cain (No. 46)"),
    (89, 103, "app051", "Appendix p. 51 (IA frame 0103, TCP pb 89)", "Eyewitness affidavit of the firing in King-street"),
    (109, 123, "app071", "Appendix p. 71 (IA frame 0123, TCP pb 109)", "Mary Russell jurat, Ephraim Fenno (No. 91) and David Loring (No. 92)"),
]

# Pixel-verified restorations of Readex microcard <gap> spots read directly
# from the Boston Public Library color scans (shortnarrativeof00bost_jp2).
GAP_RESTORATIONS: dict[int, list[str]] = {
    69: ["4"],
}

# Pixel-verified micro-fixes against BPL color scans.
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {
    16: [("ſtooping poſture withdrew", "ſtooping poſture with-")],
    27: [("affirmed in ſeveral depoſitions,", "affirmed in ſeveral depoſitions.")],
    49: [("Margaret Swanſborough, her mark. ✚", "Margaret ✚ Swanſborough, her mark.")],
    109: [("Suffolk, ſſ.Boſton,", "Suffolk, ſſ. Boſton,")],
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _clean_fragment(raw: str) -> str:
    s = re.sub(r'<g ref="char:EOLhyphen"/>\s*', "", raw)
    s = re.sub(r'<g ref="char:punc">([^<]*)</g>', r"\1", s)
    s = re.sub(r'<g ref="char:cross">([^<]*)</g>', r"\1", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def extract_tcp_page_text(xml_text: str, pb_index: int) -> str:
    body = xml_text[xml_text.find("<text"):]
    parts = re.split(r"(<pb\b[^>]*/>)", body)
    slot = (pb_index - 1) * 2 + 1
    if slot + 1 >= len(parts):
        raise ValueError(f"pb_index {pb_index} out of range (max {(len(parts) - 1) // 2})")
    raw = parts[slot + 1]

    restores = list(GAP_RESTORATIONS.get(pb_index, []))
    found_gaps = 0

    def _repl_gap(_m: re.Match[str]) -> str:
        nonlocal found_gaps
        if found_gaps >= len(restores):
            raise ValueError(f"pb_index {pb_index}: more <gap> tags than restores ({len(restores)})")
        val = restores[found_gaps]
        found_gaps += 1
        return val

    raw = re.sub(r"<gap\b[^>]*>.*?</gap>|<gap\b[^>]*/>", _repl_gap, raw, flags=re.S)
    if found_gaps != len(restores):
        raise ValueError(f"pb_index {pb_index}: expected {len(restores)} <gap> tags, found {found_gaps}")

    # Move place="bottom" footnotes to the bottom of the page text to match physical layout.
    footnotes: list[str] = []

    def _pull_note(m: re.Match[str]) -> str:
        tag_attrs, inner = m.group(1), m.group(2)
        n_m = re.search(r'n="([^"]*)"', tag_attrs)
        marker = f"{n_m.group(1)} " if n_m else ""
        footnotes.append(marker + _clean_fragment(inner))
        return ""

    raw_no_notes = re.sub(
        r'<note\b([^>]*place="bottom"[^>]*)>(.*?)</note>',
        _pull_note,
        raw,
        flags=re.S,
    )

    body_text = _clean_fragment(raw_no_notes)
    s = " ".join([body_text] + footnotes).strip()

    for old, new in PAGE_FIXES.get(pb_index, []):
        if old not in s:
            raise ValueError(f"Expected substring {old!r} not found on pb_index={pb_index}")
        s = s.replace(old, new, 1)

    return unicodedata.normalize("NFC", s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        required=True,
        help="Directory holding N09070.xml and fXXXX.jp2 frames",
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        required=True,
        help="Output staging directory (e.g. stage-N363)",
    )
    ap.add_argument("--max-width", type=int, default=1600)
    args = ap.parse_args()

    xml_path = args.cache / "N09070.xml"
    if not xml_path.is_file():
        raise FileNotFoundError(f"Missing {xml_path}")
    xml_text = xml_path.read_text(encoding="utf-8")

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    for pb_idx, frame, page_id, src_page, topic in PAGES:
        jp2_path = args.cache / f"f{frame:04d}.jp2"
        if not jp2_path.is_file():
            jp2_path = args.cache / f"{IA_ITEM}_{frame:04d}.jp2"
        if not jp2_path.is_file():
            raise FileNotFoundError(f"Missing JP2 for frame {frame:04d} in {args.cache}")

        gt_text = extract_tcp_page_text(xml_text, pb_idx)
        img_name = f"{SOURCE}__{page_id}.png"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        with Image.open(jp2_path) as im:
            rgb = im.convert("RGB")
            if args.max_width and rgb.width > args.max_width:
                new_h = int(round(rgb.height * args.max_width / rgb.width))
                rgb = rgb.resize((args.max_width, new_h), Image.LANCZOS)
            rgb.save(img_out, format="PNG", optimize=True)
            width, height = rgb.size

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text)
        total_chars += chars

        item_url = f"https://archive.org/details/{IA_ITEM}/page/n{frame}/mode/1up"
        img_url = f"https://archive.org/download/{IA_ITEM}/{IA_ITEM}_jp2.zip/{IA_ITEM}_jp2%2F{IA_ITEM}_{frame:04d}.jp2"

        rows.append(
            {
                "collection": (
                    "Boston Public Library Rare Books Department (H.89.215S; Ezra Stiles copy) "
                    "via Internet Archive shortnarrativeof00bost; transcription via Evans-TCP "
                    "Phase I N09070 (Evans 11580, CC0 1.0)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Original-spelling diplomatic 18c colonial American English transcription "
                    "(Evans-TCP Phase I N09070, CC0 1.0). Long-s (U+017F), original capitalization, "
                    "spelling variants, and punctuation preserved; line-end hyphenation joined; "
                    "catchwords and running headers omitted; bottom footnotes placed at page end; "
                    "NFC normalized. Three pixel-verified micro-fixes applied against BPL scans "
                    "(p. 15 withdrew->with-, p. 26 trailing period, app. p. 11 cross mark order) "
                    "and one Readex <gap> restored from BPL scan (app. p. 31: 30 & 40)."
                ),
                "doc_type": "print",
                "document_date": "1770",
                "edition_url": WORK_URL,
                "era": "18c Colonial North American English letterpress (1770, Boston: Edes & Gill)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": item_url,
                "kind": f"18c Colonial American pamphlet — Boston Massacre Narrative (1770), {page_id} ({topic})",
                "language": "English",
                "licence": LICENCE,
                "licence_permits_images": True,
                "page_id": page_id,
                "publication_city": "Boston",
                "publication_country": "British America (Massachusetts Bay)",
                "publish_image": False,
                "reference_url": TCP_URL,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": src_page,
                "source_work": (
                    "A Short Narrative of the Horrid Massacre in Boston, perpetrated in the "
                    "Evening of the Fifth Day of March, 1770 (Boston: Printed by Order of the "
                    "Town of Boston, and sold by Edes and Gill, and T. & J. Fleet, 1770)"
                ),
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": 1,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:8s} | {width}x{height} | {chars:4d} chars | {gt_text[:55]}")

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
