#!/usr/bin/env python3
"""Stage N312: 19c polytonic Greek classical commentaries, apparatus criticus, and bilingual index.

Source:
  Ajax Multi-Commentary Project — OCR Ground Truth for Historical Commentaries (GT4HistComment),
  https://github.com/AjaxMultiCommentary/GT-commentaries-OCR (DOI 10.5281/zenodo.4767652 /
  Zenodo badge 365153616). License: CC BY 4.0 (public domain scans).

12 zero-empty-line pages spanning 4 public-domain 19th-century scholarly commentaries on
Sophocles' Ajax:
  - bsb10234118 (Lobeck 1835, Leipzig: Weidmann; Greek + Latin commentary, corrigenda,
    two-column Greek-Latin index, and dual-numbered Greek verse): 6 pages
  - sophoclesplaysa05campgoog (Jebb 1896, Cambridge UP; 3-tier Greek text + apparatus criticus
    + English/Greek commentary): 4 pages
  - Wecklein1894 (Wecklein 1894; Greek verse + German Fraktur commentary): 2 pages

Because GT-commentaries-OCR stores GT-pairs with shuffled line indices, this script locates
every line image PNG on its full page image via exact OpenCV template matching (TM_CCOEFF_NORMED,
requiring 100% of lines >= 0.85) and reconstructs exact reading order (row-major within
single-column bands, column-major left-then-right within two-column bands).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import unicodedata

import cv2
import numpy as np
from PIL import Image

STRATUM = "N312"
SOURCE = "ajmc-greek-commentary-19c"
REPO_URL = "https://github.com/AjaxMultiCommentary/GT-commentaries-OCR"
DEFAULT_REPO = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/el-type-19c-commentary-apparatus/GT-commentaries-OCR"
)
DEFAULT_STAGE = (
    Path.home() / "Library/Caches/ArchiveSuiteRehearsal/el-type-19c-commentary-apparatus/stage"
)

# (commentary_dir, page_id, layout_spec)
# layout_spec:
#   {"mode": "single"}
#   {"mode": "split_2col", "split_y_frac": float, "split_x_frac": float}
#   {"mode": "index_2col", "bands": [(y0_frac, y1_frac), ...], "split_x_frac": float}
SELECTED_PAGES: list[tuple[str, str, dict]] = [
    ("bsb10234118", "bsb10234118_0050", {"mode": "single"}),
    ("bsb10234118", "bsb10234118_0067", {"mode": "single"}),
    ("bsb10234118", "bsb10234118_0090", {"mode": "single"}),
    ("bsb10234118", "bsb10234118_0170", {"mode": "single"}),
    ("bsb10234118", "bsb10234118_0501", {"mode": "single"}),
    (
        "bsb10234118",
        "bsb10234118_0519",
        {
            "mode": "index_2col",
            "header_y_frac": 0.10,
            "bands": [(0.10, 0.49), (0.49, 1.00)],
            "split_x_frac": 0.46,
        },
    ),
    ("sophoclesplaysa05campgoog", "sophoclesplaysa05campgoog_0088", {"mode": "single"}),
    (
        "sophoclesplaysa05campgoog",
        "sophoclesplaysa05campgoog_0136",
        {"mode": "split_2col", "split_y_frac": 0.49, "split_x_frac": 0.50},
    ),
    (
        "sophoclesplaysa05campgoog",
        "sophoclesplaysa05campgoog_0336",
        {"mode": "split_2col", "split_y_frac": 0.45, "split_x_frac": 0.50},
    ),
    ("Wecklein1894", "Wecklein1894_0016", {"mode": "single"}),
    ("Wecklein1894", "Wecklein1894_0087", {"mode": "single"}),
    (
        "sophoclesplaysa05campgoog",
        "sophoclesplaysa05campgoog_0094",
        {"mode": "split_2col", "split_y_frac": 0.36, "split_x_frac": 0.50},
    ),
]

COMMENTARY_META: dict[str, dict[str, str]] = {
    "bsb10234118": {
        "editor": "Christian August Lobeck",
        "date": "1835",
        "era_bucket": "1800_1850",
        "work_title": "Sophoclis Aiax (2nd ed., Leipzig: Weidmann)",
        "languages": "Ancient Greek (polytonic) and Latin",
        "item_url": "http://mdz-nbn-resolving.de/urn:nbn:de:bvb:12-bsb10234118-7",
        "publication_country": "Germany",
    },
    "sophoclesplaysa05campgoog": {
        "editor": "Richard Claverhouse Jebb",
        "date": "1896",
        "era_bucket": "1850_1900",
        "work_title": "Sophocles: The Plays and Fragments, Part VII: The Ajax (Cambridge UP)",
        "languages": "Ancient Greek (polytonic) and English",
        "item_url": "https://archive.org/details/sophoclesplaysa05campgoog",
        "publication_country": "United Kingdom",
    },
    "Wecklein1894": {
        "editor": "Nikolaus Wecklein",
        "date": "1894",
        "era_bucket": "1850_1900",
        "work_title": "Sophokles Aias (Munich: Lindauer)",
        "languages": "Ancient Greek (polytonic) and German (Fraktur)",
        "item_url": REPO_URL,
        "publication_country": "Germany",
    },
    "sophokle1v3soph": {
        "editor": "Friedrich Wilhelm Schneidewin",
        "date": "1853",
        "era_bucket": "1850_1900",
        "work_title": "Sophokles erklart von F. W. Schneidewin, Bd. 3: Aias (Leipzig: Weidmann)",
        "languages": "Ancient Greek (polytonic) and German",
        "item_url": "https://archive.org/details/sophokle1v3soph",
        "publication_country": "Germany",
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sort_row_major(items: list[dict], y_tol: int = 20) -> list[dict]:
    """Group items whose vertical centers fall within y_tol pixels into rows, sorted L-to-R."""
    ordered = sorted(items, key=lambda r: (r["yc"], r["x"]))
    rows: list[list[dict]] = []
    for it in ordered:
        if rows and abs(it["yc"] - rows[-1][0]["yc"]) <= y_tol:
            rows[-1].append(it)
        else:
            rows.append([it])
    out: list[dict] = []
    for row in rows:
        row.sort(key=lambda r: r["x"])
        out.extend(row)
    return out


def order_lines(items: list[dict], page_w: int, page_h: int, spec: dict) -> list[dict]:
    mode = spec["mode"]
    if mode == "single":
        return sort_row_major(items, y_tol=max(14, int(page_h * 0.009)))
    if mode == "split_2col":
        split_y = int(page_h * spec["split_y_frac"])
        split_x = int(page_w * spec["split_x_frac"])
        top = [r for r in items if r["yc"] < split_y]
        bot = [r for r in items if r["yc"] >= split_y]
        full = [r for r in bot if r["w"] > int(page_w * 0.55)]
        cols = [r for r in bot if r["w"] <= int(page_w * 0.55)]
        left = [r for r in cols if r["xc"] < split_x]
        right = [r for r in cols if r["xc"] >= split_x]
        return (
            sort_row_major(top, y_tol=max(14, int(page_h * 0.009)))
            + sort_row_major(left, y_tol=max(10, int(page_h * 0.006)))
            + sort_row_major(right, y_tol=max(10, int(page_h * 0.006)))
            + sort_row_major(full, y_tol=max(14, int(page_h * 0.009)))
        )
    if mode == "index_2col":
        header_y = int(page_h * spec["header_y_frac"])
        split_x = int(page_w * spec["split_x_frac"])
        out = sort_row_major(
            [r for r in items if r["yc"] < header_y], y_tol=max(14, int(page_h * 0.009))
        )
        for y0f, y1f in spec["bands"]:
            y0, y1 = int(page_h * y0f), int(page_h * y1f)
            band = [r for r in items if max(header_y, y0) <= r["yc"] < y1]
            left = [r for r in band if r["xc"] < split_x]
            right = [r for r in band if r["xc"] >= split_x]
            out.extend(sort_row_major(left, y_tol=max(10, int(page_h * 0.005))))
            out.extend(sort_row_major(right, y_tol=max(10, int(page_h * 0.005))))
        return out
    raise ValueError(f"Unknown layout mode: {mode}")


def match_page_lines(comm_dir: Path, page_id: str, layout_spec: dict) -> tuple[str, int, int, int, float]:
    img_path = comm_dir / "imgs" / f"{page_id}.png"
    page_arr = np.array(Image.open(img_path).convert("L"))
    page_h, page_w = page_arr.shape
    pairs_dir = comm_dir / "GT-pairs"
    txts = sorted(
        pairs_dir.glob(f"{page_id}_*.gt.txt"),
        key=lambda p: int(p.stem.replace(".gt", "").split("_")[-1]),
    )
    if not txts:
        raise FileNotFoundError(f"No GT-pairs for {page_id}")

    matched: list[dict] = []
    min_score = 1.0
    for t in txts:
        stem = t.stem.replace(".gt", "")
        lp = pairs_dir / f"{stem}.png"
        if not lp.exists():
            raise FileNotFoundError(f"Missing line crop PNG: {lp}")
        line_arr = np.array(Image.open(lp).convert("L"))
        res = cv2.matchTemplate(page_arr, line_arr, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, (x, y) = cv2.minMaxLoc(res)
        score = float(max_val)
        if score < 0.85:
            raise RuntimeError(f"Low template match score {score:.3f} for {stem}")
        min_score = min(min_score, score)
        lh, lw = line_arr.shape
        text = unicodedata.normalize("NFC", t.read_text(encoding="utf-8").strip())
        if not text:
            raise RuntimeError(f"Unexpected empty GT line in {t}")
        matched.append(
            {
                "stem": stem,
                "x": x,
                "y": y,
                "w": lw,
                "h": lh,
                "xc": x + lw / 2.0,
                "yc": y + lh / 2.0,
                "score": score,
                "text": text,
            }
        )

    ordered = order_lines(matched, page_w, page_h, layout_spec)
    # Merge short inline numeric line-number tags that share a row with text using single space
    y_tol = max(14, int(page_h * 0.009))
    if layout_spec["mode"] in ("single", "split_2col"):
        lines_out: list[str] = []
        i = 0
        while i < len(ordered):
            cur = ordered[i]
            row = [cur]
            j = i + 1
            while (
                j < len(ordered)
                and abs(ordered[j]["yc"] - cur["yc"]) <= y_tol
                and (
                    (layout_spec["mode"] == "single")
                    or (cur["yc"] < int(page_h * layout_spec["split_y_frac"]))
                )
            ):
                row.append(ordered[j])
                j += 1
            row.sort(key=lambda r: r["x"])
            lines_out.append(" ".join(r["text"] for r in row))
            i = j
    else:
        lines_out = [r["text"] for r in ordered]

    truth_text = "\n".join(lines_out) + "\n"
    return truth_text, page_w, page_h, len(matched), min_score


def build_stage(repo_dir: Path, stage_dir: Path) -> None:
    if not (repo_dir / "data").is_dir():
        raise FileNotFoundError(f"Missing GT-commentaries-OCR data dir at {repo_dir}")
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for comm_id, page_id, layout_spec in SELECTED_PAGES:
        comm_dir = repo_dir / "data" / comm_id
        img_src = comm_dir / "imgs" / f"{page_id}.png"
        truth_text, width, height, n_raw_lines, min_score = match_page_lines(
            comm_dir, page_id, layout_spec
        )
        img_bytes = img_src.read_bytes()
        truth_bytes = truth_text.encode("utf-8")

        out_stem = f"{SOURCE}__{page_id}"
        (pages_dir / f"{out_stem}.png").write_bytes(img_bytes)
        (pages_dir / f"{out_stem}.txt").write_bytes(truth_bytes)

        cmeta = COMMENTARY_META[comm_id]
        grc_chars = sum(
            1 for ch in truth_text if ("\u0370" <= ch <= "\u03ff") or ("\u1f00" <= ch <= "\u1fff")
        )
        n_lines = len(truth_text.splitlines())

        rows.append(
            {
                "collection": (
                    "Ajax Multi-Commentary Project — GT4HistComment "
                    "(https://github.com/AjaxMultiCommentary/GT-commentaries-OCR, CC BY 4.0)"
                ),
                "contamination": "Pending CHURRO-DS audit via freeze_stratum.py",
                "convention": (
                    f"19c printed classical commentary page from {cmeta['editor']} ({cmeta['date']}), "
                    f"{cmeta['work_title']}; {cmeta['languages']}. GT4HistComment line-by-line "
                    "human-verified transcriptions (Lace2 + secondary annotator check), zero empty "
                    "lines. Shuffled GT-pairs indices reconstructed into exact reading order via "
                    f"OpenCV template matching (all {n_raw_lines} line crops matched, min score "
                    f"{min_score:.3f}). Layout mode: {layout_spec['mode']}. NFC-normalized. "
                    "Non-scriptural classical philology (Sophocles Ajax commentary/apparatus/index)."
                ),
                "document_date": cmeta["date"],
                "document_type": "19c polytonic Greek classical commentary / apparatus criticus / lexicon index",
                "era": f"19c classical philology print ({cmeta['date']})",
                "era_bucket": cmeta["era_bucket"],
                "greek_chars": grc_chars,
                "height": height,
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": cmeta["item_url"],
                "item_url": cmeta["item_url"],
                "kind": "19c printed polytonic Greek multi-tier commentary / apparatus criticus / bilingual index",
                "language": "Greek",
                "licence": "CC BY 4.0 (Ajax Multi-Commentary Project; public-domain scans)",
                "licence_permits_images": True,
                "page_id": page_id,
                "publication_country": "Germany / United Kingdom",
                "publish_image": False,
                "reference_url": REPO_URL,
                "script": "Grek",
                "source": SOURCE,
                "stratum": STRATUM,
                "track": "breadth",
                "truth_chars": len(truth_text),
                "truth_lines": n_lines,
                "truth_sha256": sha256_bytes(truth_bytes),
                "width": width,
                "work_url": cmeta["item_url"],
            }
        )
        print(
            f"  {page_id}: {width}x{height} lines={n_lines} (raw={n_raw_lines}) "
            f"chars={len(truth_text)} grc={grc_chars} ({100*grc_chars/max(1,len(truth_text)):.1f}%) "
            f"min_match={min_score:.3f}"
        )

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    print(
        f"Staged {len(rows)} pages for {STRATUM} at {stage_dir} "
        f"(total_chars={sum(r['truth_chars'] for r in rows)}, "
        f"greek_chars={sum(r['greek_chars'] for r in rows)})"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--stage", type=Path, default=DEFAULT_STAGE)
    args = parser.parse_args()
    build_stage(args.repo, args.stage)


if __name__ == "__main__":
    main()
