#!/usr/bin/env python3
"""Freeze N238: 19c–20c Hungarian cursive correspondence (dHUpla Kiss József levelezése).

Reads the browser-downloaded click-through cache at:
  ~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/hu-dhupla-kiss-moricz-correspondence/
Extracts clean diplomatic Hungarian transcriptions (NFC Unicode, original historical
orthography preserved) from the paired HTML/TEI editions (line-level #facs zones),
excludes any page with lacunae/gaps, unclear readings, editorial brackets/chevrons,
or non-Hungarian text (PKELV.5239.185_tei facs_3 is a French poem), and writes
byte-reproducible stage directories (`pages/` + `source-pairs.jsonl`) suitable for
churro_audit_stream.py and dual-mirror freezing into kept/N238 and /Volumes/Archive Test/N238.

Slot filled: hu-hw-19c-20c-cursive (Tier 1.b, Hungarian, Latn, handwriting).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image

STRATUM = "N238"
SLOT_ID = "hu-hw-19c-20c-cursive"
DEFAULT_CACHE = Path(
    "/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/"
    "hu-dhupla-kiss-moricz-correspondence"
)
DEFAULT_KEPT = Path(
    "/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/bench-corpus/extension-v1/kept"
)
DEFAULT_ARCHIVE_TEST = Path("/Volumes/Archive Test")

# Non-Hungarian page excluded explicitly (French poem)
EXCLUDED_PAGES = {
    ("PKELV.5239.185_tei", "facs_3"),
}

MIN_LINES = 5
MIN_NON_SPACE_CHARS = 150

SOURCE = "dhupla-oszk-pim-kiss-jozsef"
COLLECTION = (
    "Kiss József levelezése (dHUpla Digital Humanities Platform, "
    "OSZK DBK & Petőfi Literary Museum, c. 1900–1902)"
)
LICENCE = (
    "Digital edition and manuscript facsimiles published on dhupla.hu by "
    "MNMKK National Széchényi Library Digital Humanities Centre (OSZK DBK) "
    "and Petőfi Literary Museum (PIM) under Creative Commons terms; "
    "research bench copy kept outside published site (publish_image: false)."
)
CONTAMINATION = (
    "Not a CHURRO-DS source; see N238-churro-audit.json. Excluded: the "
    "Transkribus Hungarian HTR model trained on the József Kiss correspondence "
    "corpus (dhupla.hu / OSZK DBK & PIM)."
)
CONVENTION = (
    "Single handwritten manuscript page (recto/verso letter or postcard side) "
    "from the Kiss József correspondence critical edition on dhupla.hu "
    "(10 distinct correspondents, c. 1900–1902 CE), paired with its line-aligned "
    "human diplomatic transcription extracted from the TEI-derived HTML edition "
    "(#facs_N pagebreaks and #facs_N_line_* linebreaks). NFC-normalized Unicode "
    "preserving historical Hungarian orthography (cz, ugy, etc.); editorial "
    "tooltip expansions (div.corr), editorial notes (div.note), labels "
    "(span.vm_label), [sic!] markers (div.noteicon.sup), and soft line-break "
    "hyphens (¬) stripped. Strict cleanliness gate: zero gaps/lacunae, zero "
    "unclear readings, zero brackets/chevrons, >= 5 lines, >= 150 non-space "
    "chars, Hungarian text only (French poem PKELV.5239.185_tei facs_3 excluded)."
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_clean_pages(html_path: Path) -> tuple[dict[str, dict[str, str]], dict[str, str], dict[str, set[str]], str]:
    raw_html = html_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw_html, "html.parser")
    art = soup.find(id="text-content")
    if not art:
        return {}, {}, {}, ""

    # Pull date metadata if present before decomposing .fileDesc
    date_text = ""
    creation = art.select_one(".creation p")
    if creation:
        m = re.search(r"(\d{4}(?:-\d{2}(?:-\d{2})?)?)", creation.get_text(" ", strip=True))
        if m:
            date_text = m.group(1)

    facs_map: dict[str, dict[str, str]] = {}
    for img_div in art.select("div.facsimile div.image"):
        fid = img_div.get("id")
        src = img_div.get("data-src", "")
        if fid and src:
            facs_map[fid] = {
                "src": src,
                "filename": urllib.parse.unquote(src.split("/")[-1]),
            }
    zone_to_facs = {
        z.get("id"): (z.get("data-img-ref") or "").lstrip("#")
        for z in art.select("div.facsimile div.zone")
        if z.get("id")
    }

    for sel in ["#facsimile", ".fileDesc", ".modal"]:
        for el in art.select(sel):
            el.decompose()

    pages: dict[str, list[str]] = {fid: [] for fid in facs_map}
    flags: dict[str, set[str]] = {fid: set() for fid in facs_map}
    cur_fid: str | None = None
    cur_line: list[str] = []

    def flush() -> None:
        if cur_fid is not None:
            txt = "".join(cur_line).replace("\xa0", " ").replace("¬", "")
            txt = re.sub(r"[ \t\r\n]+", " ", txt).strip()
            if txt:
                pages[cur_fid].append(txt)
        cur_line.clear()

    def walk(node: Any) -> None:
        nonlocal cur_fid
        if isinstance(node, NavigableString):
            cur_line.append(str(node))
            return
        if not isinstance(node, Tag):
            return
        cls = set(node.get("class") or [])
        if any(c in cls for c in ("note", "corr", "vm_label", "fileDesc", "modal")):
            return
        if "noteicon" in cls and "sup" in cls:
            return
        if "noteicon" in cls and "gap" in cls:
            if cur_fid:
                flags[cur_fid].add("gap")
            return
        if "unclear" in cls and cur_fid:
            flags[cur_fid].add("unclear")
        if "supplied" in cls and cur_fid:
            flags[cur_fid].add("supplied")
        ref = (node.get("data-ref") or "").lstrip("#")
        if ref:
            if ref in facs_map:
                flush()
                cur_fid = ref
                for ch in node.children:
                    walk(ch)
                return
            elif ref in zone_to_facs:
                flush()
                cur_fid = zone_to_facs[ref]
                for ch in node.children:
                    walk(ch)
                return
        if node.name == "br":
            flush()
            return
        if node.name == "img":
            return
        for ch in node.children:
            walk(ch)
        if node.name in ("div", "p"):
            flush()

    walk(art)
    flush()
    out_text = {
        fid: unicodedata.normalize("NFC", "\n".join(lines))
        for fid, lines in pages.items()
    }
    return facs_map, out_text, flags, date_text


def safe_page_id(slug: str, fid: str) -> str:
    # Make ASCII-safe deterministic page_id
    decoded = urllib.parse.unquote(slug)
    if decoded.startswith("Szalay_Fruzina"):
        base = "Szalay_Fruzina_1901"
    elif decoded.startswith("Kiss_J"):
        base = "Kiss_Jozsef_Erdos_1901"
    else:
        base = decoded.replace("_tei", "")
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("_")
    return f"{base}_{fid}"


def collect_items(cache_dir: Path) -> list[dict[str, Any]]:
    images_dir = cache_dir / "images"
    manifest = json.loads((cache_dir / "manifest.json").read_text(encoding="utf-8"))
    selected: list[dict[str, Any]] = []

    for item in manifest:
        slug = item["slug"]
        hp = cache_dir / f"{slug}.html"
        if not hp.exists():
            continue
        facs_map, pages, flags, date_text = extract_clean_pages(hp)
        for fid, info in facs_map.items():
            if (slug, fid) in EXCLUDED_PAGES:
                continue
            fname = info["filename"]
            img_path = images_dir / fname
            if not img_path.exists():
                continue
            txt = pages.get(fid, "")
            fl = flags.get(fid, set())
            if "gap" in fl or "unclear" in fl:
                continue
            if any(ch in txt for ch in ("[", "]", "«", "»")):
                continue
            lines = txt.splitlines()
            non_space = len(re.sub(r"\s+", "", txt))
            if len(lines) < MIN_LINES or non_space < MIN_NON_SPACE_CHARS:
                continue
            with Image.open(img_path) as im:
                width, height = im.size
            pid = safe_page_id(slug, fid)
            era = f"{date_text[:4]} CE" if date_text else "1900–1902 CE"
            selected.append(
                {
                    "page_id": pid,
                    "slug": slug,
                    "facs_id": fid,
                    "title": item["title"],
                    "era": era,
                    "image_path": img_path,
                    "image_url": info["src"],
                    "item_url": item["url"],
                    "width": width,
                    "height": height,
                    "truth": txt,
                    "truth_lines": len(lines),
                    "truth_chars": len(txt),
                    "non_space_chars": non_space,
                }
            )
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
            "kind": f"Handwritten paper ({it['title']})",
            "material": "paper",
            "era": it["era"],
            "era_bucket": "1850_1950",
            "publication_city": "Budapest",
            "publication_country": "Hungary",
            "findspot": "Budapest (PIM / OSZK)",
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

    draw_digest = digest_h.hexdigest()
    summary = {
        "stratum": STRATUM,
        "slot_id": SLOT_ID,
        "pages": len(rows),
        "lines": total_lines,
        "chars": total_chars,
        "draw_digest": draw_digest,
        "stage_dir": str(stage_dir),
    }
    return summary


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
    ap.add_argument("--freeze", action="store_true", help="Copy stage/pages into kept/N238 and /Volumes/Archive Test/N238")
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
            print(f"WARN: archive test root missing: {args.archive_test_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
