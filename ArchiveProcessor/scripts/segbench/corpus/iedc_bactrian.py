#!/usr/bin/env python3
"""Stage the pinned Invisible East edition and folio photos of the Bactrian Documents."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import unicodedata
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from PIL import Image

import extension_manifest as ext

SITE = "https://www.invisible-east.org"
CATALOGUE = "https://www.invisible-east.org/corpus/?filter_fk_primary_language=2"
CONVENTION = (
    "Use the published Bactrian Greek-script scholarly reading in folio row order from the "
    "Invisible East Digital Corpus (Gold editions by Nicholas Sims-Williams). Strip combining "
    "dot below (U+0323, Leiden uncertainty dot), flattened single ASCII lowercase footnote "
    "callout letters (a-z), and Leiden bracket delimiters ([]()<> {}) while preserving the "
    "published Bactrian word division, line breaks, Greek letters including sho (ϸ), koppa (ϙ), "
    "and stigma (ϛ), numeral primes (ʹ), and combining overlines (̅). Normalize nonbreaking "
    "spaces and NFC. Exclude impressions on attached clay seals from the reference."
)
# IEDC ID, target folio title, shelfmark, collection, image path, HTML SHA-256, JPEG SHA-256.
# Excludes IEDC 13 (Latin 'o' homoglyph for Greek omicron), IEDC 20 (14/27 bracketed lines),
# and IEDC 2 (photographed upside down, 180 deg, despite EXIF orientation=1).
DRAW = (
    (1, "1r (open)", "Sims-Williams O", "Private Collection, Virginia",
     "/media/corpus/text_folios__medium/IE0503_O_OPEN__lte1920px.jpg",
     "350ed5542e8d75d1c1f96acdfee373be46cf89351d4066874c98b326b77ba2d7",
     "730fdfd733ec4f007a9129bc160f8005ccea30b4d5d981f6abdf98fce418a32d"),
    (3, "1r (open)", "DOC 112", "Khalili Collection",
     "/media/corpus/text_folios__medium/IE0525_XOPEN__lte1920px.jpg",
     "e3f2f6ff2fa237ef426704cf4f1375b319c2fe82e09ff51bb43ad771ba6e07fb",
     "480b868097b1c9bdbd95175774f6b1e7993a26dacb28815d36b80f2488e1fbff"),
    (4, "1r (open)", "DOC 116", "Khalili Collection",
     "/media/corpus/text_folios__medium/IE0524_W_OPEN__lte1920px.jpg",
     "cf354fb1f94d9027989aa427cec2d9f41398858cc49ba0fdfc7558607bfd506a",
     "0f34eedf1fd46346fef6e9ff77e38069196296ed1e56868f60f00c6fd3361432"),
    (5, "1r", "DOC 117", "Khalili Collection",
     "/media/corpus/text_folios__medium/IE0526_Y__lte1920px.jpg",
     "6569e2e6656ef0688cccf6b853478dd9190b94d00a056b707b3609920aa282cb",
     "37ac3b3ffcf67ce7576729398673991c522425830c53490bec183e52bc3e9b0e"),
    (7, "1r", "MS 4581", "Schøyen Collection",
     "/media/corpus/text_folios__medium/IE0510_S__lte1920px.jpg",
     "fe4e686e2690d64faa25703f7cb88b8411bbe5add3514f3f379fa7d4fdb872be",
     "e8d8bd876de408f6294cf156a5faad031c2388ecf779c730e2fbccb94a5d50a3"),
    (9, "1r", "MS 4580", "Schøyen Collection",
     "/media/corpus/text_folios__medium/IE0521_Uu__lte1920px.jpg",
     "690c47c6b53f0a48b4d98d62db08cb41152b0761bb2bbb84e7c154a482cffd2b",
     "d2bb44b62c3cf931aa7791f285832a4944ad11b13f78b50f429ca1b845a15b87"),
    (18, "1r (open)", "DOC 55", "Khalili Collection",
     "/media/corpus/text_folios__medium/IE0523_V_OPEN__lte1920px.jpg",
     "48602177057e040a88fbe2a023313299482390e7d0493aaf98f49c22ca53c9b9",
     "c5ad1a08ddad083c022e38a77e6856415f3d83df1cdca5caef5d7e86ae4e21be"),
    (19, "1r", "DOC 115", "Khalili Collection",
     "/media/corpus/text_folios__medium/IE0517_ag__lte1920px.jpg",
     "d8a366af1ce7b48081344214a01084b7d0b81634d05de83ff8b9f3e0ce7fea9f",
     "06151138f74967bcab7cce1b907d62a30e0436ce83eb663f78f53d9eb8e836c1"),
    (21, "1r (open)", "DOC 8", "Khalili Collection",
     "/media/corpus/text_folios__medium/IE0501_N_OPEN_WBiPuVy__lte1920px.jpg",
     "0a4078ddab56ce695140fd64becb96d86429e99284716558a0d3a7426e24d1ed",
     "e60948b3ee81783278ef3b9c689d166c8e68fa6aa585de7f4f651a805f114bfb"),
    (22, "1r", "Sims-Williams R", "Sam Fogg Rare Books",
     "/media/corpus/text_folios__medium/IE0507_R__lte1920px.jpg",
     "34478252a81c12612b52ffe8d71b819b7eb32fc66ec532964fcbf54840722891",
     "f26d06ebb032b9084b2567901a2a702b7bf0ff4d3e249643cdb55d5785f2a26f"),
    (24, "1r (open)", "DOC 5", "Khalili Collection",
     "/media/corpus/text_folios__medium/IE0520_U_OPEN__lte1920px.jpg",
     "51a3a12b79ebe434b000b0d7aee43583edb760bdca8c7e579c0a7d05ab168a7b",
     "576c4beaa68e14e4ebb36d79245df4938ec5249b0b2eeb63f06ef92f82f5efb9"),
)


def pinned_bytes(path: Path, digest: str) -> bytes:
    contents = path.read_bytes()
    if sha256(contents).hexdigest() != digest:
        raise ValueError(f"{path.name}: bytes differ from the pinned source")
    return contents


def normalize_bactrian_line(raw: str) -> str:
    s = unicodedata.normalize("NFD", raw)
    s = s.replace("\u0323", "")  # Leiden sublinear uncertainty dot
    s = re.sub(r"[a-z]", "", s)  # flattened footnote callout letters
    s = re.sub(r"[\[\]\(\)<>{}]", "", s)  # Leiden bracket delimiters
    s = unicodedata.normalize("NFC", s)
    s = " ".join(s.replace("\u00a0", " ").split())
    if not s:
        raise ValueError(f"Empty Bactrian line after normalization: {raw!r}")
    if re.search(r"[A-Za-z\[\]\(\)<>{}]", s):
        raise ValueError(f"Residual ASCII or Leiden bracket in line: {s!r}")
    return s


def extract_folio(
    html: bytes,
    record: int,
    folio_title: str,
    shelfmark: str,
    collection: str,
    expected_src: str,
) -> tuple[str, str, str]:
    soup = BeautifulSoup(html, "html.parser")
    fields = {}
    for field in soup.select(".corpus-text-detail-content-details-datagroup-dataitem"):
        label = field.find("label")
        if label:
            key = label.get_text(" ", strip=True)
            fields[key] = field.get_text(" ", strip=True).removeprefix(key).strip()
    if (
        fields.get("IEDC ID") != str(record)
        or fields.get("Shelfmark/Title") != shelfmark
        or fields.get("Collection") != collection
        or fields.get("Primary Language") != "Bactrian (Greek-based script)"
        or fields.get("Writing Support") != "leather"
        or not fields.get("Classification", "").startswith("Gold")
    ):
        raise ValueError(f"IEDC {record}: unexpected edition or artifact identity: {fields}")

    date_row = soup.find(string=re.compile(r"^The Gregorian calendar:"))
    date_str = str(date_row).removeprefix("The Gregorian calendar:").strip() if date_row else ""
    if not date_str:
        raise ValueError(f"IEDC {record}: missing Gregorian date string")

    target_folio = None
    for fol in soup.select("#corpus-text-detail-content-folios-list [data-folio]"):
        title_el = fol.select_one(".corpus-text-detail-content-folios-list-folio-info-title")
        if title_el and title_el.get_text(strip=True) == folio_title:
            target_folio = fol
            break
    if target_folio is None:
        raise ValueError(f"IEDC {record}: folio {folio_title!r} not found")
    folio_id = target_folio["data-folio"]
    images = soup.select(f"#corpus-text-detail-images-image-{folio_id} img[data-src]")
    if len(images) != 1 or images[0]["data-src"] != expected_src:
        raise ValueError(f"IEDC {record}: unexpected image src for folio {folio_title!r}")

    rows = soup.select(
        f'#corpus-text-detail-content-transcription [data-folio="{folio_id}"] '
        '.folio-lines-line[data-trans="transcription"]'
    )
    lines = []
    for row in rows:
        spans = row.find_all(recursive=False)
        text_span = spans[1] if len(spans) >= 2 else row
        lines.append(normalize_bactrian_line(text_span.get_text(" ", strip=True)))
    if not lines:
        raise ValueError(f"IEDC {record}: missing original-script lines on {folio_title!r}")
    return urljoin(SITE, expected_src), date_str, "\n".join(lines)


def stage(sources: Path, out: Path, stratum: str) -> None:
    pages = []
    for record, folio_title, shelfmark, collection, img_src, html_digest, photo_digest in DRAW:
        url = f"{SITE}/corpus/{record}/"
        html_path = sources / "html" / f"{record}.html"
        photo_path = sources / "images" / f"iedc_{record}.jpg"
        html = pinned_bytes(html_path, html_digest)
        photo = pinned_bytes(photo_path, photo_digest)
        with Image.open(BytesIO(photo)) as image:
            if image.format != "JPEG" or image.getexif().get(274, 1) != 1:
                raise ValueError(f"IEDC {record}: expected an upright JPEG")
            image.load()
        image_url, date_str, truth = extract_folio(
            html, record, folio_title, shelfmark, collection, img_src
        )
        slug = re.sub(r"[^a-z0-9]+", "_", shelfmark.lower()).strip("_")
        pages.append(ext.StagedPage(
            page_id=f"iedc_{record:02d}_{slug}",
            image=photo,
            truth=truth,
            fields={
                "work_url": url,
                "item_url": url,
                "image_url": image_url,
                "image_source_sha256": photo_digest,
                "image_credit": collection,
                "reference_url": url,
                "reference_file_sha256": html_digest,
                "reference_edition": CATALOGUE,
                "witness_date": date_str,
                "date_source": url,
                "folio": folio_title,
            },
        ))
    ext.stage_stratum(out, pages, min_pages=10, fields={
        "stratum": stratum,
        "source": "iedc_bactrian",
        "collection": "Invisible East Digital Corpus — Bactrian Documents from Northern Afghanistan (Khalili, Schøyen, Sam Fogg, Private Collections)",
        "kind": "Bactrian legal and administrative leather manuscripts",
        "language": "Bactrian",
        "era": "seventh to eighth century CE (629–772 CE)",
        "script": "Grek",
        "publication_country": "Afghanistan",
        "licence": (
            "Scholarly editions by Nicholas Sims-Williams (Bactrian Documents from Northern "
            "Afghanistan, CII). Holding collections (Khalili, Schøyen, Sam Fogg, Private) retain "
            "rights in the photographs. Private scholarly benchmark copies only."
        ),
        "licence_permits_images": False,
        "over_cap": False,
        "convention": CONVENTION,
        "contamination": (
            "Published specialist edition and online catalogue (IEDC). Not identified in "
            "CHURRO-DS; training exposure for models with undisclosed corpora is unknown."
        ),
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.sources, args.out, args.stratum)


if __name__ == "__main__":
    main()
