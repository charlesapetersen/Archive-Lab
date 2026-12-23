#!/usr/bin/env python3
"""Freeze L99: Tamuera Te Rei, Ko to Rarotonga are-korero teia no Iro-nui-ma-oata (JPS 25-26, 1916-1917).

Cook Islands Maori (Rarotongan) single-column historical print from the Journal of the
Polynesian Society:
  - Vol. 25 (1916), No. 4 (wid=1049): pp. 131, 133, 135, 137     (4 pp., pdf_page = printed_page + 16)
  - Vol. 26 (1917), No. 1 (wid=877):  pp. 1, 3, 5, 7, 9          (5 pp., pdf_page = printed_page + 16)
  - Vol. 26 (1917), No. 2 (wid=881):  pp. 45, 46, 47, 49, 51     (5 pp., pdf_page = printed_page + 16)

Excluded 9 even pages with minor right-edge clipping in the Internet Archive scans:
  - v25n4: pp. 132, 134, 136
  - v26n1: pp. 2, 4, 6, 8
  - v26n2: pp. 48, 50

Staged inputs (~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/oceania-rarotongan-jps-iro/):
  - journal-of-the-polynesian-society_1916_25.pdf (Internet Archive scan, 200 pp.)
  - journal-of-the-polynesian-society_1917_26.pdf (Internet Archive scan, 212 pp.)
  - jps_wid1049_wayback.html (University of Auckland JPS HTML, Vol. 25 No. 4)
  - jps_v26n1_iro_p1-18_wayback.html (University of Auckland JPS HTML, Vol. 26 No. 1)
  - jps_v26n2_iro_p45-65_wayback.html (University of Auckland JPS HTML, Vol. 26 No. 2)

Convention: Body text only (prose, verse/chants); running headers and page digits
excluded to match the University of Auckland JPS HTML edition; NFC-normalized UTF-8
preserving printed macrons, breves (normalizing JPS HTML encoding typo U+01D2 caron to
printed U+014F breve), diaereses, and glottal stops verbatim.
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
DEFAULT_STAGE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/oceania-rarotongan-jps-iro"
DEFAULT_KEPT_DIR = Path.home() / "Models/archive-suite/bench-corpus/extension-v1/kept/L99"

SOURCE_ID = "jps-rarotonga-iro-1916"
STRATUM_ID = "L99"
RENDER_DPI = 200

PARTS: list[tuple[str, str, str, int, list[int], int]] = [
    ("v25n4", "journal-of-the-polynesian-society_1916_25.pdf", "jps_wid1049_wayback.html", 1049, [131, 133, 135, 137], 16),
    ("v26n1", "journal-of-the-polynesian-society_1917_26.pdf", "jps_v26n1_iro_p1-18_wayback.html", 877, [1, 3, 5, 7, 9], 16),
    ("v26n2", "journal-of-the-polynesian-society_1917_26.pdf", "jps_v26n2_iro_p45-65_wayback.html", 881, [45, 46, 47, 49, 51], 16),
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
        # Auckland JPS HTML encoded printed breve o (U+014F) as caron o (U+01D2).
        txt = txt.replace("\u01d2", "\u014f")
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
    kept_dir.mkdir(parents=True, exist_ok=True)
    pdf_shas: dict[str, str] = {}

    rows: list[dict] = []
    source_pairs: list[dict] = []
    img_hashes: set[str] = set()
    txt_hashes: set[str] = set()
    total_chars = 0

    for part_label, pdf_name, html_name, wid, pages, offset in PARTS:
        pdf_path = stage_dir / pdf_name
        html_path = stage_dir / html_name
        if not pdf_path.is_file():
            raise FileNotFoundError(f"Missing PDF: {pdf_path}")
        if not html_path.is_file():
            raise FileNotFoundError(f"Missing HTML: {html_path}")
        if pdf_name not in pdf_shas:
            pdf_shas[pdf_name] = sha256_file(pdf_path)
        pdf_sha = pdf_shas[pdf_name]
        html_sha = sha256_file(html_path)
        extracted = extract_part_pages(html_path)
        vol_tag = "v25" if "1916" in pdf_name else "v26"

        for pnum in pages:
            text = extracted.get(pnum, "")
            if not text:
                raise ValueError(f"Empty extracted text for {part_label} p.{pnum}")
            pdf_page = pnum + offset
            page_id = f"{vol_tag}_p{pnum:03d}"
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
                    "Tamuera Te Rei (More-Taunga-o-te-Tini), Ko to Rarotonga are-korero teia "
                    "no Iro-nui-ma-oata, Journal of the Polynesian Society, Vol. 25 No. 4 (1916) "
                    "pp. 131, 133, 135, 137 and Vol. 26 Nos. 1-2 (1917) pp. 1, 3, 5, 7, 9, "
                    "45-47, 49, 51 (University of Auckland JPS digital archive via Wayback Machine; "
                    "Internet Archive scans journal-of-the-polynesian-society_1916_25 and _1917_26)"
                ),
                "contamination": (
                    "1916-1917 Journal of the Polynesian Society Cook Islands Maori (Rarotongan) "
                    "traditional narrative print; JPS HTML edition via Wayback Machine paired with "
                    "Internet Archive scans. Pinned CHURRO-DS cbeaba69 audit results recorded in "
                    "l99-rarotonga-iro-churro-audit.json."
                ),
                "convention": (
                    "Body text only (prose, verse/chants); running headers and page digits "
                    "excluded to match the University of Auckland JPS HTML edition; NFC-normalized "
                    "UTF-8 preserving printed macrons, breves (U+01D2->U+014F), diaereses, and "
                    "glottal stops verbatim."
                ),
                "edition_url": f"https://www.jps.auckland.ac.nz/document/?wid={wid}",
                "era": "early 20th century (1916-1917)",
                "height": height,
                "image_sha256": png_sha,
                "item_url": f"https://www.jps.auckland.ac.nz/document/?wid={wid}#n{pnum}",
                "kind": "print",
                "language": "Cook Islands Māori (Rarotongan)",
                "licence": (
                    "Public domain print (Journal of the Polynesian Society, 1916-1917); "
                    "University of Auckland JPS digital edition; Internet Archive scans; "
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
                    "pdf_file": pdf_name,
                    "pdf_sha256": pdf_sha,
                    "printed_page": pnum,
                    "pdf_page": pdf_page,
                    "html_file": html_name,
                    "html_sha256": html_sha,
                    "png_file": png_path.name,
                    "png_sha256": png_sha,
                    "txt_file": txt_path.name,
                    "txt_sha256": txt_sha,
                    "truth_chars": len(text),
                }
            )

    (kept_dir / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(sp, ensure_ascii=False) for sp in source_pairs) + "\n",
        encoding="utf-8",
    )

    if write_manifest:
        existing = [
            json.loads(line)
            for line in MANIFEST_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        existing = [r for r in existing if r.get("stratum") != STRATUM_ID]
        merged = existing + rows
        MANIFEST_PATH.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in merged) + "\n",
            encoding="utf-8",
        )

    return {
        "stratum": STRATUM_ID,
        "source": SOURCE_ID,
        "pages": len(rows),
        "total_chars": total_chars,
        "pdf_shas": pdf_shas,
        "kept_dir": str(kept_dir),
        "write_manifest": write_manifest,
    }


def main(argv: list[str]) -> int:
    write_manifest = "--no-manifest" not in argv
    result = build(write_manifest=write_manifest)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
