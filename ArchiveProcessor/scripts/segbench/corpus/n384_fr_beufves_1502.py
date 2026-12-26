#!/usr/bin/env python3
"""Stage N384: Beufves d'Anthonne / Bueve de Hantonne (Paris: Michel Le Noir, 1502).

Closes Tier 1.a slot ``fr-type-incunabula-15c`` (15c–early 16c French
gothic/bâtarde incunabula & Lyon/Paris print) with 12 clean two-column
lettre bâtarde folio pages (~37,000 chars) from the earliest Paris printed
edition of *Beufves d'Anthonne* (October 8, 1502; BnF RES-Y2-674,
``ark:/12148/btv1b8600118k``).

Sources:
- Images & ALTO-XML v4 ground truth: ``Gallicorpora/HTR-imprime-gothique-16e-siecle``
  at pinned commit ``35b02f7fed1822ae0dff77366287eb32dc335786``
  (GitHub LICENSE ``CC0-1.0``, ``htr-united.yml`` ``CC-BY 4.0``; original BnF
  Gallica archival JPEG bytes preserved untouched; ``publish_image=False``).
- Excluded ``f9`` (title/brackets ``⟦⟧``), ``f10`` (blank/woodcut only),
  ``f20``/``f23`` (inconsistent stray long-s ``ſ``), and ``f13``/``f21``/``f35``
  (redundant QuireMarks pages); selected 12 pure two-column folios
  (``f11, f12, f14, f15, f16, f17, f22, f24, f25, f27, f29, f31``).

GT policy (Tier 2 reference, external-human-unreviewed):
- Strictly ``MainZone`` (including ``MainZone#1`` / ``MainZone#2`` sorted
  left-to-right by ``HPOS``) ``TextLine/String/@CONTENT`` from SegmOnto
  ALTO-XML ``.chocomufin.xml``, excluding ``QuireMarksZone``, ``StampZone``,
  and ``GraphicZone``.
- NFC-normalized diplomatic Middle French orthography preserving original
  1502 typography and scribal/typographic abbreviations (``¬``, ``¶``, ``⁊``,
  ``̃``, ``ͥ``, ``ͬ``, ``ꝑ``, ``ꝓ``, ``ꝰ``, ``ꝙ``, ``ꝯ``).
- eScriptorium exported woodcut ``DropCapitalZone`` letters as standalone
  1-char ``<String>`` entries out of reading order inside ``MainZone``;
  all 23 drop-cap letters across the 12 pages were visually verified against
  the source BnF folios and restored onto their opening line via
  ``DROPCAP_MERGES``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

STRATUM = "N384"
SOURCE = "fr-beufves-d-anthonne-1502"
PINNED_SHA = "35b02f7fed1822ae0dff77366287eb32dc335786"
REPO_URL = f"https://github.com/Gallicorpora/HTR-imprime-gothique-16e-siecle/tree/{PINNED_SHA}/data/btv1b8600118k"
RAW_BASE = f"https://raw.githubusercontent.com/Gallicorpora/HTR-imprime-gothique-16e-siecle/{PINNED_SHA}/data/btv1b8600118k"
GALLICA_URL = "https://gallica.bnf.fr/ark:/12148/btv1b8600118k"
LICENCE = (
    "BnF Gallica btv1b8600118k (public-domain 1502 print, RES-Y2-674) via "
    f"Gallicorpora/HTR-imprime-gothique-16e-siecle @ {PINNED_SHA[:12]} "
    "(GitHub LICENSE CC0-1.0; htr-united.yml CC-BY 4.0; publish_image=false)."
)

# (stem, topic)
PAGES = [
    ("f11", "Prologue opening: birth of Beufves de Hantonne and Bibliotheca Regia stamp"),
    ("f12", "Premier chapitre: the countess plots against Count Guyon"),
    ("f14", "Ambush in the forest and death of Count Guyon de Hantonne"),
    ("f15", "Aftermath of the murder and the countess's counsel"),
    ("f16", "Court of Count Guyon and young Beufves rebuking his mother"),
    ("f17", "Chapitre ii: Sebault pressured by the two traitors Fromont and Haston"),
    ("f22", "Chapitre iiii: Beufves saves Sebault and his wife from death"),
    ("f24", "Chapitre v: the good abbot protects young Beufves"),
    ("f25", "Doon of Maience accuses the countess and departs"),
    ("f27", "Merchants of Roussillon bring Beufves to King Hermin of Armenia"),
    ("f29", "Beufves grows up at the court of Armenia and rides Arondel in tournament"),
    ("f31", "King Hermin hears his daughter Josienne's request for Beufves"),
]

# Visually verified DropCapitalZone restorations:
# stem -> list of (standalone_char, target_line_exact, replacement_line)
DROPCAP_MERGES: dict[str, list[tuple[str, str, str]]] = {
    "f11": [
        ("P", "Ournea\u0303t met lhomme", "POurnea\u0303t met lhomme"),
        ("C", "Elle dame uoyant son", "CElle dame uoyant son"),
    ],
    "f12": [
        ("L", "A fausce dame ainsi en", "LA fausce dame ainsi en"),
        ("S", "Aincte marie cõme fut guy", "SAincte marie cõme fut guy"),
    ],
    "f14": [
        ("L", "E conte guion uoyant la", "LE conte guion uoyant la"),
        ("L", "A ou guiõ fut occis estoiẽt", "LA ou guiõ fut occis estoiẽt"),
    ],
    "f15": [
        ("L", "Onguemẽt sõgea la dame", "LOnguemẽt sõgea la dame"),
    ],
    "f16": [
        ("A", "La court du conte Buyon", "A La court du conte Buyon"),
    ],
    "f17": [
        ("M", "Oult fut dolẽte la femme", "MOult fut dolẽte la femme"),
        ("S", "Ebault le baron courrouce", "SEbault le baron courrouce"),
    ],
    "f22": [
        ("T", "Andis q̃ la dame entendit", "TAndis q̃ la dame entendit"),
        ("Q", "Uãt beufuon qͥ estoit", "QUãt beufuon qͥ estoit"),
    ],
    "f24": [
        ("C", "Es parolles oyt beufuon et", "CEs parolles oyt beufuon et"),
        ("L", "E bon abbe doubtãt la", "LE bon abbe doubtãt la"),
    ],
    "f25": [
        ("A", "Ces parolles sest se conte", "A Ces parolles sest se conte"),
    ],
    "f27": [
        ("C", "y dit lystoire que quant", "Cy dit lystoire que quant"),
        ("L", "e roy hermin cheuauchant", "Le roy hermin cheuauchant"),
    ],
    "f29": [
        ("P", "Ar certain temps fut", "PAr certain temps fut"),
        ("U", "Ng escuyer qͥ la estoit uoy¬", "UNg escuyer qͥ la estoit uoy¬"),
        ("L", "Es dames estoient a", "LEs dames estoient a"),
    ],
    "f31": [
        ("L", "E roy hermin darme¬", "LE roy hermin darme¬"),
        ("O", "R fut moult ioyeuse", "OR fut moult ioyeuse"),
    ],
}

NS = {"a": "http://www.loc.gov/standards/alto/ns-v4#"}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_page_lines(xml_path: pathlib.Path, stem: str) -> list[str]:
    root = ET.parse(xml_path).getroot()
    tags = {t.attrib["ID"]: t.attrib.get("LABEL", "") for t in root.findall(".//a:OtherTag", NS)}

    blocks = []
    for blk in root.findall(".//a:TextBlock", NS):
        lbl = " ".join(tags.get(t, t) for t in blk.attrib.get("TAGREFS", "").split())
        if "MainZone" not in lbl:
            continue
        hpos = float(blk.attrib.get("HPOS", "0"))
        vpos = float(blk.attrib.get("VPOS", "0"))
        lines = []
        for tl in blk.findall("a:TextLine", NS):
            s = tl.find("a:String", NS)
            if s is None:
                continue
            c = s.attrib.get("CONTENT", "")
            if c.strip():
                lines.append(c)
        # Keep MainZone (title/prologue on f11) above columns, then left-to-right by HPOS.
        is_col = "#" in lbl
        blocks.append((1 if is_col else 0, hpos if is_col else vpos, lbl, lines))

    blocks.sort(key=lambda b: (b[0], b[1]))
    all_lines: list[str] = []
    for _, _, _, lines in blocks:
        all_lines.extend(lines)

    # Restore every visually verified standalone DropCapitalZone character.
    merges = DROPCAP_MERGES.get(stem, [])
    for ch, target, replacement in merges:
        # Remove one standalone ch entry.
        try:
            dc_idx = next(i for i, ln in enumerate(all_lines) if ln.strip() == ch)
        except StopIteration as exc:
            raise ValueError(f"{stem}: standalone drop cap {ch!r} not found") from exc
        all_lines.pop(dc_idx)
        # Replace exact target line.
        try:
            t_idx = all_lines.index(target)
        except ValueError as exc:
            raise ValueError(f"{stem}: target line {target!r} not found") from exc
        all_lines[t_idx] = replacement

    # Confirm no leftover standalone 1-char lines remain.
    leftover = [ln for ln in all_lines if len(ln.strip()) == 1]
    if leftover:
        raise ValueError(f"{stem}: leftover standalone 1-char lines: {leftover}")

    normalized = [unicodedata.normalize("NFC", ln.strip()) for ln in all_lines if ln.strip()]
    joined = "\n".join(normalized)
    if "ſ" in joined or "⟦" in joined or "⟧" in joined:
        raise ValueError(f"{stem}: unexpected stray char in output")
    return normalized


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1/btv1b8600118k",
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1/stage-N384",
    )
    args = ap.parse_args()

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    total_lines = 0
    for stem, topic in PAGES:
        src_img = args.cache / f"{stem}.jpg"
        src_xml = args.cache / f"{stem}.chocomufin.xml"
        if not src_img.is_file() or not src_xml.is_file():
            raise FileNotFoundError(f"Missing {src_img} or {src_xml}")

        lines = extract_page_lines(src_xml, stem)
        gt_text = "\n".join(lines) + "\n"

        page_id = stem
        img_name = f"{SOURCE}__{page_id}.jpg"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        # Preserve original BnF archival JPEG bytes untouched.
        img_out.write_bytes(src_img.read_bytes())
        with Image.open(img_out) as im:
            width, height = im.size

        txt_out.write_text(gt_text, encoding="utf-8")
        chars = len(gt_text)
        total_chars += chars
        total_lines += len(lines)

        rows.append(
            {
                "collection": (
                    "BnF Gallica (RES-Y2-674, ark:/12148/btv1b8600118k) via "
                    f"Gallicorpora/HTR-imprime-gothique-16e-siecle @ {PINNED_SHA[:12]} "
                    "(CC0-1.0 / CC-BY 4.0)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual). "
                    "Exclude Gallicorpora HTR-imprime-gothique-16e-siecle / CATMuS-trained models."
                ),
                "convention": (
                    "Line-by-line diplomatic Middle French transcription from SegmOnto "
                    "ALTO-XML .chocomufin.xml (MainZone / MainZone#1 / MainZone#2 sorted "
                    "left-to-right by HPOS; QuireMarksZone/StampZone/GraphicZone excluded), "
                    "NFC-normalized, preserving original 1502 typography and abbreviations "
                    "(¬, ¶, ⁊, combining nasal tilde/superscripts, ꝑ, ꝓ, ꝰ, ꝙ, ꝯ). "
                    "All 22 standalone woodcut DropCapitalZone letters exported out of order "
                    "by eScriptorium were visually verified and restored to their opening lines."
                ),
                "doc_type": "print",
                "document_date": "1502-10-08",
                "edition_url": GALLICA_URL,
                "era": "early 16c French post-incunable (1502, Michel Le Noir Paris lettre bâtarde type)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": f"{RAW_BASE}/{stem}.jpg",
                "item_url": GALLICA_URL,
                "kind": f"Early 16c French gothic/bâtarde two-column print — Beufves d'Anthonne (1502), {stem} ({topic})",
                "language": "French",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Paris",
                "publication_country": "France",
                "publish_image": False,
                "reference_url": f"{RAW_BASE}/{stem}.chocomufin.xml",
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"{stem} (btv1b8600118k/{stem}.jpg, {stem}.chocomufin.xml)",
                "source_work": "Beufves d'Anthonne / Bueve de Hantonne (Paris: Michel Le Noir, 1502-10-08, BnF RES-Y2-674)",
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": len(lines),
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:4s} | {width}x{height} | {len(lines):2d}L | {chars:4d}ch | {lines[0][:50]}")

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
