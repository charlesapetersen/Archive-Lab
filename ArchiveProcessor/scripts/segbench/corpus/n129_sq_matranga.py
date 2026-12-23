#!/usr/bin/env python3
"""Stage pinned DigiVatLib JPEGs with the TITUS diplomatic edition of Matranga (1592)."""
from __future__ import annotations

import argparse
from hashlib import sha256
import html
from pathlib import Path
import re
import unicodedata

import extension_manifest as ext


REFERENCE = "https://titus.uni-frankfurt.de/texte/etcs/alban/matranga/matra.htm"
ITEM = "https://digi.vatlib.it/view/MSS_Barb.lat.3454"
MANIFEST_URL = "https://digi.vatlib.it/iiif/MSS_Barb.lat.3454/manifest.json"
EDITION_SHA256 = "32184a426e4fc155134e0e3479000b45f5ca70769f7ed7f8de96aa49147d2589"

# 16 bracket-free, predominantly Albanian folio sides from Barb. lat. 3454 (1592).
# Folios 8v, 20r, 26r, 30v, 32v, and 38v are excluded due to editorial brackets or asterisks.
SCANS = {
    "10r": ("barb_lat_3454_10r.jpg", "9b93c5819b91a4bec473c8aca1e00f52518320b04e3636d50a2b876d0a229a79"),
    "11v": ("barb_lat_3454_11v.jpg", "1f266c3c7e1291d59329ab66dc9b8494cb3627c93158594154d54a8bf7d1bae4"),
    "12r": ("barb_lat_3454_12r.jpg", "685ffa05801d34dc0181038f0ef21417e237da36c0d95b765ad4856b67a78150"),
    "16v": ("barb_lat_3454_16v.jpg", "ad8828f88a557faca5c7da5ac10a1d0d7e9ed708559ee5b4f770de3f23c3ddbe"),
    "17r": ("barb_lat_3454_17r.jpg", "8c35e10dc54b917b87a56dec91a8a4f89cf9927ce34aa307530905e513229031"),
    "24v": ("barb_lat_3454_24v.jpg", "de2fcc40bc901d47a4410c4e286333ed946e1cfb02afd6f6a312b04c7d584629"),
    "28r": ("barb_lat_3454_28r.jpg", "5eeca8a40917da066face9a90c00eeefa6e6860cc23a7f5cbf8b63b6e6f8aaa3"),
    "29v": ("barb_lat_3454_29v.jpg", "cabfe4f31e978f2509a154d88e323462731e7cf53f52c721691a8f8b7f4e3c86"),
    "31v": ("barb_lat_3454_31v.jpg", "c36629386603832a3f1568b579164b59cebf2c94e48eb7c6b04154b4a685403e"),
    "35v": ("barb_lat_3454_35v.jpg", "0ab9d3255724fe0f8683f3285d3dedf97b69b2ec12b57edaa920a6f412178ab2"),
    "39v": ("barb_lat_3454_39v.jpg", "34316fef47b4f96c7e3a9e40eff3e6a81d0674c49cffcf36531e0b455b1d7f26"),
    "42v": ("barb_lat_3454_42v.jpg", "57e8eecb1370b6f36f28705c39430f093daa4b33f8567af2140529485af46dd6"),
    "43v": ("barb_lat_3454_43v.jpg", "98ed94efbf17725036927237f85e139144d673313290a0c7452185538e5475d0"),
    "45r": ("barb_lat_3454_45r.jpg", "2e791741ba5cf5b5d5a0101bb2c3d70251f859b2c5bc8dcddcc9f522b130b31f"),
    "46v": ("barb_lat_3454_46v.jpg", "6f568362893607a033a104d083d7e1c4a1339582cbb5a553eb0cf63492356c6e"),
    "47r": ("barb_lat_3454_47r.jpg", "87ed836c1929f45c81b88bee07caa8c999a77cc64945640c1a7224e15010b341"),
}

PAGE_SPLIT = re.compile(r'<!Level 4>Page:\s*([^<]+)<A NAME="[^"]*">&nbsp;</A></sPAN>')
LINE_SPLIT = re.compile(r'<!Level 5>Line:\s*\d+<A NAME="[^"]*">&nbsp;</A></sPAN>')
BR_SPLIT = re.compile(r"<BR\s*/?>", re.I)


def read_pages(raw_html: str) -> dict[str, str]:
    parts = PAGE_SPLIT.split(raw_html)
    pages: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        pg = parts[i].strip()
        if pg == "n.":
            continue
        label = pg if pg.endswith("v") else f"{pg}r"
        if label in pages:
            raise ValueError(f"Duplicate folio marker in TITUS HTML: {label}")
        pages[label] = parts[i + 1]
    if len(pages) < 80:
        raise ValueError(f"Expected >=80 folio markers in TITUS HTML, got {len(pages)}")
    return pages


def folio_text(label: str, body: str) -> str:
    """Extract diplomatic manuscript text in line order, dropping Sciambra's interlinear gloss."""
    chunks = LINE_SPLIT.split(body)
    if len(chunks) < 2:
        raise ValueError(f"{label}: no line markers found")
    lines: list[str] = []
    for ch in chunks[1:]:
        segs = BR_SPLIT.split(ch)
        kept: list[str] = []
        for seg in segs:
            # Drop Sciambra's interlinear modern-Albanian pseudo-phonological reading.
            if re.search(r"id=buto", seg):
                continue
            txt = re.sub(r"<[^>]+>", "", seg)
            txt = html.unescape(txt).replace("\xa0", " ")
            txt = re.sub(r"[ \t]+", " ", txt).strip()
            if txt:
                kept.append(txt)
        if kept:
            lines.append(" ".join(kept))
    if not lines:
        raise ValueError(f"{label}: extracted empty body text")
    # Convert TITUS spacing acute U+00B4 to combining acute U+0301, then NFC-normalize.
    truth = unicodedata.normalize("NFC", "\n".join(lines).replace("\u00b4", "\u0301"))
    if re.search(r"[\[\]{}\ufffd*]", truth) or any(unicodedata.category(c) == "Co" for c in truth):
        raise ValueError(f"{label}: unexpected editorial markup or private-use glyph")
    if "\u044a" in truth:
        raise ValueError(f"{label}: stray Cyrillic hard sign in Latin-script folio")
    return truth


def stage(input_dir: Path, output_dir: Path) -> list[dict]:
    edition_path = input_dir / "titus-matra" / "matra002.htm"
    raw = edition_path.read_bytes()
    if sha256(raw).hexdigest() != EDITION_SHA256:
        raise ValueError("TITUS Matranga edition HTML differs from the pinned download")
    pages = read_pages(raw.decode("utf-8"))

    staged = []
    for label, (filename, expected) in SCANS.items():
        if label not in pages:
            raise ValueError(f"Missing folio {label} in TITUS edition")
        scan = input_dir / "pages" / filename
        image = scan.read_bytes()
        if sha256(image).hexdigest() != expected:
            raise ValueError(f"{label}: DigiVatLib JPEG differs from the pinned download")
        staged.append(ext.StagedPage(
            f"f{label}",
            image,
            folio_text(label, pages[label]),
            {"folio": label, "scan_filename": filename},
        ))

    return ext.stage_stratum(output_dir, staged, fields={
        "stratum": "N129",
        "source": "digivatlib-titus-matranga",
        "collection": "Luca Matranga, E Mbsuame e Krështerë (Dottrina Christiana), 1592, BAV Barb. lat. 3454",
        "track": "breadth",
        "language": "Albanian",
        "script": "Latn",
        "era": "1592",
        "document_date": "1592",
        "document_type": "manuscript catechism",
        "kind": "Old Albanian (Arbëreshë) autograph manuscript",
        "item_url": ITEM,
        "manifest_url": MANIFEST_URL,
        "reference_url": REFERENCE,
        "reference_archive_sha256": EDITION_SHA256,
        "licence": (
            "Images copyright Biblioteca Apostolica Vaticana (DigiVatLib). "
            "Text from Matteo Sciambra (1964) via TITUS (de Vaan 2004 / Gippert 2010). "
            "Evaluation only; images must not be redistributed."
        ),
        "licence_permits_images": False,
        "convention": (
            "Diplomatic manuscript transliteration (TITUS bual* layer, Albanian with interleaved "
            "original Italian lines) in original line order. Excludes Sciambra's interlinear "
            "modern Albanian pseudo-phonological reading (buto* layer), folio numbers, "
            "Vatican Library circular watermark and bottom copyright banner. "
            "TITUS spacing acute U+00B4 is converted to combining acute U+0301 and NFC-normalized."
        ),
        "contamination": (
            "Public Vatican scans and TITUS scholarly text with unknown opaque pretraining exposure. "
            "Exclude any reader known to have trained on Barb. lat. 3454 or Sciambra (1964)."
        ),
    }, image_checks={"min_side": 900, "portrait": True})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path, help="Staged titus-matra/ and pages/")
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    stage(args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
