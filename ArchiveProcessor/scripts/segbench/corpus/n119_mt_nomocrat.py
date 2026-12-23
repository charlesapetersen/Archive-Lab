#!/usr/bin/env python3
"""Stage and freeze 23 pure-Maltese OCR evaluation pages from NOMOCRAT (Zenodo 21891001).

Source:
  Marc Tanti, Alexandra Bonnici, Stefania Cristina (2026-08-11),
  "NOMOCRAT Maltese OCR data set", Zenodo record 21891001, MIT license.
  Pages drawn from public Maltese PDFs in dokumenti.mt (University of Malta).
  Created specifically for evaluation ("too small to be used for training").

Selection rule (fixed, deterministic, non-text):
  All 23 pages in `readingorder_data_no_tables.json` where every annotated box
  across `Text`, `Caption`, and `Footnote` has `language == "Maltese"` and
  cleaned NFC text length >= 400 characters, sorted by `page_fname`.
  Boxes are joined with blank lines in the fixed channel order
  `("Text", "Caption", "Footnote")`, preserving NOMOCRAT's annotated reading
  order within each channel.

Yields 23 high-resolution RGB JPEG pages (1166–1654 x 1654–2339 px) across 15
distinct Maltese documents (including `l-aċċent`, EU agency reports, essays,
interviews, and historical literary commentary) rich in Maltese diacritics
(`ċ`, `ġ`, `ħ`, `ż`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "N119"
SOURCE = "nomocrat-mt-zenodo-21891001"
RECORD_URL = "https://zenodo.org/records/21891001"
RO_FILE = "readingorder_data_no_tables.json"
RO_MD5 = "21a0447a17109f1b89b88e012a3bf01c"
PAGES_ZIP_MD5 = "38e61c18c135f728602718ef96f64b00"
CHANNEL_ORDER = ("Text", "Caption", "Footnote")
MIN_CHARS = 400

LICENCE = (
    "MIT License (NOMOCRAT Maltese OCR data set, Zenodo record 21891001, "
    "University of Malta, 2026-08-11; Marc Tanti, Alexandra Bonnici, Stefania Cristina). "
    "Source pages originate from public Maltese-language PDFs in dokumenti.mt."
)
CONVENTION = (
    "Single-page Maltese PDF render (modern Latin script with Maltese diacritics "
    "`ċ`, `ġ`, `ħ`, `ż`, and digraph `għ`). Transcribe all readable text blocks "
    "in natural reading order (main body text, then captions, then footnotes), "
    "separated by blank lines. Exclude tables (already omitted by NOMOCRAT's "
    "`readingorder_data_no_tables.json`). Preserve original spelling, punctuation, "
    "quotation marks, and historical cited forms verbatim (e.g. `Il Ħaỹa` in 1846 "
    "citation on 0060-043.jpg). NFC-normalized."
)
CONTAMINATION = (
    "Published 2026-08-11 (post-CHURRO-DS cbeaba69). Explicitly evaluation-only "
    "per the Zenodo record ('Size is too small to be used for training but can be "
    "used for evaluation'). Verified against pinned 107-shard CHURRO-DS audit "
    "(n119-mt-nomocrat-churro-audit.json). Tier 2 `external-human-unreviewed`: "
    "spot-checked visually on sample pages (minor case typo noted on 0057-060.jpg: "
    "`Ġorġ peresso` vs printed `Ġorġ Peresso`). Bench images stay outside the "
    "published repo (`publish_image: false`)."
)

# Pinned per-page JPEG SHA-256 hashes (23 pure-Maltese RO pages, sorted by page_fname).
PINNED_PAGE_SHA256: dict[str, str] = {
    "0005-012.jpg": "265f2fac49c463a52f070a7c4b044ff843b34de70bff994d24040822203b8c86",
    "0005-024.jpg": "75772c07279192958340f7393c335a0c43066f5255ce419111e3ee0111b158fe",
    "0005-043.jpg": "0a48622805860756824f001dda39cdc24b4854ce9909d5ea2fa9932e2edc0d39",
    "0005-051.jpg": "326953905b74541793b55d43f3e0edfdb96d300b354a5b828bbef73f1ecbc3ed",
    "0005-056.jpg": "ac120a1057e9888515b4a486bca40b94fa480e4381c733bebb0bbdcaa23ec38a",
    "0019-006.jpg": "86b43e20c82678d560b960d4739030c64d4bd2979030046c494f3e67c5003ac3",
    "0024-034.jpg": "1323f92ca75c15db7e6e6bb7d1cb490fca9ba9b369f3aab151649f97aaf551dd",
    "0033-035.jpg": "68e30ead7342a822b1c6568043099ac4acd8363d881ee3c3875d69a04ce1a426",
    "0034-067.jpg": "e9dbb0446649c348515ede81a63e4ecc83d235c45372eb861bacd2a7d7ca9d06",
    "0050-009.jpg": "4304e3917f31b474f01ec0e533383eab2b0f893f2047c4b3b3e9cd6736c7d4ee",
    "0051-014.jpg": "95d92845edac6c236e19c09a9ad5f60032649de4f024e0bb055b12dcca20409f",
    "0056-015.jpg": "900a326bb464d3e4a5aecef8b22065416717677438d0a5889a7da33cdbc7a777",
    "0056-035.jpg": "012ecc0d7dc8967ec30c7ceaab894fcadbdf826d0cccede6350190afe171b7d9",
    "0057-060.jpg": "cbce666b0a0f4c6a2d962bcdecc6380d8361bec37145b7d6f15f9404abba4738",
    "0058-036.jpg": "c40cee6243d9154ca60a609b49a226151da85c68611b41f3f60643f099e3b931",
    "0060-015.jpg": "d1f453f82eeb7c4e730ca07909d681db68edc7fcd7fc2a4c12421feeeab8d7f8",
    "0060-043.jpg": "3a19723aa6ffcf5be4d764d155fd739787ac1fd7f62ec162db068fc35d92aa86",
    "0066-066.jpg": "c7bf499572315d0e6575f3b901f8c0aeafdc92ec59d7552654e9bdee0396ef37",
    "0070-001.jpg": "3de60d609455cb9634ef0fd381c099ba2c7f1f942e4a11ada8e03e45f55f4278",
    "0073-031.jpg": "ba4d0dcb62088e0374c3567b2af2131c2889e5eadfee41d6b2ca373520a8d8db",
    "0078-005.jpg": "6eae80d7b5625725d14df227327f2ab47aac9fab150891e40c5302b063c4f3d6",
    "0080-002.jpg": "3a102ddb1ef48fe7c32f40f73167b951561db7da79e86ef3f595fcb466d6cfb7",
    "0085-011.jpg": "a76ae90a73625dbd7a00d9814787bb80bd7ab54c65ca6ad9d6d9d608aa6f3591",
}


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_page_text(item: dict) -> tuple[str | None, str]:
    """Return (cleaned_text, reason_if_excluded) for a NOMOCRAT RO entry."""
    channels = item.get("channels") or {}
    unexpected = set(channels.keys()) - set(CHANNEL_ORDER)
    if unexpected:
        return None, f"unexpected channels: {sorted(unexpected)}"
    langs: set[str] = set()
    parts: list[str] = []
    for ch in CHANNEL_ORDER:
        for box in channels.get(ch, []):
            langs.add(box.get("language", "?"))
            txt = (box.get("transcription") or "").strip()
            if txt:
                parts.append(unicodedata.normalize("NFC", txt))
    if langs != {"Maltese"}:
        return None, f"non-pure Maltese languages: {sorted(langs)}"
    joined = "\n\n".join(parts).strip()
    if len(joined) < MIN_CHARS:
        return None, f"too short ({len(joined)} chars < {MIN_CHARS})"
    return joined, ""


def select_rows(ro_data: list[dict]) -> list[tuple[dict, str]]:
    selected: list[tuple[dict, str]] = []
    for item in ro_data:
        text, _ = extract_page_text(item)
        if text is not None:
            selected.append((item, text))
    selected.sort(key=lambda pair: pair[0]["page"]["page_fname"])
    return selected


def stage(staging_dir: Path, out_dir: Path, *, pin_check: bool = True) -> list[dict]:
    ro_path = staging_dir / RO_FILE
    pages_zip = staging_dir / "pages.zip"
    pages_dir = staging_dir / "pages"
    if not ro_path.is_file():
        raise FileNotFoundError(f"Missing {ro_path}")
    actual_ro_md5 = md5_file(ro_path)
    if actual_ro_md5 != RO_MD5:
        raise ValueError(f"{RO_FILE} MD5 mismatch: {actual_ro_md5} != {RO_MD5}")
    if pages_zip.is_file():
        actual_zip_md5 = md5_file(pages_zip)
        if actual_zip_md5 != PAGES_ZIP_MD5:
            raise ValueError(f"pages.zip MD5 mismatch: {actual_zip_md5} != {PAGES_ZIP_MD5}")

    ro_bytes = ro_path.read_bytes()
    meta_sha = hashlib.sha256(ro_bytes).hexdigest()
    ro_json = json.loads(ro_bytes.decode("utf-8"))
    selected = select_rows(ro_json["data"])
    if not selected:
        raise ValueError("No eligible pure-Maltese pages selected")

    img_out = out_dir / "images"
    txt_out = out_dir / "truth"
    img_out.mkdir(parents=True, exist_ok=True)
    txt_out.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for item, text in selected:
        pg = item["page"]
        fname = pg["page_fname"]
        doc_id = pg["document_id"]
        page_num = pg["page_id"]
        page_id = f"nomocrat-{doc_id}-{page_num}"
        src_img = pages_dir / fname
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing page image: {src_img}")
        img_sha = corpus.sha256(src_img)
        if pin_check and PINNED_PAGE_SHA256:
            expected = PINNED_PAGE_SHA256.get(fname)
            if expected != img_sha:
                raise ValueError(f"SHA-256 mismatch for {fname}: {img_sha} != {expected}")
        with Image.open(src_img) as im:
            width, height = im.size
        dst_img = img_out / f"{page_id}.jpg"
        dst_txt = txt_out / f"{page_id}.txt"
        shutil.copy2(src_img, dst_img)
        dst_txt.write_text(text + "\n", encoding="utf-8")
        rows.append(
            dict(
                source=SOURCE,
                page_id=page_id,
                collection="NOMOCRAT Maltese OCR data set (Zenodo 21891001, dokumenti.mt)",
                stratum=STRATUM,
                track="breadth",
                language="Maltese",
                script="Latn",
                era="2010s–2020s (modern Maltese institutional and literary PDFs)",
                document_date="2012–2020",
                document_type="Printed PDF (modern Maltese reports, periodicals, and essays)",
                kind="Modern Maltese PDF (reports and periodicals)",
                publication_city="Valletta",
                publication_country="Malta",
                licence=LICENCE,
                licence_permits_images=True,
                publish_image=False,
                over_cap=False,
                item_url=f"{RECORD_URL}#file={fname}",
                image_url=f"{RECORD_URL}/files/pages.zip?download=1",
                reference_url=f"{RECORD_URL}/files/{RO_FILE}?download=1",
                source_page=f"{doc_id}-{page_num}",
                source_reference=f"NOMOCRAT Zenodo 21891001 readingorder_data_no_tables.json:{fname}",
                source_metadata_sha256=meta_sha,
                convention=CONVENTION,
                contamination=CONTAMINATION,
                width=width,
                height=height,
                image_sha256=img_sha,
                truth_sha256=corpus.sha256(dst_txt),
                truth_chars=len(text),
                truth_lines=text.count("\n") + 1,
                image=str(dst_img),
                truth=str(dst_txt),
            )
        )
    draw_path = out_dir / "draw.jsonl"
    corpus.write_jsonl(draw_path, rows)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--staging", type=Path, required=True, help="NOMOCRAT staging dir")
    ap.add_argument("--out", type=Path, required=True, help="Output staging dir for draw.jsonl")
    ap.add_argument("--no-pin-check", action="store_true", help="Skip pinned SHA-256 table check")
    args = ap.parse_args()
    rows = stage(args.staging, args.out, pin_check=not args.no_pin_check)
    print(f"Staged {len(rows)} pages -> {args.out / 'draw.jsonl'}")
    for r in rows:
        print(f"  {r['source_page']} -> {r['image_sha256']} ({r['truth_chars']} chars)")


if __name__ == "__main__":
    main()
