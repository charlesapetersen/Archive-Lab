#!/usr/bin/env python3
"""Stage 20 held-out 1930s German questionnaire forms (ADV-FORMS, Zenodo 20682016).

Source: ADV-FORMS: A Dataset of Form-Based Historical Documents with Benchmarks for
Layout Analysis, HTR and OCR (Ortbauer, Schmidt, Doppler, Rehbein; 2026-06-15;
DOI: 10.5281/zenodo.20682016, CC BY-NC-ND 4.0).

Selects one page per distinct questionnaire template (q001..q045, 20 templates)
strictly from the official `split/test.csv` split, choosing the page with the
richest `answer_handwritten` text per template (breaking ties toward fewer
cross-outs, omissions, and typewritten overlays).

Because ADV-FORMS is CC BY-NC-ND 4.0, `publish_image` is set to False.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
import zipfile

from PIL import Image

STRATUM = "L93"
SOURCE = "adv-forms-de-1930s"
ZENODO_RECORD_ID = "20682016"
DOI_URL = f"https://doi.org/10.5281/zenodo.{ZENODO_RECORD_ID}"
RECORD_URL = f"https://zenodo.org/records/{ZENODO_RECORD_ID}"
IMAGES_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}/files/ADV-FORMS_images.zip/content"
LS_URL = f"https://zenodo.org/api/records/{ZENODO_RECORD_ID}/files/ADV-FORMS_ls.json/content"
IMAGES_MD5 = "74afa6cc6e3716d126ab4c44044b3df7"
LS_MD5 = "efffbb63fce9b3c4d071f8553daa2906"

KEEP_LABELS = {
    "pre-print",
    "answer_handwritten",
    "answer_typewritten",
    "location_region_ID",
    "location_ID_full",
}
ID_PART_LABELS = {"location_ID_part1", "location_ID_part2", "location_ID_part3"}

FIELDS = {
    "stratum": STRATUM,
    "source": SOURCE,
    "collection": (
        "Atlas der deutschen Volkskunde (ADV) early-1930s questionnaires; "
        "Ortbauer, Schmidt, Doppler & Rehbein (2026-06-15), "
        "Zenodo 20682016 (DOI 10.5281/zenodo.20682016)."
    ),
    "language": "German",
    "script": "Latn",
    "era": "Early 1930s (20th-century German Kurrent/Lateinschrift & Fraktur forms)",
    "kind": "1930s German printed questionnaire forms with handwritten Kurrent/Sütterlin/Lateinschrift responses",
    "licence": "CC BY-NC-ND 4.0 (DOI 10.5281/zenodo.20682016)",
    "edition_url": RECORD_URL,
    "paper_url": DOI_URL,
    "publication_city": "Germany / Austria (ADV network)",
    "publication_country": "Germany",
    "publish_image": False,
    "licence_permits_images": False,
    "doc_type": "handwriting",
    "gt_origin": "external-human-verified",
    "primary_slot": "de-hw-20c-suetterlin",
    "convention": (
        "20 held-out early-1930s Atlas der deutschen Volkskunde (ADV) questionnaire forms "
        "(1 page per distinct template q001–q045 from the official split/test.csv). "
        "Full-page reading-order ground truth built from human Label Studio annotations "
        "(ADV-FORMS_ls.json): retains pre-print Fraktur text, answer_handwritten "
        "(Kurrent/Sütterlin/Lateinschrift), answer_typewritten, location_region_ID, and "
        "location_ID_full (skipping location_ID_part* duplicates when location_ID_full is "
        "present, and skipping non-text mark_* / drawing / container boxes). Boxes are "
        "clustered into horizontal reading rows by y-center (1.8% tolerance) and sorted "
        "left-to-right. NFC-normalized; zero PUA codepoints; zero U+FFFD."
    ),
    "contamination": (
        "Published 2026-06-15 on Zenodo (DOI 10.5281/zenodo.20682016), after CHURRO-DS. "
        "Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py. "
        "Exclude any model trained or fine-tuned on ADV-FORMS / Zenodo 20682016 from scoring on L93."
    ),
}


def extract_items(task: dict) -> tuple[list[dict], dict]:
    anns = task.get("annotations") or []
    if not anns:
        return [], {}
    res = anns[0].get("result") or []
    by_id: dict[str, dict] = {}
    for r in res:
        rid = r.get("id")
        if not rid:
            continue
        ent = by_id.setdefault(rid, {})
        if r.get("type") == "rectanglelabels":
            v = r.get("value") or {}
            lbls = v.get("rectanglelabels") or []
            if lbls:
                ent["lbl"] = lbls[0]
                ent["x"] = float(v["x"])
                ent["y"] = float(v["y"])
                ent["w"] = float(v["width"])
                ent["h"] = float(v["height"])
        elif r.get("type") == "textarea":
            txt_parts = (r.get("value") or {}).get("text") or []
            ent["txt"] = " ".join(str(p) for p in txt_parts).strip()

    has_full_id = any(v.get("lbl") == "location_ID_full" and v.get("txt") for v in by_id.values())
    items: list[dict] = []
    stats = {"hw_items": 0, "hw_chars": 0, "cross_outs": 0, "omissions": 0, "typewritten": 0}
    for v in by_id.values():
        lbl = v.get("lbl")
        if not lbl:
            continue
        if lbl == "mark_cross_out":
            stats["cross_outs"] += 1
        elif lbl == "mark_omission":
            stats["omissions"] += 1
        elif lbl == "answer_typewritten":
            stats["typewritten"] += 1
        elif lbl == "answer_handwritten":
            stats["hw_items"] += 1
            stats["hw_chars"] += len(v.get("txt", ""))

        if lbl in ID_PART_LABELS and has_full_id:
            continue
        if lbl not in KEEP_LABELS:
            continue
        txt = re.sub(r"\s+", " ", unicodedata.normalize("NFC", v.get("txt", ""))).strip()
        if not txt:
            continue
        if "x" not in v:
            continue
        items.append(
            {
                "lbl": lbl,
                "x": v["x"],
                "y": v["y"],
                "yc": v["y"] + 0.5 * v["h"],
                "txt": txt,
            }
        )
    return items, stats


def order_lines(items: list[dict], y_tol: float = 1.8) -> list[str]:
    """Cluster annotated boxes into horizontal reading rows and join each row with spaces."""
    if not items:
        return []
    sorted_items = sorted(items, key=lambda d: (d["yc"], d["x"]))
    rows: list[list[dict]] = []
    for it in sorted_items:
        if rows and abs(it["yc"] - rows[-1][0]["yc"]) <= y_tol:
            rows[-1].append(it)
        else:
            rows.append([it])
    lines: list[str] = []
    for row in rows:
        row.sort(key=lambda d: d["x"])
        line = " ".join(d["txt"] for d in row).strip()
        if line:
            lines.append(line)
    return lines


def stage(cache_dir: Path, stage_dir: Path, split_zip: Path, ls_json: Path, images_zip: Path) -> dict:
    with zipfile.ZipFile(split_zip) as zf:
        test_names = {l.strip() for l in zf.read("split/test.csv").decode("utf-8").splitlines() if l.strip()}

    tasks = json.loads(ls_json.read_text(encoding="utf-8"))
    by_q: dict[str, list[tuple[tuple, str, list[dict], dict]]] = {}
    for task in tasks:
        img_name = Path(task["data"]["image"]).name
        if img_name not in test_names:
            continue
        items, stats = extract_items(task)
        if stats["hw_items"] == 0 or not items:
            continue
        q = img_name.split("_")[0]
        # Prefer richest handwritten content, then fewer cross-outs/omissions/typewritten overlays
        score = (stats["hw_chars"], stats["hw_items"], -stats["cross_outs"], -stats["omissions"], -stats["typewritten"])
        by_q.setdefault(q, []).append((score, img_name, items, stats))

    selected_qs = sorted(by_q.keys())
    if len(selected_qs) != 20:
        raise RuntimeError(f"Expected 20 questionnaire templates in test.csv, got {len(selected_qs)}: {selected_qs}")

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    pair_digest_parts: list[str] = []
    truth_digest_parts: list[str] = []
    total_lines = 0
    total_chars = 0
    total_hw_chars = 0
    total_hw_items = 0

    with zipfile.ZipFile(images_zip) as zf:
        zip_by_base = {Path(n).name: n for n in zf.namelist() if not n.endswith("/")}
        for q in selected_qs:
            best_score, img_name, items, stats = max(by_q[q], key=lambda x: x[0])
            if img_name not in zip_by_base:
                raise KeyError(f"Missing {img_name} inside {images_zip}")
            zmember = zip_by_base[img_name]
            img_bytes = zf.read(zmember)

            lines = order_lines(items)
            text = "\n".join(lines)
            if any(unicodedata.category(ch) == "Co" for ch in text):
                raise ValueError(f"PUA codepoint found in {img_name}")
            if "\ufffd" in text:
                raise ValueError(f"U+FFFD found in {img_name}")
            text_bytes = text.encode("utf-8")

            stem = Path(img_name).stem.lower().replace("_", "-")
            page_id = f"adv-{stem}"
            dst_img = pages_dir / f"{SOURCE}__{page_id}.jpg"
            dst_txt = pages_dir / f"{SOURCE}__{page_id}.txt"
            dst_img.write_bytes(img_bytes)
            dst_txt.write_bytes(text_bytes)

            with Image.open(dst_img) as im:
                w, h = im.size

            img_sha = sha256(img_bytes).hexdigest()
            txt_sha = sha256(text_bytes).hexdigest()
            pair_digest_parts.append(f"{page_id}:{img_sha}:{txt_sha}")
            truth_digest_parts.append(f"{page_id}:{txt_sha}")
            total_lines += len(lines)
            total_chars += len(text)
            total_hw_chars += stats["hw_chars"]
            total_hw_items += stats["hw_items"]

            rec = dict(FIELDS)
            rec.update(
                {
                    "page_id": page_id,
                    "source_page": f"ADV questionnaire {q.upper()}, {img_name} (test split)",
                    "source_work": f"Atlas der deutschen Volkskunde (ADV) 1930s questionnaire {q.upper()}",
                    "source_filename": zmember,
                    "document_date": "c. 1930–1935",
                    "item_url": f"{RECORD_URL}#{img_name}",
                    "image_url": f"{IMAGES_URL}#{zmember}",
                    "reference_url": f"{LS_URL}#{img_name}",
                    "image_sha256": img_sha,
                    "truth_sha256": txt_sha,
                    "truth_chars": len(text),
                    "truth_lines": len(lines),
                    "hw_items": stats["hw_items"],
                    "hw_chars": stats["hw_chars"],
                    "width": w,
                    "height": h,
                }
            )
            rows.append(rec)

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )

    pair_draw_sha256 = sha256("\n".join(pair_digest_parts).encode("utf-8")).hexdigest()
    truth_draw_sha256 = sha256("\n".join(truth_digest_parts).encode("utf-8")).hexdigest()
    summary = {
        "stratum": STRATUM,
        "pages": len(rows),
        "lines": total_lines,
        "chars": total_chars,
        "hw_items": total_hw_items,
        "hw_chars": total_hw_chars,
        "pair_draw_sha256": pair_draw_sha256,
        "truth_draw_sha256": truth_draw_sha256,
        "pairs_path": str(pairs_path),
    }
    (stage_dir / "stage-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/adv-forms-20682016"),
    )
    parser.add_argument(
        "--stage-dir",
        type=Path,
        default=Path("/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/adv-forms-20682016/stage-v1"),
    )
    parser.add_argument("--split-zip", type=Path, default=Path("/tmp/adv-forms/split.zip"))
    parser.add_argument("--ls-json", type=Path, default=None)
    parser.add_argument("--images-zip", type=Path, default=None)
    args = parser.parse_args()

    ls_json = args.ls_json or (args.cache_dir / "content")
    if not ls_json.exists():
        ls_json = args.cache_dir / "ADV-FORMS_ls.json"
    images_zip = args.images_zip or (args.cache_dir / "content_1")
    if not images_zip.exists():
        images_zip = args.cache_dir / "ADV-FORMS_images.zip"

    summary = stage(args.cache_dir, args.stage_dir, args.split_zip, ls_json, images_zip)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
