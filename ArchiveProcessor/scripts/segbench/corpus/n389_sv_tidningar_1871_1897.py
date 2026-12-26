#!/usr/bin/env python3
"""Deterministic extractor for N389: Språkbanken / KB Svenska tidningar 1871–1897.

Reads 12 visually inspected degraded historical Swedish broadsheet newspaper pages
(page 0002, 12 distinct secular titles, 1871–1897) from the CC-BY-4.0 Kubhist
reference release (DOI 10.23695/6kg4-8h62, double-keyed manual human GT):
  https://sprakbanken.se/nedladdningar/svenska-tidningar-1871-1906.tar.gz

Strips paired typographic tags (<b>, <i>, <fr>, <aq>, <big>, <small>, <sw>, <sub>,
<sup>, <init>, <sc>, <v>, <u>) while preserving diplomatic long-s (ſ), double-hyphen
(=), and NFC-normalized Swedish orthography. Writes staged pages/, source-pairs.jsonl,
manifest_rows.jsonl, and summary.json for ArchiveOCR-Index Cat 2
(tier4:degraded-microfilm).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata

from PIL import Image

Image.MAX_IMAGE_PIXELS = None

STRATUM = "N389"
SOURCE = "sprakbanken-svenska-tidningar-1871-1906"
ITEM_URL = "https://doi.org/10.23695/6kg4-8h62"
TAR_URL = "https://sprakbanken.se/nedladdningar/svenska-tidningar-1871-1906.tar.gz"
SOURCE_TAR_SHA256 = "fa4665d620a17b793503900702c702e942ef04eb6aa23771e4103aaab4fd1000"
DEFAULT_SRC_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/scratch/sprakbanken-svt-1871-1906"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/n389-sv-tidningar-1871-1897"
MAX_HEIGHT = 3000
JPEG_QUALITY = 88

# 12 distinct secular titles spanning 1871–1897 with visible bleed-through,
# foxing, yellowing, edge staining, and low-contrast newsprint degradation.
CHOSEN_PAGES = [
    ("STOCKHOLMS DAGBLAD 1871-03-31", "0002", "Stockholms Dagblad", "1871-03-31", "Stockholm"),
    ("KALMAR 1872-06-15", "0002", "Kalmar", "1872-06-15", "Kalmar"),
    ("KARLSHAMNS ALLEHANDA 1873-07-05", "0002", "Karlshamns Allehanda", "1873-07-05", "Karlshamn"),
    ("GOTLANDS TIDNING 1877-05-19", "0002", "Gotlands Tidning", "1877-05-19", "Visby"),
    ("NORRBOTTENSKURIREN 1878-09-13", "0002", "Norrbottenskuriren", "1878-09-13", "Luleå"),
    ("HALLANDSPOSTEN 1879-09-15", "0002", "Hallandsposten", "1879-09-15", "Halmstad"),
    ("SUNDSVALLS TIDNING 1883-09-13", "0002", "Sundsvalls Tidning", "1883-09-13", "Sundsvall"),
    ("FALUPOSTEN 1884-07-26", "0002", "Faluposten", "1884-07-26", "Falun"),
    ("SYDSVENSKA DAGBLADET 1887-02-15", "0002", "Sydsvenska Dagbladet", "1887-02-15", "Malmö"),
    ("HVAD NYTT 1889-06-14", "0002", "Hvad Nytt", "1889-06-14", "Gothenburg"),
    ("LUNDS WECKOBLAD 1892-09-10", "0002", "Lunds Weckoblad", "1892-09-10", "Lund"),
    ("STOCKHOLMSTIDNINGEN 1897-05-17", "0002", "Stockholms-Tidningen", "1897-05-17", "Stockholm"),
]

TAG_RE = re.compile(r"</?(?:b|i|fr|aq|big|small|sw|sub|sup|init|sc|v|u)>")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_seg(raw: str) -> str:
    txt = raw.lstrip("\ufeff")
    txt = TAG_RE.sub("", txt)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in txt.splitlines()]
    lines = [ln for ln in lines if ln]
    return unicodedata.normalize("NFC", "\n".join(lines))


def build_stage(src_dir: pathlib.Path, stage_dir: pathlib.Path) -> dict:
    img_root = src_dir / "images_jpg"
    txt_root = src_dir / "transcribed"
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs = []
    manifest_rows = []
    draw_hasher = hashlib.sha256()
    total_chars = 0
    total_lines = 0
    total_segments = 0

    for idx, (folder, pg, title, date_str, city) in enumerate(CHOSEN_PAGES, 1):
        page_id = f"{STRATUM}-p{idx:02d}"
        im_matches = sorted(p for p in (img_root / folder).iterdir() if f"_{pg}." in p.name.lower())
        if not im_matches:
            raise FileNotFoundError(f"Missing image for {folder} page {pg}")
        im_src = im_matches[0]
        txts = sorted((txt_root / folder).glob(f"*_{pg}_*.txt"))
        if not txts:
            raise FileNotFoundError(f"Missing transcripts for {folder} page {pg}")

        segs = [clean_seg(t.read_text(encoding="utf-8-sig", errors="replace")) for t in txts]
        segs = [s for s in segs if s]
        full_text = "\n\n".join(segs)
        # Assert no leaked tags remain
        leaked = re.findall(r"</?[a-zA-Z0-9]+/?>", full_text)
        if leaked:
            raise ValueError(f"Leaked markup in {page_id}: {leaked[:5]}")

        out_img_name = f"{SOURCE}__{page_id}.jpg"
        out_txt_name = f"{SOURCE}__{page_id}.txt"
        out_img = pages_dir / out_img_name
        out_txt = pages_dir / out_txt_name

        with Image.open(im_src) as im:
            orig_w, orig_h = im.size
            if orig_h > MAX_HEIGHT:
                nw = int(round(orig_w * MAX_HEIGHT / orig_h))
                im = im.resize((nw, MAX_HEIGHT), Image.Resampling.LANCZOS)
            im.convert("RGB").save(out_img, format="JPEG", quality=JPEG_QUALITY)
        out_txt.write_text(full_text, encoding="utf-8")

        with Image.open(out_img) as im:
            w, h = im.size
        img_sha = sha256_file(out_img)
        txt_sha = sha256_file(out_txt)
        orig_sha = sha256_file(im_src)
        n_chars = len(full_text)
        n_lines = len(full_text.splitlines())
        total_chars += n_chars
        total_lines += n_lines
        total_segments += len(segs)

        draw_hasher.update(f"{page_id}:{img_sha}:{txt_sha}\n".encode("utf-8"))

        source_pairs.append({
            "source": SOURCE,
            "page_id": page_id,
            "title": title,
            "date": date_str,
            "city": city,
            "source_folder": folder,
            "source_image": im_src.name,
            "source_image_sha256": orig_sha,
            "source_width": orig_w,
            "source_height": orig_h,
            "image_file": f"pages/{out_img_name}",
            "truth_file": f"pages/{out_txt_name}",
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": w,
            "height": h,
            "segments": len(segs),
            "chars": n_chars,
            "lines": n_lines,
        })

        manifest_rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "pdf_page": int(pg),
            "printed_page": str(int(pg)),
            "document_date": date_str,
            "era": f"1871-1897 ({title}, {date_str})",
            "era_bucket": "1800_1899",
            "document_type": "Degraded historical Swedish multi-column broadsheet newspaper (Fraktur/Antiqua mixed, bleed-through, yellowing, foxing, edge staining; ArchiveOCR-Index Cat 2)",
            "kind": f"Degraded 19th-century Swedish broadsheet newspaper ({title}, {date_str})",
            "language": "Swedish",
            "script": "Latn",
            "publication_city": "Stockholm; Kalmar; Karlshamn; Visby; Luleå; Halmstad; Sundsvall; Falun; Malmö; Gothenburg; Lund",
            "newspaper_city": city,
            "publication_country": "Sweden",
            "collection": "Språkbanken Text / National Library of Sweden (KB) Kubhist reference corpus",
            "data_source": (
                "Språkbanken / Kungliga biblioteket (KB), Svenska tidningar 1871–1906 "
                f"(DOI 10.23695/6kg4-8h62, CC-BY-4.0; tarball SHA-256 {SOURCE_TAR_SHA256}). "
                "Double-keyed manual human transcription by Zissor/transcription vendor. "
                "Extracted deterministically by n389_sv_tidningar_1871_1897.py."
            ),
            "convention": (
                "Double-keyed manual human transcription (Kubhist reference material). "
                "Paired typographic markup tags (<b>, <i>, <fr>, <aq>, <big>, <small>, <sw>, "
                "<sub>, <sup>, <init>, <sc>, <v>, <u>) stripped; UTF-8 BOM stripped; diplomatic "
                "Fraktur long-s (ſ) and double-hyphen (=) preserved verbatim; NFC-normalized. "
                "Page segments concatenated in numbered segment order separated by blank lines."
            ),
            "licence": "CC-BY-4.0 (Språkbanken Text / National Library of Sweden)",
            "licence_permits_images": True,
            "publish_image": False,
            "image_url": TAR_URL,
            "item_url": ITEM_URL,
            "reference_url": ITEM_URL,
            "source_filename": f"images_jpg/{folder}/{im_src.name}",
            "source_image_sha256": orig_sha,
            "source_tar_sha256": SOURCE_TAR_SHA256,
            "image_file": f"pages/{out_img_name}",
            "truth_file": f"pages/{out_txt_name}",
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": w,
            "height": h,
            "segments": len(segs),
            "chars": n_chars,
            "lines": n_lines,
        })

    draw_sha256 = draw_hasher.hexdigest()
    script_sha256 = sha256_file(pathlib.Path(__file__))
    summary = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(manifest_rows),
        "segments": total_segments,
        "chars": total_chars,
        "lines": total_lines,
        "draw_sha256": draw_sha256,
        "script_sha256": script_sha256,
        "source_tar_sha256": SOURCE_TAR_SHA256,
        "max_height": MAX_HEIGHT,
        "jpeg_quality": JPEG_QUALITY,
    }

    with (stage_dir / "source-pairs.jsonl").open("w", encoding="utf-8") as f:
        for r in source_pairs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (stage_dir / "manifest_rows.jsonl").open("w", encoding="utf-8") as f:
        for r in manifest_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (stage_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=pathlib.Path, default=DEFAULT_SRC_DIR)
    ap.add_argument("--stage", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    summary = build_stage(args.src, args.stage)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
