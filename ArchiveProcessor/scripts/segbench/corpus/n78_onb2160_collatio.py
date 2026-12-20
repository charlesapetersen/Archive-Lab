#!/usr/bin/env python3
"""Freeze 40 9th-century CE Latin Roman law pages of Wien ÖNB Cod. 2160 (Mosaicarum et Romanarum Legum Collatio)."""
from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path
import shutil
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image

import common as corpus
import extension_manifest as ext

STRATUM = "N78"
SOURCE = "onb-cod-2160-collatio"
ZENODO_RECORD = "7537204"
ZENODO_DOI = f"10.5281/zenodo.{ZENODO_RECORD}"
ZENODO_URL = f"https://zenodo.org/records/{ZENODO_RECORD}"
ONB_URL = "https://digital.onb.ac.at/RepViewer/viewer.faces?doc=DTL_6648517&order=1&view=SINGLE"
ARCHIVE_NAME = "Wien_ONB_Cod_2160_version2.zip"
ARCHIVE_MD5 = "a7b17cfb9dbba32bb955a44494a198df"
ARCHIVE_SHA256 = "7f8ea65842a4df88ebb4c63338e0005fa9163bab347781292f149398782f83bd"

# 40 consecutive full two-column text pages (0326-0365), excluding 0322 (3-line incipit),
# 0323-0325 (table of contents), and 0366 (12-line end stub).
PAGE_START = 326
PAGE_END = 365

LICENCE = (
    "Wien ÖNB Cod. 2160 f. 164-184 Ground Truth from HTR Winter School 2022 "
    "(Tim Geelhaar, Sara D'Amico, Lara Hofmann, Alessandro Gnasso, Justine Audebrand, "
    "Jeremy Stitts, Mary Sweeney, Grace Atwood; Zenodo doi:10.5281/zenodo.7537204): "
    "Creative Commons Attribution 4.0 International (CC BY 4.0). "
    "Digital images from Österreichische Nationalbibliothek, Cod. 2160 "
    f"({ONB_URL}; publish_image=false)."
)
CONVENTION = (
    "Diplomatic Latin transcription of 3rd-quarter 9th-century CE (c. 850–875 CE, North Italy / "
    "vicinity of Rome) Caroline minuscule from Wien, Österreichische Nationalbibliothek, Cod. 2160, "
    "ff. 164–184 (Mosaicarum et Romanarum Legum Collatio / Lex Dei, comparative Roman law compilation). "
    "Scribal errors are preserved uncorrected per dataset description. Preserves e-caudata 'ę' (U+0119), "
    "medial punctuation/hyphenation point '‧' (U+2027), line-end hyphen '¬' (U+00AC), and rare glyphs "
    "'°' (U+00B0) / '∴' (U+2234) verbatim. Extracted deterministically from Transkribus PAGE XML "
    "(version 2): two-column ReadingOrder left-to-right, top-to-bottom per column (verified 0 order "
    "mismatches across all 40 pages), per-line whitespace/tabs collapsed to single spaces, empty lines "
    "dropped, NFC-normalized (0 PUA code points, zero LLM edits). Selects 40 consecutive full text pages "
    "0326–0365 (excluding 0322 3-line incipit, 0323–0325 table of contents, and 0366 12-line end stub). "
    "Original JPG bytes copied verbatim without re-encoding."
)
CONTAMINATION = (
    "CHURRO-DS UPSTREAM DEPOSIT: Full pinned CHURRO-DS cbeaba69 audit (churro_audit_stream.py, 107 shards / "
    "99,491 rows, peak RSS 3214.5 MB) found 37/40 exact image SHA-256 hits (33 train-00058-of-00101, "
    "2 dev-00000-of-00003 [0336, 0364], 2 test-00000-of-00003 [0360, 0345]), 4/4 heldout dev/test perceptual "
    "matches (7 borderline), 44 metadata hits (41 wien/ONB_Cod_2160_Sammelhandschrift_rom_Recht-* + 3 unrelated "
    "2160 substring hits), 289 text_identifier_hits, 0/2,803 passage hits (48-char anchors, stride 20), "
    "0/780 intra-draw matches (44 borderline), and 0 manifest duplicates. Per Rule 6, this stratum uses the "
    "original upstream Zenodo 7537204 (Wien_ONB_Cod_2160_version2.zip) deposit only. EXCLUDE CHURRO-3B, any "
    "CHURRO-DS-trained model, and any HTR Winter School 2022 / Transkribus model trained on ÖNB Cod. 2160 "
    "from scoring on N78."
)


def _local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _parse_page_xml(xml_bytes: bytes, stem: str) -> dict:
    root = ET.fromstring(xml_bytes)
    pg = next(el for el in root.iter() if _local(el.tag) == "Page")
    page_w = int(pg.attrib.get("imageWidth", "0") or "0")
    page_h = int(pg.attrib.get("imageHeight", "0") or "0")

    ro = [
        el.attrib.get("regionRef", "")
        for el in root.iter()
        if _local(el.tag) == "RegionRefIndexed"
    ]
    trs = {
        el.attrib.get("id", ""): el
        for el in root.iter()
        if _local(el.tag) == "TextRegion"
    }
    ordered_ids = [rid for rid in ro if rid in trs]
    if len(ordered_ids) != len(trs):
        raise ValueError(f"{stem}: ReadingOrder ({ordered_ids}) does not cover all TextRegions ({list(trs)})")

    lines: list[str] = []
    for rid in ordered_ids:
        for tl in trs[rid]:
            if _local(tl.tag) != "TextLine":
                continue
            te = next((c for c in tl if _local(c.tag) == "TextEquiv"), None)
            if te is None:
                continue
            u = next((c for c in te if _local(c.tag) == "Unicode"), None)
            raw = u.text if u is not None and u.text is not None else ""
            txt = " ".join(raw.split())
            if txt:
                lines.append(unicodedata.normalize("NFC", txt))

    truth = "\n".join(lines)
    pua = sorted({f"U+{ord(c):04X}" for c in truth if unicodedata.category(c) == "Co"})
    return {
        "stem": stem,
        "xml_size": (page_w, page_h),
        "region_count": len(ordered_ids),
        "line_count": len(lines),
        "truth": truth,
        "pua": pua,
    }


def stage(archive_path: Path, out_dir: Path, *, keep: bool = False) -> list[dict]:
    actual_sha = corpus.sha256(archive_path)
    if actual_sha != ARCHIVE_SHA256:
        raise ValueError(f"Archive SHA-256 mismatch: got {actual_sha}, expected {ARCHIVE_SHA256}")
    print(f"Verified archive SHA-256: {actual_sha}")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = ext.kept_root() / STRATUM
    if keep:
        kept_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    with zipfile.ZipFile(archive_path) as zf:
        names = zf.namelist()
        xml_map = {
            Path(n).stem: n
            for n in names
            if "/page/" in n and n.endswith(".xml")
        }
        jpg_map = {
            Path(n).stem: n
            for n in names
            if n.lower().endswith(".jpg")
        }
        common_stems = sorted(set(xml_map) & set(jpg_map))
        selected_stems = [
            s for s in common_stems
            if PAGE_START <= int(s.rsplit("-", 1)[1]) <= PAGE_END
        ]
        if len(selected_stems) != 40:
            raise ValueError(f"Expected 40 selected pages ({PAGE_START}-{PAGE_END}), got {len(selected_stems)}")

        for idx, stem in enumerate(selected_stems, start=1):
            rec = _parse_page_xml(zf.read(xml_map[stem]), stem)
            if rec["pua"]:
                raise ValueError(f"{stem}: unexpected PUA chars {rec['pua']}")
            if rec["line_count"] < 20:
                raise ValueError(f"{stem}: too few lines ({rec['line_count']})")

            jpg_bytes = zf.read(jpg_map[stem])
            with Image.open(BytesIO(jpg_bytes)) as im:
                width, height = im.size
            if rec["xml_size"] != (width, height):
                raise ValueError(
                    f"{stem}: JPG size {width}x{height} != XML size {rec['xml_size'][0]}x{rec['xml_size'][1]}"
                )

            pnum = stem.rsplit("-", 1)[1]
            pid = f"onb2160-{pnum}"
            out_stem = pages_dir / f"{SOURCE}__{pid}"
            dst_img = out_stem.with_suffix(".jpg")
            dst_txt = out_stem.with_suffix(".txt")
            dst_img.write_bytes(jpg_bytes)
            dst_txt.write_bytes((rec["truth"] + "\n").encode("utf-8"))
            if keep:
                shutil.copy2(dst_img, kept_dir / dst_img.name)
                shutil.copy2(dst_txt, kept_dir / dst_txt.name)

            rows.append(
                {
                    "stratum": STRATUM,
                    "track": "breadth",
                    "source": SOURCE,
                    "page_id": pid,
                    "source_page": idx,
                    "source_filename": Path(jpg_map[stem]).name,
                    "source_xml": Path(xml_map[stem]).name,
                    "source_archive": ARCHIVE_NAME,
                    "source_archive_sha256": ARCHIVE_SHA256,
                    "collection": (
                        "Wien, Österreichische Nationalbibliothek, Cod. 2160, ff. 164–184 "
                        "(Mosaicarum et Romanarum Legum Collatio / Lex Dei; HTR Winter School 2022)"
                    ),
                    "language": "Latin",
                    "script": "Latn",
                    "era": "9th century CE (3rd quarter, c. 850–875 CE)",
                    "document_date": "c. 850–875 CE",
                    "publication_city": "Rome (vicinity, North Italy; held in Vienna)",
                    "publication_country": "Italy (held in Austria)",
                    "kind": "Non-scriptural Roman law treatise (Mosaicarum et Romanarum Legum Collatio)",
                    "item_url": ONB_URL,
                    "image_url": ZENODO_URL,
                    "reference_url": ZENODO_URL,
                    "source_doi": ZENODO_DOI,
                    "licence": LICENCE,
                    "licence_permits_images": True,
                    "publish_image": False,
                    "convention": CONVENTION,
                    "contamination": CONTAMINATION,
                    "width": width,
                    "height": height,
                    "region_count": rec["region_count"],
                    "truth_lines": rec["line_count"],
                    "truth_chars": len(rec["truth"]),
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
    parser.add_argument("--archive", type=Path, required=True, help="Path to Wien_ONB_Cod_2160_version2.zip")
    parser.add_argument("--out", type=Path, required=True, help="Output staging directory")
    parser.add_argument("--keep", action="store_true", help=f"Copy verified pairs to ext.kept_root()/{STRATUM}")
    args = parser.parse_args()
    stage(args.archive, args.out, keep=args.keep)


if __name__ == "__main__":
    main()
