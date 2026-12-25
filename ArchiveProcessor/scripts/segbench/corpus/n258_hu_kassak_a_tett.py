#!/usr/bin/env python3
"""Freeze N258: early-20c Hungarian avant-garde printed periodical (A Tett, 1915–1916).

Reads the browser-downloaded click-through cache at:
  ~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/hu-dhupla-kassak-a-tett/
Extracts clean diplomatic Hungarian transcriptions (NFC Unicode, original historical
orthography preserved) from the paired TEI-derived HTML editions (issues 1–2,
split at <br class="pagebreak">), excluding footnote pages (10, 15, 17, 22),
two-article pages (21, 22), and pages where foreign names render reordered
(10, 15, 31, 35). Writes byte-reproducible stage directories (`pages/` +
`source-pairs.jsonl`) suitable for churro_audit_stream.py and dual-mirror
freezing into kept/N258 and /Volumes/Archive Test/N258.

Tier 2 (external-human-unreviewed) institutional human-encoded digital source
edition (cleared 2026-12-24, owner walkthrough Decision 3, Option B).
Depth expansion for Hungarian early-20c print (hu-type-20c-periodical).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import unicodedata
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from PIL import Image

STRATUM = "N258"
DEFAULT_CACHE = Path(
    "/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/"
    "hu-dhupla-kassak-a-tett"
)
DEFAULT_KEPT = Path(
    "/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/bench-corpus/extension-v1/kept"
)
DEFAULT_ARCHIVE_TEST = Path("/Volumes/Archive Test")

# Excluded per pre-vet audit in hu-dhupla-kassak-a-tett.json:
# - footnote pages: 10, 15, 17, 22
# - two-article pages: 21, 22
# - foreign names rendered reordered: 10, 15, 31, 35
EXCLUDED_FACS = {10, 15, 17, 21, 22, 31, 35}

MIN_LINES = 5
MIN_NON_SPACE_CHARS = 150

SOURCE = "dhupla-oszk-kassak-a-tett"
COLLECTION = (
    "A Tett (1915–1916, ed. Kassák Lajos; issues 1–2 — "
    "dHUpla Digital Humanities Platform, OSZK DBK)"
)
LICENCE = (
    "Digital edition and periodical facsimiles published on dhupla.hu by "
    "MNMKK National Széchényi Library Digital Humanities Centre (OSZK DBK); "
    "research bench copy kept outside published site (publish_image: false)."
)
CONTAMINATION = (
    "Not a CHURRO-DS source; see n258-hu-kassak-a-tett-churro-audit.json. "
    "No OCR/HTR model fine-tuned on this periodical is cited."
)
CONVENTION = (
    "Single printed periodical page from A Tett (issues 1–2, 1915 CE, ed. Kassák "
    "Lajos, Budapest), paired with its human-encoded transcription extracted from "
    "the dHUpla TEI-derived HTML edition (<br class='pagebreak'>). NFC-normalized "
    "Unicode preserving original 1915 Hungarian orthography and print typos (e.g. "
    "Bómai, LEHETŐSEGEK, csuf). Running printed page numbers are omitted by the "
    "HTML edition. Editorial notes (div.note), note markers (div.noteicon.sup), "
    "and anchor links are stripped; named-entity text inside div.noteicon.full "
    "is retained inline. Excluded: footnote pages (10, 15, 17, 22), two-article "
    "pages (21, 22), and pages where foreign names render reordered (10, 15, 31, "
    "35). Strict cleanliness gate: zero brackets/chevrons, >= 5 lines, >= 150 "
    "non-space chars, Latin script only."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_pages_from_html(html_path: Path) -> dict[str, str]:
    raw = html_path.read_text(encoding="utf-8")
    m = re.search(
        r'<article[^>]*id=["\']text-content["\'][^>]*>(.*?)</article>', raw, re.S
    )
    if not m:
        return {}
    body = m.group(1)
    parts = re.split(r'(<br\s+class="pagebreak"\s+data-ref="[^"]*"\s*/?>)', body)
    pages: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        tag_str = parts[i]
        chunk_html = parts[i + 1] if i + 1 < len(parts) else ""
        rm = re.search(r'data-ref="[^"]*/([^/"]+)"', tag_str)
        if not rm:
            continue
        img_name = rm.group(1)
        soup = BeautifulSoup(chunk_html, "html.parser")
        for t in soup.find_all(["script", "style", "img"]):
            t.decompose()
        for t in soup.find_all("a", class_="anchor"):
            t.decompose()
        for t in soup.find_all("div", class_="note"):
            t.decompose()
        for t in soup.find_all(
            "div", class_=lambda c: c and "noteicon" in c and "sup" in c
        ):
            t.decompose()
        for t in soup.find_all(
            "div", class_=lambda c: c and "noteicon" in c and "full" in c
        ):
            t.unwrap()
        for t in soup.find_all("br"):
            t.replace_with("\n")
        blocks: list[str] = []
        for el in soup.find_all(["div", "p", "h1", "h2", "h3", "h4", "li"]):
            if el.find(["div", "p", "h1", "h2", "h3", "h4", "li"]):
                continue
            blocks.append(el.get_text())
        pages[img_name] = "\n".join(blocks) if blocks else soup.get_text()
    return pages


def normalize_text(raw: str) -> str:
    t = unicodedata.normalize("NFC", raw).replace("\xa0", " ")
    lines: list[str] = []
    for ln in t.split("\n"):
        ln = re.sub(r"[ \t\r\f\v]+", " ", ln).strip()
        ln = re.sub(r" +([,.;:!?\)\]»])", r"\1", ln)
        ln = re.sub(r"([\(\[«]) +", r"\1", ln)
        if ln:
            lines.append(ln)
    return "\n".join(lines)


def collect_items(cache_dir: Path) -> list[dict[str, Any]]:
    manifest = json.loads((cache_dir / "manifest.json").read_text(encoding="utf-8"))
    images_dir = cache_dir / "images"
    selected: list[dict[str, Any]] = []
    seen_facs: set[int] = set()

    for entry in manifest:
        slug = entry["slug"]
        html_path = cache_dir / f"{slug}.html"
        if not html_path.exists():
            raise FileNotFoundError(f"Missing HTML file: {html_path}")
        pages = extract_pages_from_html(html_path)
        for img_name, raw_txt in pages.items():
            m = re.match(r"^(atett-(\d+)\.facs\.(\d+))\.jpg$", img_name)
            if not m:
                continue
            stem, issue_str, facs_str = m.group(1), m.group(2), m.group(3)
            facs_num = int(facs_str)
            if facs_num in EXCLUDED_FACS:
                continue
            if facs_num in seen_facs:
                raise ValueError(f"Duplicate non-excluded facs {facs_num}: {img_name}")
            seen_facs.add(facs_num)

            img_path = images_dir / img_name
            if not img_path.exists():
                raise FileNotFoundError(f"Missing image file: {img_path}")

            txt = normalize_text(raw_txt)
            lines = txt.split("\n") if txt else []
            non_space = len(re.sub(r"\s+", "", txt))
            if any(c in txt for c in "[]<>"):
                raise ValueError(f"Editorial bracket/chevron in {img_name}")
            if len(lines) < MIN_LINES or non_space < MIN_NON_SPACE_CHARS:
                raise ValueError(
                    f"Page {img_name} below floor: lines={len(lines)} nosp={non_space}"
                )

            with Image.open(img_path) as im:
                width, height = im.size

            page_id = f"atett-{issue_str}_facs_{facs_num:02d}"
            image_url = (
                f"https://dhupla.hu/s/kassak-lajos-a-tett/images/"
                f"o:atett-{issue_str}.facs/{img_name}"
            )
            selected.append(
                {
                    "page_id": page_id,
                    "facs_num": facs_num,
                    "issue": int(issue_str),
                    "slug": slug,
                    "title": entry["title"],
                    "era": "1915 CE",
                    "image_path": img_path,
                    "image_url": image_url,
                    "item_url": entry["url"],
                    "width": width,
                    "height": height,
                    "truth": txt,
                    "truth_lines": len(lines),
                    "truth_chars": len(txt),
                    "non_space_chars": non_space,
                }
            )

    selected.sort(key=lambda r: (r["issue"], r["facs_num"]))
    return selected


def build_stage(cache_dir: Path, stage_dir: Path) -> dict[str, Any]:
    items = collect_items(cache_dir)
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    digest_h = hashlib.sha256()
    total_lines = 0
    total_chars = 0

    for it in items:
        pid = it["page_id"]
        img_out = pages_dir / f"{pid}.jpg"
        txt_out = pages_dir / f"{pid}.txt"
        shutil.copyfile(it["image_path"], img_out)
        txt_bytes = (it["truth"] + "\n").encode("utf-8")
        txt_out.write_bytes(txt_bytes)

        img_sha = sha256_file(img_out)
        txt_sha = sha256_bytes(txt_bytes)
        digest_h.update(f"{pid}:{img_sha}:{txt_sha}\n".encode("utf-8"))
        total_lines += it["truth_lines"]
        total_chars += len(txt_bytes.decode("utf-8").rstrip("\n"))

        row = {
            "stratum": STRATUM,
            "page_id": pid,
            "source": SOURCE,
            "collection": COLLECTION,
            "language": "Hungarian",
            "script": "Latn",
            "kind": f"Printed periodical (A Tett no. {it['issue']} — {it['title']})",
            "material": "paper",
            "era": it["era"],
            "era_bucket": "1850_1950",
            "publication_city": "Budapest",
            "publication_country": "Hungary",
            "findspot": "Budapest (OSZK DBK)",
            "host": "dhupla.hu",
            "item_url": it["item_url"],
            "image_url": it["image_url"],
            "reference_url": it["item_url"],
            "gt_tier": "external-human-unreviewed",
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "contamination": CONTAMINATION,
            "convention": CONVENTION,
            "width": it["width"],
            "height": it["height"],
            "truth_lines": it["truth_lines"],
            "truth_chars": len(it["truth"]),
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
        }
        rows.append(row)

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    return {
        "stratum": STRATUM,
        "pages": len(rows),
        "lines": total_lines,
        "chars": total_chars,
        "draw_digest": digest_h.hexdigest(),
        "stage_dir": str(stage_dir),
    }


def copy_to_mirror(stage_dir: Path, dest_dir: Path) -> int:
    pages_src = stage_dir / "pages"
    dest_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in sorted(pages_src.iterdir()):
        if p.is_file():
            shutil.copyfile(p, dest_dir / p.name)
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--stage", type=Path, required=True)
    ap.add_argument("--verify-repro", action="store_true")
    ap.add_argument(
        "--freeze",
        action="store_true",
        help="Copy stage/pages into kept/N258 and /Volumes/Archive Test/N258",
    )
    ap.add_argument("--kept-root", type=Path, default=DEFAULT_KEPT)
    ap.add_argument("--archive-test-root", type=Path, default=DEFAULT_ARCHIVE_TEST)
    args = ap.parse_args()

    s1 = build_stage(args.cache_dir, args.stage)
    print("STAGE1:", json.dumps(s1, ensure_ascii=False))

    if args.verify_repro:
        stage2 = args.stage.parent / (args.stage.name + "_repro2")
        s2 = build_stage(args.cache_dir, stage2)
        assert s1["draw_digest"] == s2["draw_digest"], (
            f"Reproducibility mismatch: {s1['draw_digest']} != {s2['draw_digest']}"
        )
        shutil.rmtree(stage2)
        print("REPRO OK: stage1 == stage2 =", s1["draw_digest"])

    if args.freeze:
        n1 = copy_to_mirror(args.stage, args.kept_root / STRATUM)
        print(f"MIRROR kept: {args.kept_root / STRATUM} ({n1} files)")
        if args.archive_test_root.exists():
            n2 = copy_to_mirror(args.stage, args.archive_test_root / STRATUM)
            print(f"MIRROR archive-test: {args.archive_test_root / STRATUM} ({n2} files)")
        else:
            raise FileNotFoundError(
                f"Archive Test root missing: {args.archive_test_root}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
