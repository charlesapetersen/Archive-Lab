#!/usr/bin/env python3
"""Self-contained Surya line-level OCR runner for `surya-ocr-ext` Colab packs (W52.bench-lang-script-expand).

Executes a single pinned Surya recognition checkpoint (e.g. `kiyam/surya-fidel-hhd-ethiopic`)
paired with Surya's `DetectionPredictor` on full-page images, writing `<slug>.json` and
`status.json` in the exact schema expected by `ext_colab_score.py`.

Usage:
  surya_ocr_ext_run.py --pack /path/to/pack --out /path/to/results
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def slug_for_row(row: dict[str, Any]) -> str:
    if row.get("id"):
        return str(row["id"])
    if row.get("slug"):
        return str(row["slug"])
    return f"{row['stratum']}-{row['page_id']}"


def expected_image_sha(row: dict[str, Any]) -> str | None:
    return row.get("sha256") or row.get("image_sha256")


def sort_and_join_lines(text_lines: list[Any]) -> tuple[str, int]:
    """Sort Surya `text_lines` top-to-bottom (bbox y1, then x1) and join non-empty lines with newlines."""
    ordered = []
    for line in text_lines or []:
        bbox = getattr(line, "bbox", None)
        if bbox is None and isinstance(line, dict):
            bbox = line.get("bbox")
        text = getattr(line, "text", None)
        if text is None and isinstance(line, dict):
            text = line.get("text")
        y1 = float(bbox[1]) if bbox and len(bbox) >= 2 else 0.0
        x1 = float(bbox[0]) if bbox and len(bbox) >= 1 else 0.0
        cleaned = str(text or "").strip()
        if cleaned:
            ordered.append((y1, x1, cleaned))
    ordered.sort(key=lambda item: (item[0], item[1]))
    return "\n".join(item[2] for item in ordered), len(ordered)


def _installed_version(pkg: str) -> str | None:
    try:
        return importlib.metadata.version(pkg)
    except importlib.metadata.PackageNotFoundError:
        return None


def _default_predictor_factory(entry: dict[str, Any]) -> tuple[Any, Any, str]:
    from huggingface_hub import snapshot_download  # noqa: PLC0415
    from surya.detection import DetectionPredictor  # noqa: PLC0415
    from surya.recognition import RecognitionPredictor  # noqa: PLC0415

    model_id = entry["model"]
    revision = entry["ref"]
    local_dir = snapshot_download(repo_id=model_id, revision=revision)
    det_predictor = DetectionPredictor()
    rec_predictor = RecognitionPredictor(checkpoint=local_dir)
    return det_predictor, rec_predictor, revision


def _default_image_loader(path: Path) -> Any:
    from PIL import Image  # noqa: PLC0415

    return Image.open(path).convert("RGB")


def _build_status(
    entry: dict[str, Any],
    revision: str,
    state: str,
    *,
    load_s: float,
    wall_s: float,
    counts: dict[str, int],
    terminal: int | None = None,
    detail: str | None = None,
) -> dict[str, Any]:
    langs = list(entry.get("langs") or ["am"])
    prompt_tag = f"surya-lines:{','.join(langs)}"
    payload: dict[str, Any] = {
        "state": state,
        "counts": counts,
        "load_s": round(load_s, 3),
        "wall_s": round(wall_s, 3),
        "settings": {
            "model": entry["model"],
            "revision": revision,
            "adapter": entry.get("adapter") or "surya",
            "greedy": True,
            "max_new_tokens": 0,
            "prompt_sha256": hashlib.sha256(prompt_tag.encode("utf-8")).hexdigest(),
            "versions": {
                "surya-ocr": _installed_version("surya-ocr"),
                "torch": _installed_version("torch"),
                "transformers": _installed_version("transformers"),
                "vllm": None,
            },
            "settings": {
                "engine": {"max_model_len": 1024, "langs": langs},
                "reduce": entry.get("reduce") or "surya-lines",
            },
        },
    }
    if terminal is not None:
        payload["terminal"] = terminal
    if detail:
        payload["detail"] = detail
    return payload


def _resolve_image_path(pack_dir: Path, row: dict[str, Any]) -> Path:
    rel = str(row.get("image") or row.get("image_rel") or "").strip()
    p = Path(rel)
    if p.is_absolute():
        return p
    return (pack_dir / p).resolve()


def _run_page(
    row: dict[str, Any],
    img_path: Path,
    det_predictor: Any,
    rec_predictor: Any,
    langs: list[str],
    image_loader: Callable[[Path], Any],
) -> dict[str, Any]:
    sl = slug_for_row(row)
    expected_sha = expected_image_sha(row)
    actual_sha = sha256_file(img_path)
    if expected_sha and actual_sha != expected_sha:
        raise ValueError(f"Image SHA-256 mismatch for {sl}: expected {expected_sha}, got {actual_sha}")

    t0 = time.monotonic()
    try:
        img = image_loader(img_path)
        preds = rec_predictor([img], [langs], det_predictor=det_predictor)
        page_pred = preds[0] if preds else None
        text_lines = getattr(page_pred, "text_lines", None)
        if text_lines is None and isinstance(page_pred, dict):
            text_lines = page_pred.get("text_lines")
        raw, line_count = sort_and_join_lines(text_lines or [])
        status = "ok"
        error = None
    except Exception as exc:  # noqa: BLE001
        raw = ""
        line_count = 0
        status = "error"
        error = f"{type(exc).__name__}: {exc}"
    wall_s = time.monotonic() - t0
    rec: dict[str, Any] = {
        "slug": sl,
        "stratum": row["stratum"],
        "page_id": row.get("page_id") or sl.partition("__")[2] or sl,
        "sha256": actual_sha,
        "status": status,
        "raw": raw,
        "line_count": line_count,
        "wall_s": round(wall_s, 3),
    }
    if error:
        rec["error"] = error
    return rec


def run_candidate(
    pack_dir: Path,
    out_dir: Path,
    entry: dict[str, Any],
    *,
    predictor_factory: Callable[[dict[str, Any]], tuple[Any, Any, str]] = _default_predictor_factory,
    image_loader: Callable[[Path], Any] = _default_image_loader,
) -> dict[str, Any]:
    key = entry["key"]
    manifest_rows = load_jsonl(pack_dir / "ext_manifest.jsonl")
    pilot_path = pack_dir / "pilot3.jsonl"
    pilot_rows = load_jsonl(pilot_path) if pilot_path.is_file() else manifest_rows[:3]
    langs = list(entry.get("langs") or ["am"])
    pilot_min_ok = int(entry.get("pilot_min_ok", 1))

    cand_dir = out_dir / "ext" / key
    res_dir = cand_dir / "results" / "ocr" / key
    pilot_dir = cand_dir / "pilot"
    res_dir.mkdir(parents=True, exist_ok=True)
    pilot_dir.mkdir(parents=True, exist_ok=True)
    status_path = cand_dir / "status.json"

    t_load0 = time.monotonic()
    det_predictor, rec_predictor, revision = predictor_factory(entry)
    load_s = time.monotonic() - t_load0

    # 3-page pilot gate (fail fast before running the full manifest).
    pilot_ok = 0
    for row in pilot_rows:
        sl = slug_for_row(row)
        pfile = pilot_dir / f"{sl}.json"
        if pfile.is_file():
            existing = json.loads(pfile.read_text(encoding="utf-8"))
            expected_sha = expected_image_sha(row)
            if expected_sha and existing.get("sha256") == expected_sha:
                if existing.get("status") == "ok" and (existing.get("raw") or "").strip():
                    pilot_ok += 1
                continue
        rec = _run_page(row, _resolve_image_path(pack_dir, row), det_predictor, rec_predictor, langs, image_loader)
        pfile.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if rec["status"] == "ok" and rec["raw"].strip():
            pilot_ok += 1

    if pilot_ok < pilot_min_ok:
        detail = f"Pilot failed ({pilot_ok}/{len(pilot_rows)} pilot pages answered, {pilot_min_ok} needed); no full run"
        status = _build_status(
            entry,
            revision,
            "PILOT_FAILED",
            load_s=load_s,
            wall_s=0.0,
            counts={"ok": 0, "error": 0, "pilot_ok": pilot_ok},
            detail=detail,
        )
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return status

    # Full run with resume support.
    t_run0 = time.monotonic()
    counts = {"ok": 0, "error": 0}
    for row in manifest_rows:
        sl = slug_for_row(row)
        rfile = res_dir / f"{sl}.json"
        if rfile.is_file():
            existing = json.loads(rfile.read_text(encoding="utf-8"))
            expected_sha = expected_image_sha(row)
            if expected_sha and existing.get("sha256") == expected_sha and existing.get("status") in ("ok", "error"):
                counts[existing["status"]] = counts.get(existing["status"], 0) + 1
                continue
        rec = _run_page(row, _resolve_image_path(pack_dir, row), det_predictor, rec_predictor, langs, image_loader)
        rfile.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        counts[rec["status"]] = counts.get(rec["status"], 0) + 1

    wall_s = time.monotonic() - t_run0
    status = _build_status(
        entry,
        revision,
        "COMPLETED",
        load_s=load_s,
        wall_s=wall_s,
        counts=counts,
        terminal=len(manifest_rows),
    )
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return status


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", type=Path, required=True, help="Input pack directory")
    ap.add_argument("--out", type=Path, required=True, help="Output results directory")
    args = ap.parse_args(argv)

    cands = json.loads((args.pack / "candidates.json").read_text(encoding="utf-8"))
    if not cands:
        print("No candidates found in candidates.json", file=sys.stderr)
        return 2

    failed = []
    for entry in cands:
        print(f"=== Running surya-ocr-ext candidate {entry['key']} ({entry['model']}) ===", flush=True)
        status = run_candidate(args.pack, args.out, entry)
        print(f"Candidate {entry['key']} state={status['state']} counts={status['counts']}", flush=True)
        if status["state"] != "COMPLETED":
            failed.append(entry["key"])

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
