#!/usr/bin/env python3
"""Deterministic extractor and manifest builder for N267 (ATMO Jarring Prov. 351).

Source: Annotated Turki Manuscripts from the Jarring Collection Online (ATMO),
Lund University Library manuscript Jarring Prov. 351 ("Handbook of Medicine",
coarse Khotan paper, early 20th c. / receipt dated 1331/1912-13, acquired in
Kashghar in 1929; transcribed by Gülnar Eziz and Akbar Amat; CC BY-SA 4.0).
Retrieved from the institutional Archive-It snapshot 20260916124811id_ because
uyghur.linguistics.indiana.edu now redirects there.

Note: Unlike Jarring Prov. 24 (where n= sits on <tei:surface> and <atmo:lit>
sits directly under <tei:line>), Prov. 351 places the folio label n= on
<tei:graphic> and nests <atmo:lit> inside <atmo:phr> under <tei:line>. That
schema difference caused the 2026-12-22 screen to mis-count Prov. 351 as 0/116
clean. Under the same strict cleanliness gates on the medical handbook body
(ff. 3a-44b, excluding front/back matter and ff. 45b-47a amulets), 58 folio
sides pass cleanly with zero Latin leaks and zero U+FFFD.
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

PINNED_XML_SHA256 = "3512c320c1872e4155b54a63eeff7d91cfbcb83e4643b5eb97ce1621d8a0a883"

ARCHIVE_IT_PREFIX = "https://wayback.archive-it.org/219/20260916124811id_/"
TRANSCRIPT_ARCHIVE_URL = (
    f"{ARCHIVE_IT_PREFIX}https://uyghur.linguistics.indiana.edu/"
    "manuscripts/Jarring_Prov_351.transcript.xml"
)
ATMO_INDEX_ARCHIVE_URL = (
    f"{ARCHIVE_IT_PREFIX}https://uyghur.linguistics.indiana.edu/manuscripts/index.xhtml"
)

SOURCE = "atmo_jarring_prov351"
DEFAULT_STRATUM = "N267"

# Deterministic cap: all 19 strictly clean medical-section folio sides
# archived as valid JPEGs in Archive-It 20260916124811id_ (ff. 3a-18b;
# f. 19a onward return 470-byte text/html placeholders in that snapshot).
MAX_PAGES = 19
MIN_LINES = 10
MIN_CHARS = 400
MIN_FOLIO = 3
MAX_FOLIO = 18

# Strip ornamental U+2058 four-dot dividers and invisible zero-width/BOM format chars.
STRIP_RE = re.compile(r"[\u2058\u200b\u200c\u200d\ufeff]+")
WS_RE = re.compile(r"\s+")
FOLIO_RE = re.compile(r"^(\d+)([ab])$")
LATIN_RE = re.compile(r"[A-Za-z]")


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
    raw = STRIP_RE.sub("", raw)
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


def _fullpage_graphic(surface: ET.Element) -> tuple[str | None, str | None]:
    """Return (folio_label, fullpage_url) from non-thumbnail <tei:graphic>."""
    for g in surface.findall(".//tei:graphic", NS):
        if g.attrib.get("rend") == "thumbnail":
            continue
        url = (g.attrib.get("url") or "").strip()
        label = (g.attrib.get("n") or "").strip()
        if url and label:
            return label, url
    return None, None


def extract_eligible_surfaces(
    xml_path: Path,
    *,
    verify_sha: bool = True,
    max_pages: int = MAX_PAGES,
) -> list[dict]:
    """Parse Jarring_Prov_351.transcript.xml and return the first max_pages clean surfaces."""
    data = xml_path.read_bytes()
    actual_sha = sha256_bytes(data)
    if verify_sha and actual_sha != PINNED_XML_SHA256:
        raise ValueError(
            f"Unexpected XML SHA-256: {actual_sha} != {PINNED_XML_SHA256}"
        )

    root = ET.fromstring(data)
    out: list[dict] = []

    for surface in root.findall(".//tei:surface", NS):
        label, fullpage_url = _fullpage_graphic(surface)
        if not label or not fullpage_url:
            continue
        m = FOLIO_RE.match(label)
        if not m:
            continue
        folio_num = int(m.group(1))
        if folio_num < MIN_FOLIO or folio_num > MAX_FOLIO:
            continue
        if not _is_clean_surface(surface):
            continue

        main = surface.find(".//atmo:main", NS)
        if main is None:
            continue

        lines: list[str] = []
        for ln in main.findall(".//tei:line", NS):
            lits = [_extract_lit_text(lit) for lit in ln.findall(".//atmo:lit", NS)]
            line_text = WS_RE.sub(" ", " ".join(x for x in lits if x)).strip()
            if line_text:
                lines.append(line_text)

        text = "\n".join(lines) + "\n"
        total_chars = sum(len(x) for x in lines)
        if len(lines) < MIN_LINES or total_chars < MIN_CHARS:
            continue
        if "\ufffd" in text or LATIN_RE.search(text):
            continue

        page_id = f"prov351_{label}"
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
    stage_dir: Path,
    *,
    stratum: str = DEFAULT_STRATUM,
    verify_sha: bool = True,
    max_pages: int = MAX_PAGES,
) -> tuple[list[dict], str]:
    """Atomically stage pages/<source>__<page_id>.{jpg,txt} and source-pairs.jsonl."""
    if stage_dir.exists() and any(stage_dir.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty stage directory: {stage_dir}")

    surfaces = extract_eligible_surfaces(
        xml_path, verify_sha=verify_sha, max_pages=max_pages
    )
    if len(surfaces) < 10:
        raise ValueError(f"Expected >=10 eligible surfaces, got {len(surfaces)}")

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

    stage_dir.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    with tempfile.TemporaryDirectory(dir=stage_dir.parent, prefix=f".{stage_dir.name}.") as tmp_s:
        tmp_dir = Path(tmp_s)
        pages_dir = tmp_dir / "pages"
        pages_dir.mkdir()
        for s, img_bytes, img_sha in prepared:
            stem = f"{SOURCE}__{s['page_id']}"
            (pages_dir / f"{stem}.jpg").write_bytes(img_bytes)
            (pages_dir / f"{stem}.txt").write_text(s["truth_text"], encoding="utf-8")

            rows.append(
                {
                    "collection": (
                        "ATMO — Annotated Turki Manuscripts from the Jarring Collection Online "
                        "(Lund University Library, Jarring Prov. 351)"
                    ),
                    "contamination": (
                        "Public CC BY-SA 4.0 scholarly TEI P5 edition (ATMO, archived at Archive-It "
                        "20260916124811id_). Excluded Prov. 2, 3, 4, and 5 due to likely specialist "
                        "training exposure in ocr-wp; Jarring Prov. 351 is outside that list. Distinct "
                        "manuscript from N118 (Jarring Prov. 9), N122 (Jarring Prov. 24), and N176 "
                        "(Jarring Prov. 328). Exclude any Chagatai/Turki HTR specialist trained on "
                        "ATMO/Jarring Prov. 351 unless shelfmark exclusion is verified."
                    ),
                    "convention": (
                        "One full-page manuscript folio side (ATMO fullpage Lanczos.800.65 JPEG, "
                        "~650x800 px) paired with the diplomatic Perso-Arabic (<atmo:lit>) lines "
                        "from <atmo:main>/<tei:line>/<atmo:phr> in publisher line order. <tei:space/> "
                        "normalized to a single ASCII space; ornamental U+2058 four-dot dividers and "
                        "invisible U+200B/ZWNJ/ZWJ/BOM stripped; NFC normalized. Folio numbers in "
                        "<atmo:top> and catchwords in <atmo:bot> are outside the body target. "
                        "All 19 strictly clean medical-section surfaces archived as valid JPEGs "
                        "in Archive-It 20260916124811id_ (ff. 3a-18b; f. 19a onward return HTML "
                        "placeholders in that snapshot; zero add/del/gap/unclear/side-margin, "
                        "zero Latin editorial leaks, zero U+FFFD, >=10 lines, >=400 chars)."
                    ),
                    "era": "early 20th c. (ca. 1912–1913)",
                    "image_sha256": img_sha,
                    "item_url": s["archive_image_url"],
                    "kind": "Handwritten practical medical handbook on coarse Khotan paper (Eastern Turki / late Chagatai)",
                    "language": "Eastern Turki (Chagatai)",
                    "licence": (
                        "CC BY-SA 4.0 (ATMO project text & web edition; credit ATMO and "
                        "Lund University Library Jarring Collection)"
                    ),
                    "licence_permits_images": False,
                    "over_cap": False,
                    "page_id": s["page_id"],
                    "publication_city": "Kashghar",
                    "publication_country": "China (Xinjiang)",
                    "publish_image": False,
                    "reference_archive_url": TRANSCRIPT_ARCHIVE_URL,
                    "reference_url": ATMO_INDEX_ARCHIVE_URL,
                    "script": "Arab",
                    "source": SOURCE,
                    "stratum": stratum,
                    "truth_chars": s["truth_chars"],
                    "truth_sha256": s["truth_sha256"],
                    "work_url": TRANSCRIPT_ARCHIVE_URL,
                }
            )

        manifest_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
        (tmp_dir / "source-pairs.jsonl").write_text(manifest_text, encoding="utf-8")

        if stage_dir.exists():
            stage_dir.rmdir()
        os.replace(tmp_dir, stage_dir)
        tmp_dir.mkdir(exist_ok=True)

    return rows, compute_draw_digest(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xml", type=Path, required=True, help="Path to Jarring_Prov_351.transcript.xml")
    parser.add_argument("--images-dir", type=Path, help="Directory containing downloaded JPEGs")
    parser.add_argument("--stage-dir", type=Path, help="Output stage directory for freeze_stratum.py")
    parser.add_argument("--stratum", default=DEFAULT_STRATUM)
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES)
    parser.add_argument("--list-only", action="store_true", help="Print eligible surface URLs as JSON and exit")
    parser.add_argument("--no-verify-sha", action="store_true")
    args = parser.parse_args()

    surfaces = extract_eligible_surfaces(
        args.xml,
        verify_sha=not args.no_verify_sha,
        max_pages=args.max_pages,
    )
    if args.list_only:
        print(
            json.dumps(
                [
                    {
                        "page_id": s["page_id"],
                        "image_filename": s["image_filename"],
                        "archive_image_url": s["archive_image_url"],
                        "line_count": s["line_count"],
                        "truth_chars": s["truth_chars"],
                    }
                    for s in surfaces
                ],
                indent=2,
            )
        )
        return

    if not args.images_dir or not args.stage_dir:
        parser.error("--images-dir and --stage-dir are required unless --list-only is set")

    rows, digest = stage_draw(
        args.xml,
        args.images_dir,
        args.stage_dir,
        stratum=args.stratum,
        verify_sha=not args.no_verify_sha,
        max_pages=args.max_pages,
    )
    print(f"Staged {len(rows)} pages to {args.stage_dir} (draw_digest={digest})")


if __name__ == "__main__":
    main()
