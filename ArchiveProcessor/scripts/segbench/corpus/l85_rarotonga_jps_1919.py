#!/usr/bin/env python3
"""Freeze L85: Te Ariki-tara-are, History and Traditions of Rarotonga (JPS 28, 1919).

Cook Islands Maori (Rarotongan) single-column historical print from the Journal of the
Polynesian Society, Vol. 28 (1919): Parts IV (pp. 69, 71, 75-77), VI (pp. 145-150),
and VII (pp. 198-207).

Staged inputs (~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/l22-rarotonga-jps-1919/):
  - journal-of-the-polynesian-society_1919_28.pdf (Internet Archive scan, 272 pp.)
  - jps_vol28_wid1072_p55-78_wayback.html (University of Auckland JPS HTML, Part IV)
  - jps_vol28_wid1084_wayback.html (University of Auckland JPS HTML, Part VI)
  - jps_vol28_wid1093_wayback.html (University of Auckland JPS HTML, Part VII)

Exact PDF page offsets verified against running headers:
  - Part IV  (pp. 55-78):   pdf_page = printed_page + 16
  - Part VI  (pp. 134-151): pdf_page = printed_page + 18
  - Part VII (pp. 187-208): pdf_page = printed_page + 22 (after 2 plates between 186 and 187)

Excluded from the 24 pure-Rarotongan pages:
  - p. 60: carries an English footnote marker (* Expressed in the Rarotonga dialect.)
  - pp. 70, 72: contain Family Tree diagram images

Convention: Body text only (prose, verse/chants, numbered genealogical lists); running
headers and page digits excluded to match the University of Auckland JPS HTML edition;
NFC-normalized UTF-8 preserving printed macrons, diaereses (ia/ïa), and glottal stops.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[4]
MANIFEST_PATH = REPO_ROOT / "ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl"
DEFAULT_STAGE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/l22-rarotonga-jps-1919"
DEFAULT_KEPT_DIR = Path.home() / "Models/archive-suite/bench-corpus/extension-v1/kept/L85"

SOURCE_ID = "jps-rarotonga-1919"
STRATUM_ID = "L85"
RENDER_DPI = 200

PARTS: list[tuple[str, str, int, list[int], int]] = [
    ("IV", "jps_vol28_wid1072_p55-78_wayback.html", 1072, [69, 71, 75, 76, 77], 16),
    ("VI", "jps_vol28_wid1084_wayback.html", 1084, [145, 146, 147, 148, 149, 150], 18),
    ("VII", "jps_vol28_wid1093_wayback.html", 1093, list(range(198, 208)), 22),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_part_pages(html_path: Path) -> dict[int, str]:
    """Split Auckland JPS HTML on <span class='pagebreak' id='nN'> markers."""
    raw = html_path.read_text(encoding="utf-8", errors="replace")
    parts = re.split(r'<span class="pagebreak" id="([^"]+)">.*?</span>', raw, flags=re.S)
    out: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pid = parts[i]
        m = re.fullmatch(r"n(\d+)", pid)
        if not m:
            continue
        pnum = int(m.group(1))
        frag = parts[i + 1]
        if i + 2 >= len(parts):
            frag = re.split(
                r'<!--\s*footer|<div id="footer|</body>|<table[^>]*class="[^"]*footer',
                frag,
                flags=re.I,
            )[0]
        soup = BeautifulSoup(frag, "html.parser")
        for bad in soup.select("script, style"):
            bad.decompose()

        chunks: list[str] = []

        def walk(node: object) -> None:
            if isinstance(node, NavigableString):
                chunks.append(str(node))
                return
            if not isinstance(node, Tag):
                return
            if node.name in ("p", "div", "h1", "h2", "h3", "h4", "h5", "li", "br", "tr"):
                chunks.append("\n")
            for ch in node.children:
                walk(ch)
            if node.name in ("p", "div", "h1", "h2", "h3", "h4", "h5", "li", "tr"):
                chunks.append("\n")

        walk(soup)
        txt = unicodedata.normalize("NFC", "".join(chunks))
        txt = txt.replace("\u00a0", " ")
        txt = re.sub(r"[ \t\r\f\v]+", " ", txt)
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        out[pnum] = "\n".join(lines)
    return out


def render_pdf_page(pdf_path: Path, pdf_page: int, out_png: Path, dpi: int = RENDER_DPI) -> tuple[int, int]:
    prefix = out_png.with_suffix("")
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-gray",
            "-r",
            str(dpi),
            "-singlefile",
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            str(pdf_path),
            str(prefix),
        ],
        check=True,
    )
    if not out_png.is_file():
        raise FileNotFoundError(f"Expected rendered PNG not created: {out_png}")
    with Image.open(out_png) as im:
        return im.size


def build(
    stage_dir: Path = DEFAULT_STAGE_DIR,
    kept_dir: Path = DEFAULT_KEPT_DIR,
    write_manifest: bool = True,
) -> dict:
    pdf_path = stage_dir / "journal-of-the-polynesian-society_1919_28.pdf"
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Missing PDF: {pdf_path}")

    kept_dir.mkdir(parents=True, exist_ok=True)
    pdf_sha = sha256_file(pdf_path)

    rows: list[dict] = []
    source_pairs: list[dict] = []
    img_hashes: set[str] = set()
    txt_hashes: set[str] = set()
    total_chars = 0

    for part_label, html_name, wid, pages, offset in PARTS:
        html_path = stage_dir / html_name
        if not html_path.is_file():
            raise FileNotFoundError(f"Missing HTML: {html_path}")
        html_sha = sha256_file(html_path)
        extracted = extract_part_pages(html_path)

        for pnum in pages:
            text = extracted.get(pnum, "")
            if not text:
                raise ValueError(f"Empty extracted text for Part {part_label} p.{pnum}")
            pdf_page = pnum + offset
            page_id = f"p{pnum:03d}"
            stem = f"{SOURCE_ID}__{page_id}"
            png_path = kept_dir / f"{stem}.png"
            txt_path = kept_dir / f"{stem}.txt"

            width, height = render_pdf_page(pdf_path, pdf_page, png_path, dpi=RENDER_DPI)
            txt_bytes = (text + "\n").encode("utf-8")
            txt_path.write_bytes(txt_bytes)

            png_sha = sha256_file(png_path)
            txt_sha = sha256_bytes(txt_bytes)

            if png_sha in img_hashes:
                raise ValueError(f"Duplicate image SHA-256 on {page_id}")
            if txt_sha in txt_hashes:
                raise ValueError(f"Duplicate text SHA-256 on {page_id}")
            img_hashes.add(png_sha)
            txt_hashes.add(txt_sha)
            total_chars += len(text)

            row = {
                "collection": (
                    "Te Ariki-tara-are, History and Traditions of Rarotonga, "
                    "Journal of the Polynesian Society, Vol. 28 (1919), Parts IV, VI & VII "
                    "(University of Auckland JPS digital archive via Wayback Machine; "
                    "Internet Archive scan journal-of-the-polynesian-society_1919_28)"
                ),
                "contamination": (
                    "1919 Journal of the Polynesian Society Cook Islands Maori (Rarotongan) "
                    "narrative, chant, and genealogical print; JPS HTML edition via Wayback "
                    "Machine paired with Internet Archive scan. Full pinned CHURRO-DS "
                    "cbeaba69 audit (107 shards, 99,491 records): 0 Rarotongan records, "
                    "0 metadata hits, 0/1,745 passage hits, 0/99,491 image-byte hits "
                    "(incl. PDF SHA-256), 0/210 intradraw (13 borderline), 0/49,140 heldout "
                    "perceptual (4 borderline), 0 manifest duplicates."
                ),
                "convention": (
                    "Body text only (prose, verse/chants, numbered genealogical lists); "
                    "running headers and page digits excluded to match the University of "
                    "Auckland JPS HTML edition; NFC-normalized UTF-8 preserving printed "
                    "macrons, diaereses, and glottal stops verbatim."
                ),
                "edition_url": f"https://www.jps.auckland.ac.nz/document/?wid={wid}",
                "era": "early 20th century (1919)",
                "height": height,
                "image_sha256": png_sha,
                "item_url": f"https://www.jps.auckland.ac.nz/document/?wid={wid}#n{pnum}",
                "kind": "print",
                "language": "Cook Islands Māori (Rarotongan)",
                "licence": (
                    "Public domain print (Journal of the Polynesian Society, 1919); "
                    "University of Auckland JPS digital edition; Internet Archive scan; "
                    "publish_image=false."
                ),
                "licence_permits_images": True,
                "page_id": page_id,
                "publish_image": False,
                "script": "Latn",
                "source": SOURCE_ID,
                "stratum": STRATUM_ID,
                "tier": 3,
                "truth_chars": len(text),
                "truth_sha256": txt_sha,
                "width": width,
            }
            rows.append(row)
            source_pairs.append(
                {
                    "page_id": page_id,
                    "part": part_label,
                    "wid": wid,
                    "printed_page": pnum,
                    "pdf_page": pdf_page,
                    "pdf_sha256": pdf_sha,
                    "html_file": html_name,
                    "html_sha256": html_sha,
                    "png_file": png_path.name,
                    "png_sha256": png_sha,
                    "txt_file": txt_path.name,
                    "txt_sha256": txt_sha,
                    "truth_chars": len(text),
                    "width": width,
                    "height": height,
                    "render_dpi": RENDER_DPI,
                }
            )

    pairs_path = kept_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in source_pairs),
        encoding="utf-8",
    )

    if write_manifest:
        existing = []
        if MANIFEST_PATH.is_file():
            for line in MANIFEST_PATH.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                if rec.get("stratum") == STRATUM_ID:
                    continue
                existing.append(rec)
        existing.extend(rows)
        MANIFEST_PATH.write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in existing),
            encoding="utf-8",
        )

    summary = {
        "stratum": STRATUM_ID,
        "source": SOURCE_ID,
        "pages": len(rows),
        "total_chars": total_chars,
        "pdf_sha256": pdf_sha,
        "kept_dir": str(kept_dir),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    write_m = "--no-manifest" not in sys.argv[1:]
    build(write_manifest=write_m)
