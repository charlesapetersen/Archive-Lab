#!/usr/bin/env python3
"""Freeze L80: Nga Korero Paramete: 1881-1885 (Maori two-column parliamentary print, NZETC BIM S24).

Source copy: Alexander Turnbull Library, New Zealand Pacific Collection, 328.9305 22
(indexed in Books in Maori S24). Keyboarded by Planman Technologies for NZETC (2008).
Deterministic extraction from the staged NZETC EPUB (NZPaV01NgaK.epub) OPF spine leaf
HTML files, splitting on <span class="pb" id="nN"> and <p class="pb" id="nN"> anchors,
paired 1-to-1 with lossless grayscale PNG conversions of NZPaV01NgaK008..011,013..048.gif.

Convention: Body text only; running headers/page numbers (L.C.], H.R.], page digits)
excluded to match the NZETC TEI; unambiguous end-of-line hyphens joined per NZETC
encoding statement; original 19th-century unmacronized Maori orthography preserved verbatim.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unicodedata
import zipfile
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[4]
MANIFEST_PATH = REPO_ROOT / "ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl"
DEFAULT_STAGE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/l14-nzetc-legal-maori"
DEFAULT_KEPT_DIR = Path.home() / "Models/archive-suite/bench-corpus/extension-v1/kept/L80"

SOURCE_ID = "nzetc-maori-ngakorero-1885"
STRATUM_ID = "L80"
KEEP_PAGES = [8, 9, 10, 11] + list(range(13, 49))  # 40 non-blank body pages (n12 is blank verso)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_epub_pages(epub_path: Path) -> dict[int, str]:
    """Extract NFC-normalized plain text per page anchor n<N> from OPF spine leaf HTMLs."""
    pages: dict[int, list[str]] = {}
    cur_p: int | None = None

    def walk(node: object) -> None:
        nonlocal cur_p
        if isinstance(node, NavigableString):
            if cur_p is not None:
                pages.setdefault(cur_p, []).append(str(node))
            return
        if not isinstance(node, Tag):
            return
        if node.name in ("script", "style"):
            return
        nid = node.get("id", "")
        if "pb" in (node.get("class") or []) and re.fullmatch(r"n\d+", str(nid)):
            cur_p = int(str(nid)[1:])
            pages.setdefault(cur_p, [])
            return
        if node.name in ("p", "div", "h1", "h2", "h3", "h4", "h5", "li", "br", "tr"):
            if cur_p is not None:
                pages.setdefault(cur_p, []).append("\n")
        for ch in node.children:
            walk(ch)
        if node.name in ("p", "div", "h1", "h2", "h3", "h4", "h5", "li", "tr"):
            if cur_p is not None:
                pages.setdefault(cur_p, []).append("\n")

    with zipfile.ZipFile(epub_path) as z:
        opf = z.read("content.opf").decode("utf-8", errors="replace")
        id_to_href: dict[str, str] = {}
        for m in re.finditer(r"<item\b([^>]+)>", opf):
            attrs = m.group(1)
            mi = re.search(r'id="([^"]+)"', attrs)
            mh = re.search(r'href="([^"]+)"', attrs)
            if mi and mh:
                id_to_href[mi.group(1)] = mh.group(1)
        spine = [
            id_to_href[sid]
            for sid in re.findall(r'<itemref\b[^>]*idref="([^"]+)"', opf)
            if sid in id_to_href
        ]
        b_files = [
            h for h in spine if ("body1-d1" in h or "body1-d2" in h) and h.endswith(".html")
        ]
        bases = {h.replace(".html", "") for h in b_files}
        leaves = [
            h for h in b_files if not any(b.startswith(h.replace(".html", "") + "-") for b in bases)
        ]

        for lf in leaves:
            html = z.read(lf).decode("utf-8", errors="replace")
            soup = BeautifulSoup(html, "html.parser")
            sec = soup.find("div", id="tei-section")
            if sec is None:
                continue
            for bad in sec.select("div.pb, div.header, div.footer, div.nav, div.navigation"):
                bad.decompose()
            walk(sec)

    out: dict[int, str] = {}
    for k, chunks in pages.items():
        txt = unicodedata.normalize("NFC", "".join(chunks))
        txt = re.sub(r"[ \t\r\f\v]+", " ", txt)
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        out[k] = "\n".join(lines)
    return out


def build(stage_dir: Path = DEFAULT_STAGE_DIR, kept_dir: Path = DEFAULT_KEPT_DIR, write_manifest: bool = True) -> dict:
    epub_path = stage_dir / "NZPaV01NgaK.epub"
    scans_dir = stage_dir / "scans"
    if not epub_path.is_file():
        raise FileNotFoundError(f"Missing EPUB: {epub_path}")
    if not scans_dir.is_dir():
        raise FileNotFoundError(f"Missing scans dir: {scans_dir}")

    kept_dir.mkdir(parents=True, exist_ok=True)
    epub_sha = sha256_file(epub_path)
    pages = extract_epub_pages(epub_path)

    rows: list[dict] = []
    source_pairs: list[dict] = []
    img_hashes: set[str] = set()
    txt_hashes: set[str] = set()
    total_chars = 0

    for n in KEEP_PAGES:
        gif_path = scans_dir / f"NZPaV01NgaK{n:03d}.gif"
        if not gif_path.is_file():
            raise FileNotFoundError(f"Missing scan: {gif_path}")
        text = pages.get(n, "")
        if not text:
            raise ValueError(f"Empty extracted text for page n{n}")

        stem = f"{SOURCE_ID}__n{n:03d}"
        png_path = kept_dir / f"{stem}.png"
        txt_path = kept_dir / f"{stem}.txt"

        with Image.open(gif_path) as im:
            gray = im.convert("L")
            width, height = gray.size
            gray.save(png_path, format="PNG")

        txt_bytes = (text + "\n").encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        gif_sha = sha256_file(gif_path)
        png_sha = sha256_file(png_path)
        txt_sha = sha256_bytes(txt_bytes)

        if png_sha in img_hashes:
            raise ValueError(f"Duplicate image SHA-256 on page n{n}")
        if txt_sha in txt_hashes:
            raise ValueError(f"Duplicate text SHA-256 on page n{n}")
        img_hashes.add(png_sha)
        txt_hashes.add(txt_sha)
        total_chars += len(text)

        row = {
            "collection": "New Zealand Parliament, Legislative Council & House of Representatives — Nga Korero Paramete: 1881-1885 (Poneke, 1885; Alexander Turnbull Library 328.9305 22; Books in Maori S24; NZETC 2008)",
            "contamination": "19th-century Maori-language parliamentary debates printed in Poneke (Wellington), 1885; digitized by Planman Technologies for NZETC (2008). Not in Wikisource or standard OCR training benchmarks. Pending pinned CHURRO-DS cbeaba69 overlap audit.",
            "convention": "Body text only; running headers/page numbers (L.C.], H.R.], page digits) excluded to match the NZETC TEI; unambiguous end-of-line hyphens joined per NZETC encoding statement; original 19th-century unmacronized Maori orthography preserved verbatim; NFC-normalized UTF-8.",
            "edition_url": "https://nzetc.victoria.ac.nz/tm/scholarly/tei-NZPaV01NgaK.html",
            "era": "19th century (1881–1885)",
            "height": height,
            "image_sha256": png_sha,
            "item_url": f"https://nzetc.victoria.ac.nz/tm/scholarly/tei-NZPaV01NgaK.html#n{n}",
            "kind": "print",
            "language": "Māori",
            "licence": "Public domain print (New Zealand Parliament, 1885); NZETC electronic edition (Victoria University of Wellington, 2008, CC BY-SA 3.0 NZ / NZETC Conditions of use); publish_image=false.",
            "licence_permits_images": True,
            "page_id": f"n{n:03d}",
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
                "page_id": f"n{n:03d}",
                "anchor": f"n{n}",
                "source_gif": str(gif_path.name),
                "source_gif_sha256": gif_sha,
                "png_file": png_path.name,
                "png_sha256": png_sha,
                "txt_file": txt_path.name,
                "txt_sha256": txt_sha,
                "truth_chars": len(text),
                "width": width,
                "height": height,
                "epub_sha256": epub_sha,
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
        "epub_sha256": epub_sha,
        "kept_dir": str(kept_dir),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    write_m = "--no-manifest" not in sys.argv[1:]
    build(write_manifest=write_m)
