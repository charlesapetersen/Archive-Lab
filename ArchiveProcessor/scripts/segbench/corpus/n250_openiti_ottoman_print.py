#!/usr/bin/env python3
"""Stage the pinned OpenITI/arabic_print_data pre-1928 Ottoman Turkish print draw (N250)."""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import unicodedata
from xml.etree import ElementTree as ET

from PIL import Image

import extension_manifest as ext

REPO = "https://github.com/OpenITI/arabic_print_data"
COMMIT_SHA = "0e7ded8820602afa74899d9893504aa70ba2f7e2"
RAW_BASE = f"https://raw.githubusercontent.com/OpenITI/arabic_print_data/{COMMIT_SHA}"
NS = {"a": "http://www.loc.gov/standards/alto/ns-v4#"}

CONVENTION = (
    "Transcribe the pre-1928 Ottoman Turkish Arabic-script printed text in original "
    "Perso-Arabic script following the OpenITI ALTO v4 line order (for Hayriye-i Nabi "
    "two-column verse, right hemistich before left hemistich per couplet). Follow the "
    "publisher's orthography and diacritics (harakat, hamza, shadda, Persian/Ottoman "
    "letters). Exclude modern HathiTrust/Google scan borders, digitization stamps, and "
    "watermarks. Normalize Unicode NFC, narrow no-break spaces (U+202F) and non-breaking "
    "spaces (U+00A0) to ASCII spaces, and collapse repeated whitespace. Decorative "
    "tatweel (U+0640) and zero-width non-joiner (U+200C) are preserved as transcribed "
    "in the ALTO XML."
)
CONTAMINATION = (
    "Public OpenITI/arabic_print_data (commit 0e7ded8820602afa74899d9893504aa70ba2f7e2, "
    "HathiTrust/Google public-domain scans). Exclude OpenITI printed Ottoman base model "
    "(Zenodo 7050342 / ottoman_best.mlmodel) and any model trained on OpenITI/arabic_print_data "
    "unless provenance establishes source disjointness."
)

WORKS = {
    "giridi": {
        "title": "Hülâsatü'l-İ'tibâr (Giridi Ahmed Resmi Efendi)",
        "bib_url": "https://hdl.handle.net/2027/uc1.a0001691237",
        "layout": "single-column prose",
        "date": "pre-1928 (HathiTrust uc1.a0001691237)",
        "credit": "University of California / HathiTrust (pd-google)",
    },
    "hayriye": {
        "title": "Hayriye-i Nabi (Kitabhane-i Ebuzziya)",
        "bib_url": "https://hdl.handle.net/2027/hvd.32044018697383",
        "layout": "two-column verse",
        "date": "1889 (Kitabhane-i Ebuzziya, HathiTrust hvd.32044018697383)",
        "credit": "Harvard University / HathiTrust (pd-us-google)",
    },
}

# (work, folder, stem, png_sha256, xml_sha256)
# Excludes mizan_al_haqq (severe ALTO mid-word fragmentation / empty lines),
# hayriye_18 (ASCII '1' typo for page ۲۰), and hayriye_24 (empty line + '6ا' typo).
DRAW = (
    ("giridi", "pagelayouts/ottoman_turkish_giridi_ahemt_res", "giridi.pdf_000021",
     "e974d5ed2b96ef4af36fcdb2d25e7fcc55d5c46f78fb34d6a99cec78af4141b0",
     "6c4c25c3d2d94bd9d4c0719d661e2fb5a2b950d2748724f527ac0b4add68979e"),
    ("giridi", "pagelayouts/ottoman_turkish_giridi_ahemt_res", "giridi.pdf_000028",
     "cfc2bf679277f7282fc466e3457c4ea1171ebd27c911e6d6833eeff61c4c71cb",
     "1ef9ecd4309147a824019ca7a3d64546393ad1c9eb118f63ba890390e0891394"),
    ("giridi", "pagelayouts/ottoman_turkish_giridi_ahemt_res", "giridi.pdf_000035",
     "d3058975a62a8c44fe38f4f51f5e2e205eccfe25404f6fb6b367b1800b98c899",
     "f5f079239d523b15999394832e1d95fb768664e4bd1efeeef0a72af64894ebc5"),
    ("giridi", "pagelayouts/ottoman_turkish_giridi_ahemt_res", "giridi.pdf_000075",
     "2dffd1c80e71647bbf48ff3582da3b59ffd683181463a50710e2d5d24dd8db35",
     "e616b85fbfdd87284dca03f3f4009ffeaef69bad029d715c7db33a704b7f66e5"),
    ("giridi", "pagelayouts/ottoman_turkish_giridi_ahemt_res", "giridi.pdf_000082",
     "e259bb3a41f6c63df0722294ba2ade3a00fa3a237f866bf2fdccd8a8a578c53e",
     "da6b763b382515d146833b7f7dbcf9920ec1ce45d52e216bc904ac6d3c1b033e"),
    ("giridi", "pagelayouts/ottoman_turkish_giridi_ahemt_res", "giridi.pdf_000089",
     "75ba70bd21bf170532a0bb6c8fabba26a9fc13a1fb1c898c4c4c5c1a9d61b9e6",
     "75413f80caa3ccd7d61ec7ff827bfb88e6c700e1e90fc39922bad5fa6f730d2c"),
    ("hayriye", "pagelayouts/hayriye_i_nabi", "6",
     "f4dd575221f054ff897d37bb7a977130ed1aa8b486f122e54bb70fe208b9359d",
     "973bd071a678a1da7e892cbcc7d97b37ddeb22d2d679d0a20483f7de37cf45ba"),
    ("hayriye", "pagelayouts/hayriye_i_nabi", "9",
     "e3cf7c18762f429ad33c0daaadde1a32b3c6ea830de09cbd6678f333bbd0a26d",
     "f0db886ccb6a5c2e5b2007bcde3cf798a88d6b87341045207e5153102ae5e410"),
    ("hayriye", "pagelayouts/hayriye_i_nabi", "12",
     "7a3e97a1c18bd75f6386388879b3d18d2e9ee9f28990d70a33f87d39a69b564d",
     "fd2c84e506b026089fcdd5db3b6b3b4cbeab728a6516c29f035b9d22f018b112"),
    ("hayriye", "pagelayouts/hayriye_i_nabi", "15",
     "349e08c42a3dd9d8677681f72a476f9a7bfda7ab8df394fa1723df3caaedd6b8",
     "77c791a1618913575e92501f0a7c66acb49ff2a882c53ec419878ff2c042115b"),
    ("hayriye", "pagelayouts/hayriye_i_nabi", "20",
     "0c8c6c78d28c306b4d26b554604333d65ddd7a2fb0be75277051756d321ccf55",
     "9c15d0364eec7fa8004c6b55baade435ee8993915f02f4cd1e70f48dc6b0e875"),
    ("hayriye", "pagelayouts/hayriye_i_nabi", "23",
     "a5f1a4dc3b42e56975593d3c4fbad75850064eca9276be1bebdf59da4b69d9e5",
     "5cd824f1478a61c70937e958f14a69399d4d421d5aab8346e35b8b68cda3b553"),
)


def pinned_bytes(path: Path, expected_sha256: str) -> bytes:
    data = path.read_bytes()
    actual = sha256(data).hexdigest()
    if actual != expected_sha256:
        raise ValueError(f"{path.name}: sha256 {actual} != pinned {expected_sha256}")
    return data


def extract_alto_lines(xml_bytes: bytes) -> list[str]:
    root = ET.fromstring(xml_bytes)
    lines: list[str] = []
    for tl in root.findall(".//a:TextLine", NS):
        raw = " ".join(el.attrib.get("CONTENT", "") for el in tl.findall("a:String", NS))
        norm = unicodedata.normalize("NFC", raw).replace("\u00a0", " ").replace("\u202f", " ")
        norm = " ".join(norm.split())
        if not norm:
            raise ValueError("Encountered empty ALTO TextLine")
        lines.append(norm)
    if not lines:
        raise ValueError("No TextLine elements extracted from ALTO XML")
    return lines


def stage(raw_dir: Path, out_dir: Path, stratum: str = "N250") -> None:
    pages: list[ext.StagedPage] = []
    for work, folder, stem, png_sha, xml_sha in DRAW:
        png_bytes = pinned_bytes(raw_dir / f"{work}_{stem}.png", png_sha)
        xml_bytes = pinned_bytes(raw_dir / f"{work}_{stem}.xml", xml_sha)
        with Image.open(BytesIO(png_bytes)) as im:
            im.load()
            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                bg = Image.new("RGB", im.size, (255, 255, 255))
                rgba = im.convert("RGBA")
                bg.paste(rgba, mask=rgba.split()[3])
                rgb = bg
            else:
                rgb = im.convert("RGB")
            buf = BytesIO()
            rgb.save(buf, format="JPEG", quality=95, optimize=True)
            jpeg_bytes = buf.getvalue()
        lines = extract_alto_lines(xml_bytes)
        truth = "\n".join(lines)
        clean_stem = stem.replace(".", "_")
        meta = WORKS[work]
        pages.append(
            ext.StagedPage(
                page_id=f"{work}_{clean_stem}",
                image=jpeg_bytes,
                truth=truth,
                fields={
                    "work_url": meta["bib_url"],
                    "item_url": f"{REPO}/blob/{COMMIT_SHA}/{folder}/{stem}.xml",
                    "image_url": f"{RAW_BASE}/{folder}/{stem}.png",
                    "image_source_sha256": png_sha,
                    "image_credit": meta["credit"],
                    "reference_url": f"{RAW_BASE}/{folder}/{stem}.xml",
                    "reference_file_sha256": xml_sha,
                    "reference_edition": f"OpenITI/arabic_print_data@{COMMIT_SHA}",
                    "witness_date": meta["date"],
                    "date_source": meta["bib_url"],
                    "work": work,
                    "title": meta["title"],
                    "layout": meta["layout"],
                },
            )
        )

    ext.stage_stratum(
        out_dir,
        pages,
        min_pages=10,
        fields={
            "stratum": stratum,
            "source": "openiti_arabic_print_data",
            "collection": "OpenITI arabic_print_data — Hülâsatü'l-İ'tibâr (Giridi) & Hayriye-i Nabi (Ebuzziya)",
            "kind": "pre-1928 Ottoman Turkish Arabic-script printed books (prose and two-column verse)",
            "language": "Ottoman Turkish",
            "era": "late nineteenth to early twentieth century (pre-1928)",
            "script": "Arab",
            "publication_country": "Ottoman Empire / Turkey",
            "licence": "CC BY-NC-SA 4.0 (OpenITI OCR GS) / Public Domain scans (HathiTrust pd-google)",
            "licence_permits_images": True,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--stratum", default="N250")
    args = parser.parse_args()
    stage(args.raw, args.out, args.stratum)


if __name__ == "__main__":
    main()
