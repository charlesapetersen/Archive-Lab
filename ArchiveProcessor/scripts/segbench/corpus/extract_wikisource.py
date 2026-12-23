#!/usr/bin/env python3
"""Reusable parameterized Wikisource ProofreadPage extractor with strict Tier-1/Tier-2 tagging.

Reads either a cached ProofreadPage JSON dump (`--dump-json`) or queries the
MediaWiki API (`--lang` + `--index-title` / `--page-titles`), strips
`<noinclude>` ProofreadPage headers/footers deterministically, enforces the
Hybrid quality-level policy:
  - Level 4 (Validated, two-contributor) -> Tier 1 (`external-human-verified`)
  - Level 3 (Proofread, single-proofreader) -> Tier 2 (`external-human-unreviewed`)
  - Mixed (Level 4 + Level 3) -> Tier 2 (`external-human-unreviewed`)
  - Levels 0, 1, 2 (Without text / Not proofread / Problematic) -> REJECTED
Pairs pages with local scan images from `--images-dir`, pins `reference_url` to
`https://<lang>.wikisource.org/wiki/Special:PermanentLink/<revid>`, and stages
via `extension_manifest.stage_stratum`.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import extension_manifest as E  # noqa: E402
import gt_integrity as gt  # noqa: E402

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp")
PAGEQUALITY_RE = re.compile(r'<pagequality\s+level="(\d)"', re.I)
NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.I | re.S)
TAG_RE = re.compile(r"</?(?:poem|center|small|big|ref|references|nowiki|span|div|br\s*/?)\b[^>]*>", re.I)


def parse_proofread_wikitext(wikitext: str) -> tuple[int, str]:
    """Extract ProofreadPage quality level (0-4) and cleaned body text from raw Page: wikitext."""
    m = PAGEQUALITY_RE.search(wikitext or "")
    level = int(m.group(1)) if m else -1
    body = NOINCLUDE_RE.sub("", wikitext or "")
    body = re.sub(r"<br\s*/?>", "\n", body, flags=re.I)
    body = TAG_RE.sub("", body)
    body = re.sub(r"'''?", "", body)
    body = html.unescape(body)
    lines = [ln.rstrip() for ln in body.splitlines()]
    # Trim leading/trailing blank lines
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    text = unicodedata.normalize("NFC", "\n".join(lines))
    return level, text


def classify_wikisource_tier(levels: list[int]) -> dict[str, Any]:
    """Enforce Tier 1 (all level-4 Validated) vs Tier 2 (any level-3 Proofread); reject <=2."""
    if not levels:
        raise ValueError("no Wikisource pages to classify")
    bad = [lv for lv in levels if lv not in (3, 4)]
    if bad:
        raise ValueError(f"ineligible ProofreadPage quality level(s): {sorted(set(bad))} (only 3 and 4 permitted)")
    n4 = sum(1 for lv in levels if lv == 4)
    n3 = sum(1 for lv in levels if lv == 3)
    if n3 == 0:
        return {
            "gt_origin": gt.GT_ORIGIN,
            "tier": "Tier 1",
            "validated_level4_pages": n4,
            "proofread_level3_pages": 0,
        }
    return {
        "gt_origin": "external-human-unreviewed",
        "tier": "Tier 2",
        "validated_level4_pages": n4,
        "proofread_level3_pages": n3,
    }


def fetch_wikisource_pages(lang: str, titles: list[str], *, user_agent: str = "ArchiveSuite-Bench/1.0") -> list[dict[str, Any]]:
    """Fetch Page: revisions from <lang>.wikisource.org MediaWiki API in batches of 20."""
    records: list[dict[str, Any]] = []
    endpoint = f"https://{lang}.wikisource.org/w/api.php"
    for start in range(0, len(titles), 20):
        batch = titles[start : start + 20]
        params = urllib.parse.urlencode({
            "action": "query",
            "prop": "revisions",
            "rvprop": "ids|content",
            "rvslots": "main",
            "formatversion": "2",
            "format": "json",
            "titles": "|".join(batch),
        })
        req = urllib.request.Request(f"{endpoint}?{params}", headers={"User-Agent": user_agent})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for page in (data.get("query") or {}).get("pages") or []:
            if page.get("missing"):
                continue
            revs = page.get("revisions") or []
            if not revs:
                continue
            rev = revs[0]
            content = ((rev.get("slots") or {}).get("main") or {}).get("content", "")
            records.append({
                "title": page["title"],
                "revid": int(rev["revid"]),
                "wikitext": content,
            })
    return records


def _find_page_image(rec: dict[str, Any], images_dir: Path) -> Path:
    candidates: list[str] = []
    if rec.get("image_filename"):
        candidates.append(str(rec["image_filename"]))
    page_num = rec.get("source_page")
    if page_num is None:
        m = re.search(r"/(\d+)$", str(rec.get("title") or ""))
        if m:
            page_num = int(m.group(1))
    if page_num is not None:
        for pat in (f"p{page_num:03d}", f"p{page_num:04d}", f"page-{page_num:03d}", f"page-{page_num:04d}", str(page_num)):
            for ext in IMAGE_EXTS:
                candidates.append(f"{pat}{ext}")
    if rec.get("page_id"):
        for ext in IMAGE_EXTS:
            candidates.append(f"{rec['page_id']}{ext}")
    for name in candidates:
        cand = images_dir / name
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"paired scan image not found in {images_dir} for {rec.get('title') or rec.get('page_id')}")


def extract_wikisource_corpus(
    records: list[dict[str, Any]],
    images_dir: Path,
    out_dir: Path,
    *,
    lang: str,
    fields: dict[str, Any],
    min_level: int = 4,
    count: int | None = None,
    ends: bool = False,
    min_chars: int = 1,
    min_pages: int | None = None,
    image_checks: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Filter ProofreadPage records by quality level, enforce tier tagging, and stage."""
    if min_level not in (3, 4):
        raise ValueError(f"min_level must be 3 or 4, got {min_level}")

    qualifying: list[tuple[dict[str, Any], int, str, Path]] = []
    for rec in records:
        level, text = parse_proofread_wikitext(str(rec.get("wikitext") or ""))
        if level < min_level:
            continue
        if len(text) < min_chars:
            continue
        img_path = _find_page_image(rec, images_dir)
        qualifying.append((rec, level, text, img_path))

    picks = E.even_sample(qualifying, count, ends=ends) if count is not None else qualifying
    tier_info = classify_wikisource_tier([lv for _, lv, _, _ in picks])

    staged_pages: list[E.StagedPage] = []
    for idx, (rec, level, text, img_path) in enumerate(picks, start=1):
        revid = int(rec["revid"])
        page_num = rec.get("source_page")
        if page_num is None:
            m = re.search(r"/(\d+)$", str(rec.get("title") or ""))
            page_num = int(m.group(1)) if m else idx
        pid = str(rec.get("page_id") or f"p{int(page_num):03d}")
        row_fields = {
            "source_page": int(page_num),
            "source_filename": img_path.name,
            "wikisource_title": str(rec.get("title") or ""),
            "wikisource_revid": revid,
            "wikisource_quality_level": level,
            "wikisource_tier": tier_info["tier"],
            "gt_origin": tier_info["gt_origin"],
            "reference_url": f"https://{lang}.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "truth_lines": len(text.splitlines()),
        }
        staged_pages.append(
            E.StagedPage(pid, img_path.read_bytes(), text, fields=row_fields, suffix=img_path.suffix.lower())
        )

    rows = E.stage_stratum(
        out_dir,
        staged_pages,
        fields=fields,
        image_checks=image_checks or {},
        normalize="NFC",
        min_pages=gt.MIN_PAGES if min_pages is None else min_pages,
    )
    return rows, tier_info


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lang", required=True, help="Wikisource language subdomain (e.g. fr, ar, pl, en).")
    ap.add_argument("--dump-json", type=Path, default=None, help="Cached JSON list of {title, revid, wikitext, [source_page], [image_filename]}.")
    ap.add_argument("--page-titles", default="", help="Comma-separated Page: titles to fetch via MediaWiki API.")
    ap.add_argument("--images-dir", type=Path, required=True, help="Directory of pre-extracted page images.")
    ap.add_argument("--out", type=Path, required=True, help="Output staging directory.")
    ap.add_argument("--meta", type=Path, required=True, help="JSON file of shared stratum row fields.")
    ap.add_argument("--min-level", type=int, choices=(3, 4), default=4, help="Minimum ProofreadPage quality level (4=Tier 1 Validated, 3=Tier 2 Proofread).")
    ap.add_argument("--count", type=int, default=None)
    ap.add_argument("--ends", action="store_true")
    ap.add_argument("--min-chars", type=int, default=1)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    fields = json.loads(args.meta.read_text(encoding="utf-8"))
    if args.dump_json is not None:
        records = json.loads(args.dump_json.read_text(encoding="utf-8"))
    elif args.page_titles:
        titles = [t.strip() for t in args.page_titles.split(",") if t.strip()]
        records = fetch_wikisource_pages(args.lang, titles)
    else:
        raise SystemExit("provide either --dump-json or --page-titles")

    _rows, tier_info = extract_wikisource_corpus(
        records,
        args.images_dir,
        args.out,
        lang=args.lang,
        fields=fields,
        min_level=args.min_level,
        count=args.count,
        ends=args.ends,
        min_chars=args.min_chars,
    )
    print(json.dumps(tier_info, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
