#!/usr/bin/env python3
"""Deterministic extractor and manifest builder for ATMO Jarring Prov. 24 (staged for N120+).

Source: Annotated Turki Manuscripts from the Jarring Collection Online (ATMO),
Lund University Library manuscript Jarring Prov. 24 (composite volume: Dream book,
physician's profession, Nowruz treatise, Victory book / Buzurgmihr & Anushirvan;
Yarkand, 1347/1928-1929; transcribed by Gülnar Eziz and Ali Mömin; CC BY-SA 4.0).
Retrieved from the institutional Archive-It snapshot 20260916124811id_ because
uyghur.linguistics.indiana.edu now redirects there.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

TEI_NS = "http://www.tei-c.org/ns/1.0"
ATMO_NS = "http://uyghur.linguistics.indiana.edu/2015/ns/0.1"
NS = {"tei": TEI_NS, "atmo": ATMO_NS}

PINNED_XML_SHA256 = "5c9f46104ae87c07ea2a6ef5b711c6be252fcd296c97c361cd986f6d8876673b"
PINNED_INDEX_SHA256 = "28b87b1b32cf2db6701bde6911dcca43c7f998661f277eeea119b5aebdd1257b"

ARCHIVE_IT_PREFIX = "https://wayback.archive-it.org/219/20260916124811id_/"
TRANSCRIPT_ARCHIVE_URL = (
    f"{ARCHIVE_IT_PREFIX}https://uyghur.linguistics.indiana.edu/"
    "manuscripts/Jarring_Prov_24.transcript.xml"
)
ATMO_INDEX_ARCHIVE_URL = (
    f"{ARCHIVE_IT_PREFIX}https://uyghur.linguistics.indiana.edu/manuscripts/index.xhtml"
)

# Deterministic cap: first 30 strictly clean folio sides in manuscript order (2a..20a).
MAX_PAGES = 30
MIN_LINES = 10
MIN_CHARS = 400

# Ornamental four-dot diamond divider used as filler in the TEI edition.
ORNAMENTAL_RE = re.compile(r"[\u2058]+")
WS_RE = re.compile(r"\s+")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _extract_lit_text(lit_el: ET.Element) -> str:
    """Flatten an <atmo:lit> element, turning <tei:space/> into a space."""
    parts: list[str] = []
    if lit_el.text:
        parts.append(lit_el.text)
    for child in lit_el:
        local = child.tag.split("}", 1)[-1]
        if local == "space":
            parts.append(" ")
        else:
            parts.append("".join(child.itertext()))
        if child.tail:
            parts.append(child.tail)
    raw = "".join(parts)
    raw = ORNAMENTAL_RE.sub(" ", raw)
    raw = WS_RE.sub(" ", raw).strip()
    return unicodedata.normalize("NFC", raw)


def _zone_has_text(surface: ET.Element, zone_local: str) -> bool:
    zone = surface.find(f".//atmo:{zone_local}", NS)
    if zone is None:
        return False
    for lit in zone.findall(".//atmo:lit", NS):
        if _extract_lit_text(lit):
            return True
    return False


def _is_clean_surface(surface: ET.Element) -> bool:
    if surface.findall(".//tei:add", NS):
        return False
    if surface.findall(".//tei:del", NS):
        return False
    if surface.findall(".//tei:gap", NS):
        return False
    if surface.findall(".//tei:unclear", NS):
        return False
    if _zone_has_text(surface, "left") or _zone_has_text(surface, "right"):
        return False
    return True


def extract_eligible_surfaces(
    xml_path: Path,
    *,
    verify_sha: bool = True,
    max_pages: int = MAX_PAGES,
) -> list[dict]:
    """Parse Jarring_Prov_24.transcript.xml and return the first max_pages clean surfaces."""
    data = xml_path.read_bytes()
    actual_sha = sha256_bytes(data)
    if verify_sha and actual_sha != PINNED_XML_SHA256:
        raise ValueError(
            f"Unexpected XML SHA-256: {actual_sha} != {PINNED_XML_SHA256}"
        )

    root = ET.fromstring(data)
    out: list[dict] = []

    for surface in root.findall(".//tei:surface", NS):
        label = surface.attrib.get("n", "").strip()
        if not label:
            continue
        if not _is_clean_surface(surface):
            continue

        main = surface.find(".//atmo:main", NS)
        if main is None:
            continue

        lines: list[str] = []
        for ln in main.findall("tei:line", NS):
            lit = ln.find("atmo:lit", NS)
            if lit is None:
                continue
            cleaned = _extract_lit_text(lit)
            if cleaned:
                lines.append(cleaned)

        text = "\n".join(lines) + "\n"
        total_chars = sum(len(x) for x in lines)
        if len(lines) < MIN_LINES or total_chars < MIN_CHARS:
            continue

        fullpage_url = None
        for g in surface.findall("tei:graphic", NS):
            if g.attrib.get("rend") == "fullpage":
                fullpage_url = g.attrib.get("url")
                break
        if not fullpage_url:
            continue

        page_id = f"prov24_{label}"
        out.append(
            {
                "surface": label,
                "page_id": page_id,
                "orig_image_url": fullpage_url,
                "archive_image_url": f"{ARCHIVE_IT_PREFIX}{fullpage_url}",
                "image_filename": Path(fullpage_url).name,
                "lines": lines,
                "line_count": len(lines),
                "truth_text": text,
                "truth_chars": len(text.rstrip("\n")),
                "truth_sha256": sha256_bytes(text.encode("utf-8")),
            }
        )
        if max_pages and len(out) >= max_pages:
            break

    return out


def compute_draw_digest(rows: list[dict]) -> str:
    """Deterministic digest over sorted (page_id, image_sha256, truth_sha256)."""
    lines = [
        f"{r['page_id']}\t{r['image_sha256']}\t{r['truth_sha256']}"
        for r in sorted(rows, key=lambda x: x["page_id"])
    ]
    return sha256_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def stage_draw(
    xml_path: Path,
    images_dir: Path,
    out_dir: Path,
    *,
    stratum: str = "N120",
    verify_sha: bool = True,
    max_pages: int = MAX_PAGES,
) -> tuple[list[dict], str]:
    """Atomically stage paired .jpg/.txt files and return manifest rows + draw digest.

    Refuses an existing non-empty destination directory so a partial failure can
    never leave stale or mixed outputs in place.
    """
    if out_dir.exists() and any(out_dir.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty output directory: {out_dir}")

    surfaces = extract_eligible_surfaces(
        xml_path, verify_sha=verify_sha, max_pages=max_pages
    )
    prepared: list[tuple[dict, bytes, str]] = []
    for s in surfaces:
        src_img = images_dir / s["image_filename"]
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing image for {s['page_id']}: {src_img}")
        img_bytes = src_img.read_bytes()
        if img_bytes[:2] != b"\xff\xd8":
            raise ValueError(f"Invalid JPEG magic for {src_img}")
        img_sha = sha256_bytes(img_bytes)
        prepared.append((s, img_bytes, img_sha))

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    with tempfile.TemporaryDirectory(dir=out_dir.parent, prefix=f".{out_dir.name}.") as tmp_s:
        tmp_dir = Path(tmp_s)
        for s, img_bytes, img_sha in prepared:
            dst_img = tmp_dir / f"{s['page_id']}.jpg"
            dst_txt = tmp_dir / f"{s['page_id']}.txt"
            # Write the exact validated & hashed buffer (no TOCTOU reopen).
            dst_img.write_bytes(img_bytes)
            dst_txt.write_text(s["truth_text"], encoding="utf-8")

            rows.append(
                {
                    "collection": (
                        "ATMO — Annotated Turki Manuscripts from the Jarring Collection Online "
                        "(Lund University Library, Jarring Prov. 24)"
                    ),
                    "contamination": (
                        "Public CC BY-SA 4.0 scholarly TEI P5 edition (ATMO, archived at Archive-It "
                        "20260916124811id_). Excluded Prov. 2, 3, 4, and 5 due to likely specialist "
                        "training exposure in ocr-wp; Jarring Prov. 24 is outside that list. Distinct "
                        "manuscript from N118 (Jarring Prov. 9). Exclude any Chagatai/Turki HTR "
                        "specialist trained on ATMO/Jarring Prov. 24 unless shelfmark exclusion is verified."
                    ),
                    "convention": (
                        "One full-page manuscript folio side (ATMO fullpage Lanczos.800.65 JPEG, "
                        "~650x800 px) paired with the diplomatic Perso-Arabic (<atmo:lit>) lines "
                        "from <atmo:main> in publisher line order. <tei:space/> normalized to a "
                        "single ASCII space; ornamental U+2058 four-dot dividers removed; NFC normalized. "
                        "Folio/page numbers in <atmo:top> are outside the body target. "
                        "First 30 strictly clean surfaces (zero add/del/gap/unclear/margin, >=10 lines, >=400 chars)."
                    ),
                    "era": "1928–1929",
                    "image_sha256": img_sha,
                    "item_url": s["archive_image_url"],
                    "kind": "Handwritten prose miscellany on paper (Eastern Turki / late Chagatai)",
                    "language": "Eastern Turki (Chagatai)",
                    "licence": (
                        "CC BY-SA 4.0 (ATMO project text & web edition; credit ATMO and "
                        "Lund University Library Jarring Collection)"
                    ),
                    "licence_permits_images": False,
                    "over_cap": False,
                    "page_id": s["page_id"],
                    "publication_city": "Yarkand",
                    "publication_country": "China (Xinjiang)",
                    "publish_image": False,
                    "reference_archive_url": TRANSCRIPT_ARCHIVE_URL,
                    "reference_url": ATMO_INDEX_ARCHIVE_URL,
                    "script": "Arab",
                    "source": "atmo_jarring_prov24",
                    "stratum": stratum,
                    "truth_chars": s["truth_chars"],
                    "truth_sha256": s["truth_sha256"],
                    "work_url": ATMO_INDEX_ARCHIVE_URL,
                }
            )
        if out_dir.exists():
            out_dir.rmdir()
        os.replace(tmp_dir, out_dir)
        tmp_dir.mkdir(exist_ok=True)

    digest = compute_draw_digest(rows)
    return rows, digest


def _write_jsonl_exclusive(path: Path, rows: list[dict]) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing JSONL file: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", type=Path, required=True)
    ap.add_argument("--images", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manifest-out", type=Path)
    ap.add_argument(
        "--draw-out",
        type=Path,
        help="Write a private freeze-extension/keep-extension draw JSONL with image/truth paths.",
    )
    ap.add_argument("--stratum", default="N120")
    ap.add_argument("--max-pages", type=int, default=MAX_PAGES)
    args = ap.parse_args()

    if args.manifest_out and args.manifest_out.exists():
        raise FileExistsError(f"Refusing to overwrite existing manifest: {args.manifest_out}")
    if args.draw_out and args.draw_out.exists():
        raise FileExistsError(f"Refusing to overwrite existing draw JSONL: {args.draw_out}")

    rows, digest = stage_draw(
        args.xml,
        args.images,
        args.out,
        stratum=args.stratum,
        max_pages=args.max_pages,
    )
    if args.manifest_out:
        _write_jsonl_exclusive(args.manifest_out, rows)
    if args.draw_out:
        draw_rows = [
            {
                **r,
                "image": str((args.out / f"{r['page_id']}.jpg").resolve()),
                "truth": str((args.out / f"{r['page_id']}.txt").resolve()),
            }
            for r in rows
        ]
        _write_jsonl_exclusive(args.draw_out, draw_rows)

    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {len(rows)} pairs into {args.out} ({total_chars} chars)")
    print(f"draw_sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
