#!/usr/bin/env python3
"""Self-contained Honkoku line-level OCR runner for `honkoku-ocr-ext` Colab packs (W52.bench-lang-script-expand).

Pairs the pinned RTMDet-S kuzushiji line detector (`nakamura196/ndl-koten-ocr-web-models`,
`rtmdet-s-1280x1280.onnx`, CC BY 4.0) with the pinned `yuta1984/honkoku-ocr` line-level
vision-encoder-decoder recognizer (CC BY-SA 4.0) on full-page vertical Japanese images.

Writes `<slug>.json` and `status.json` in the exact schema expected by `ext_colab_score.py`.

Usage:
  honkoku_ocr_ext_run.py --pack /path/to/pack --out /path/to/results
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable

DET_MEAN = (123.675, 116.28, 103.53)
DET_STD = (58.395, 57.12, 57.375)
DET_PAD_VALUE = 114
DET_INPUT_SIZE = 1280

TAG_RE = re.compile(r"<[^>]+>")
CTRL_TOKENS = ("<PAD>", "<UNK>", "<CLS>", "<SEP>", "<MASK>")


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


def decode_markup(tok: Any, seq: Any) -> str:
    """Decode Honkoku sequence keeping markup tags while removing control tokens.

    Matches `yuta1984/honkoku-ocr/examples/infer_pytorch.py` exactly: structural tags
    such as `<ruby>` are registered as special tokens so `skip_special_tokens=True`
    would silently drop them.
    """
    s = tok.decode(seq, skip_special_tokens=False)
    for t in CTRL_TOKENS:
        s = s.replace(t, "")
    return s.strip()


def plain_text(markup: str) -> str:
    """Strip markup tags (`<ruby>`, `<rt>`, `<OKURI>`, `<WARI_SEP>`, ...) to body text."""
    return TAG_RE.sub("", markup).replace("<WARI_SEP>", "")


def nms_boxes(boxes: list[tuple[float, float, float, float, float]], iou_thr: float = 0.4) -> list[tuple[float, float, float, float, float]]:
    """Pure-Python greedy NMS over `(x1, y1, x2, y2, score)` boxes."""
    ordered = sorted(boxes, key=lambda b: b[4], reverse=True)
    kept: list[tuple[float, float, float, float, float]] = []
    for cand in ordered:
        cx1, cy1, cx2, cy2, _ = cand
        c_area = max(0.0, cx2 - cx1) * max(0.0, cy2 - cy1)
        if c_area <= 0.0:
            continue
        drop = False
        for k in kept:
            kx1, ky1, kx2, ky2, _ = k
            ix1 = max(cx1, kx1)
            iy1 = max(cy1, ky1)
            ix2 = min(cx2, kx2)
            iy2 = min(cy2, ky2)
            inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
            if inter <= 0.0:
                continue
            k_area = max(0.0, kx2 - kx1) * max(0.0, ky2 - ky1)
            union = c_area + k_area - inter
            if union > 0.0 and (inter / union) > iou_thr:
                drop = True
                break
        if not drop:
            kept.append(cand)
    return kept


def sort_vertical_rtl(
    boxes: list[tuple[float, float, float, float, float]],
    *,
    col_overlap_ratio: float = 0.5,
) -> list[tuple[float, float, float, float, float]]:
    """Order vertical Japanese line boxes right-to-left by column, then top-to-bottom within a column."""
    if not boxes:
        return []
    ordered_by_x = sorted(boxes, key=lambda b: -((b[0] + b[2]) * 0.5))
    columns: list[list[tuple[float, float, float, float, float]]] = []
    for box in ordered_by_x:
        bx1, _, bx2, _, _ = box
        bw = max(1.0, bx2 - bx1)
        placed = False
        for col in columns:
            cx1 = sum(b[0] for b in col) / len(col)
            cx2 = sum(b[2] for b in col) / len(col)
            cw = max(1.0, cx2 - cx1)
            overlap = max(0.0, min(bx2, cx2) - max(bx1, cx1))
            if overlap / min(bw, cw) >= col_overlap_ratio:
                col.append(box)
                placed = True
                break
        if not placed:
            columns.append([box])
    # Sort columns right-to-left by mean x-center, and lines top-to-bottom inside each column.
    columns.sort(key=lambda col: -(sum((b[0] + b[2]) * 0.5 for b in col) / len(col)))
    out: list[tuple[float, float, float, float, float]] = []
    for col in columns:
        col.sort(key=lambda b: (b[1], -(b[0] + b[2]) * 0.5))
        out.extend(col)
    return out


def resolve_det_input_size(entry: dict[str, Any], input_shape: Any = None) -> int:
    """Resolve square RTMDet input size, preferring concrete ONNX input dims over stale config."""
    configured = int(entry.get("det_input_size", DET_INPUT_SIZE))
    if isinstance(input_shape, (list, tuple)) and len(input_shape) >= 4:
        h, w = input_shape[2], input_shape[3]
        if isinstance(h, int) and isinstance(w, int) and h > 0 and w > 0:
            if h != w:
                raise ValueError(f"Expected square ONNX detector input, got {(h, w)}")
            if h != configured:
                print(
                    f"[honkoku-ocr] ONNX detector expects {h}x{w}; overriding configured det_input_size={configured}",
                    file=sys.stderr,
                )
            return h
    return configured


def compute_letterbox_params(width: int, height: int, target: int = DET_INPUT_SIZE) -> tuple[int, int, float]:
    """Return `(new_w, new_h, scale)` fitting `(width, height)` inside `target x target`."""
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid image size: {(width, height)}")
    scale = min(target / float(width), target / float(height))
    new_w = max(1, min(target, int(round(width * scale))))
    new_h = max(1, min(target, int(round(height * scale))))
    return new_w, new_h, scale


def rescale_and_clip_box(
    box: tuple[float, float, float, float, float],
    scale: float,
    img_w: int,
    img_h: int,
    pad_px: int = 2,
) -> tuple[float, float, float, float, float] | None:
    """Map a letterbox-space `(x1, y1, x2, y2, score)` back to original image pixels."""
    x1, y1, x2, y2, score = box
    rx1 = max(0.0, min(float(img_w), (x1 / scale) - pad_px))
    ry1 = max(0.0, min(float(img_h), (y1 / scale) - pad_px))
    rx2 = max(0.0, min(float(img_w), (x2 / scale) + pad_px))
    ry2 = max(0.0, min(float(img_h), (y2 / scale) + pad_px))
    if rx2 - rx1 < 2.0 or ry2 - ry1 < 2.0:
        return None
    return (rx1, ry1, rx2, ry2, float(score))


def preprocess_det_image(image: Any, target: int = DET_INPUT_SIZE) -> tuple[Any, float]:
    """Letterbox-pad top-left with gray 114 and normalize with ImageNet RGB mean/std."""
    import numpy as np  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415

    rgb = image.convert("RGB")
    new_w, new_h, scale = compute_letterbox_params(rgb.width, rgb.height, target)
    resized = rgb.resize((new_w, new_h), Image.BILINEAR)
    canvas = Image.new("RGB", (target, target), (DET_PAD_VALUE, DET_PAD_VALUE, DET_PAD_VALUE))
    canvas.paste(resized, (0, 0))
    arr = np.asarray(canvas, dtype=np.float32)
    mean = np.asarray(DET_MEAN, dtype=np.float32)
    std = np.asarray(DET_STD, dtype=np.float32)
    arr = (arr - mean) / std
    chw = arr.transpose(2, 0, 1)[None, ...]
    return chw, scale


def parse_det_outputs(
    outputs: list[Any],
    *,
    score_thr: float = 0.3,
    line_class_ids: set[int] | None = None,
) -> list[tuple[float, float, float, float, float]]:
    """Parse MMDeploy `(dets, labels)` or single `(1, N, 5+C)` outputs into `(x1, y1, x2, y2, score)`."""
    import numpy as np  # noqa: PLC0415

    if not outputs:
        return []
    dets = np.asarray(outputs[0])
    if dets.ndim == 3:
        dets = dets[0]
    labels = np.asarray(outputs[1])[0] if len(outputs) >= 2 else None
    results: list[tuple[float, float, float, float, float]] = []
    for i in range(dets.shape[0]):
        row = dets[i]
        if row.shape[0] < 5:
            continue
        score = float(row[4])
        if score < score_thr:
            continue
        if labels is not None and line_class_ids is not None:
            cls_id = int(labels[i])
            if cls_id not in line_class_ids:
                continue
        x1, y1, x2, y2 = float(row[0]), float(row[1]), float(row[2]), float(row[3])
        if x2 <= x1 or y2 <= y1:
            continue
        results.append((x1, y1, x2, y2, score))
    return results


def _installed_version(pkg: str) -> str | None:
    try:
        return importlib.metadata.version(pkg)
    except importlib.metadata.PackageNotFoundError:
        return None


def _default_pipeline_factory(entry: dict[str, Any]) -> tuple[Callable[[Any], list[Any]], Callable[[list[Any]], list[str]], str]:
    import onnxruntime as ort  # noqa: PLC0415
    import torch  # noqa: PLC0415
    from huggingface_hub import hf_hub_download, snapshot_download  # noqa: PLC0415
    from transformers import AutoImageProcessor, AutoModel, AutoTokenizer  # noqa: PLC0415

    key = entry.get("key", "honkoku-ocr")
    det_repo = entry["detector_repo"]
    det_rev = entry["detector_ref"]
    det_file = entry["detector_file"]
    print(f"[{key}] downloading detector {det_repo}@{det_rev}:{det_file}", flush=True)
    det_path = Path(hf_hub_download(repo_id=det_repo, filename=det_file, revision=det_rev))
    expected_det_sha = entry.get("detector_sha256")
    if expected_det_sha:
        actual_det_sha = sha256_file(det_path)
        if actual_det_sha != expected_det_sha:
            raise RuntimeError(f"Detector SHA-256 mismatch: expected {expected_det_sha}, got {actual_det_sha}")

    providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
    available = ort.get_available_providers()
    ort_providers = [p for p in providers if p in available] or ["CPUExecutionProvider"]
    print(f"[{key}] creating ONNX detector session providers={ort_providers}", flush=True)
    det_sess = ort.InferenceSession(str(det_path), providers=ort_providers)
    det_input = det_sess.get_inputs()[0]
    det_input_name = det_input.name
    score_thr = float(entry.get("det_score_threshold", 0.3))
    nms_thr = float(entry.get("det_nms_threshold", 0.4))
    max_det = int(entry.get("det_max_detections", 100))
    raw_cls = entry.get("det_line_class_ids")
    line_class_ids = {int(c) for c in raw_cls} if raw_cls is not None else None
    input_size = resolve_det_input_size(entry, getattr(det_input, "shape", None))

    def detect_crops(image: Any) -> list[Any]:
        inp, scale = preprocess_det_image(image, target=input_size)
        outputs = det_sess.run(None, {det_input_name: inp})
        raw_boxes = parse_det_outputs(outputs, score_thr=score_thr, line_class_ids=line_class_ids)
        kept = nms_boxes(raw_boxes, iou_thr=nms_thr)[:max_det]
        rescaled: list[tuple[float, float, float, float, float]] = []
        for b in kept:
            rb = rescale_and_clip_box(b, scale, image.width, image.height)
            if rb is not None:
                rescaled.append(rb)
        ordered = sort_vertical_rtl(rescaled)
        crops: list[Any] = []
        for x1, y1, x2, y2, _ in ordered:
            crops.append(image.crop((int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2)))))
        return crops

    model_id = entry["model"]
    revision = entry["ref"]
    print(f"[{key}] downloading model {model_id}@{revision}", flush=True)
    local_dir = snapshot_download(repo_id=model_id, revision=revision)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[{key}] loading model onto device={device}", flush=True)
    tok = AutoTokenizer.from_pretrained(local_dir)
    proc = AutoImageProcessor.from_pretrained(local_dir, trust_remote_code=True)
    model = AutoModel.from_pretrained(local_dir, trust_remote_code=True).to(device).eval()
    print(f"[{key}] pipeline ready on device={device}", flush=True)
    batch_size = max(1, int(entry.get("line_batch_size", 8)))

    def recognize_lines(crops: list[Any]) -> list[str]:
        if not crops:
            return []
        texts: list[str] = []
        for start in range(0, len(crops), batch_size):
            chunk = crops[start : start + batch_size]
            pv = proc(chunk, return_tensors="pt").pixel_values.to(device)
            with torch.no_grad():
                ids = model.generate(pv)
            for seq in ids:
                markup = decode_markup(tok, seq)
                cleaned = plain_text(markup).strip()
                if cleaned:
                    texts.append(cleaned)
        return texts

    return detect_crops, recognize_lines, revision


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
    prompt_tag = f"honkoku-lines:{entry.get('detector_file', 'rtmdet-s-1280x1280.onnx')}"
    payload: dict[str, Any] = {
        "state": state,
        "counts": counts,
        "load_s": round(load_s, 3),
        "wall_s": round(wall_s, 3),
        "settings": {
            "model": entry["model"],
            "revision": revision,
            "adapter": entry.get("adapter") or "honkoku",
            "greedy": False,
            "max_new_tokens": 0,
            "prompt_sha256": hashlib.sha256(prompt_tag.encode("utf-8")).hexdigest(),
            "versions": {
                "onnxruntime": _installed_version("onnxruntime"),
                "torch": _installed_version("torch"),
                "transformers": _installed_version("transformers"),
                "vllm": None,
            },
            "settings": {
                "engine": {
                    "max_model_len": 2048,
                    "detector_repo": entry.get("detector_repo"),
                    "detector_ref": entry.get("detector_ref"),
                    "detector_file": entry.get("detector_file"),
                    "det_score_threshold": entry.get("det_score_threshold", 0.3),
                    "det_nms_threshold": entry.get("det_nms_threshold", 0.4),
                },
                "reduce": entry.get("reduce") or "honkoku-rtmdet-lines",
            },
        },
    }
    if terminal is not None:
        payload["terminal"] = terminal
    if detail:
        payload["detail"] = detail
    return payload


def run_candidate(
    entry: dict[str, Any],
    pack_dir: Path,
    out_dir: Path,
    *,
    pipeline_factory: Callable[[dict[str, Any]], tuple[Callable[[Any], list[Any]], Callable[[list[Any]], list[str]], str]] = _default_pipeline_factory,
    image_loader: Callable[[Path], Any] = _default_image_loader,
) -> int:
    key = entry["key"]
    cand_out = out_dir / "ext" / key
    res_dir = cand_out / "results" / "ocr" / key
    res_dir.mkdir(parents=True, exist_ok=True)
    status_path = cand_out / "status.json"

    manifest_rows = load_jsonl(pack_dir / "ext_manifest.jsonl")
    pilot_path = pack_dir / "pilot3.jsonl"
    pilot_rows = load_jsonl(pilot_path) if pilot_path.is_file() else manifest_rows[:3]
    pilot_slugs = {slug_for_row(r) for r in pilot_rows}
    ordered_rows = [r for r in manifest_rows if slug_for_row(r) in pilot_slugs] + [
        r for r in manifest_rows if slug_for_row(r) not in pilot_slugs
    ]

    counts = {"ok": 0, "cap": 0, "error": 0, "pilot_passed": 0}
    status_path.write_text(
        json.dumps(
            _build_status(entry, str(entry.get("ref") or ""), "loading", load_s=0.0, wall_s=0.0, counts=counts),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    t_load = time.monotonic()
    detect_crops, recognize_lines, resolved_rev = pipeline_factory(entry)
    load_s = time.monotonic() - t_load

    pilot_ok = 0
    pilot_done = 0
    pilot_min_ok = int(entry.get("pilot_min_ok", 1))
    t_wall = time.monotonic()

    status_path.write_text(
        json.dumps(
            _build_status(entry, resolved_rev, "pilot", load_s=load_s, wall_s=0.0, counts=counts),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    total_rows = len(ordered_rows)
    for idx, row in enumerate(ordered_rows, 1):
        slug = slug_for_row(row)
        res_path = res_dir / f"{slug}.json"
        expected_sha = row.get("sha256") or row.get("image_sha256")
        rec = json.loads(res_path.read_text(encoding="utf-8")) if res_path.is_file() else {}
        if not expected_sha or rec.get("sha256") != expected_sha or rec.get("status") not in ("ok", "cap", "error"):
            img_path = pack_dir / row["image"]
            actual_sha = sha256_file(img_path)
            if expected_sha and actual_sha != expected_sha:
                raise RuntimeError(f"Image SHA-256 mismatch for {slug}: {img_path}")

            t0 = time.monotonic()
            try:
                image = image_loader(img_path)
                crops = detect_crops(image)
                lines = recognize_lines(crops)
                raw = "\n".join(line for line in lines if line.strip())
                status = "ok"
                error_msg = None
                n_lines = len(lines)
                n_crops = len(crops)
            except Exception as exc:  # noqa: BLE001
                raw = ""
                status = "error"
                error_msg = f"{type(exc).__name__}: {exc}"
                n_lines = 0
                n_crops = 0
            elapsed = round(time.monotonic() - t0, 3)

            rec: dict[str, Any] = {
                "slug": slug,
                "stratum": row["stratum"],
                "page_id": row.get("page_id") or slug.partition("__")[2] or slug,
                "sha256": actual_sha,
                "status": status,
                "raw": raw,
                "seconds": elapsed,
                "wall_s": elapsed,
                "tokens": n_lines,
                "line_crops": n_crops,
            }
            if error_msg:
                rec["error"] = error_msg
            res_path.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(
                f"[{key}] {idx}/{total_rows} {slug} {status} ({elapsed}s, {n_crops} crops, {n_lines} lines)",
                flush=True,
            )

        status = rec["status"]
        counts[status] += 1

        if slug in pilot_slugs:
            pilot_done += 1
            if status == "ok" and rec["raw"].strip():
                pilot_ok += 1
            if pilot_done == len(pilot_slugs):
                counts["pilot_passed"] = pilot_ok
                if pilot_ok < pilot_min_ok:
                    status_path.write_text(
                        json.dumps(
                            _build_status(
                                entry,
                                resolved_rev,
                                "failed",
                                load_s=load_s,
                                wall_s=time.monotonic() - t_wall,
                                counts=counts,
                                terminal=1,
                                detail=f"Pilot gate failed: {pilot_ok}/{len(pilot_slugs)} non-empty ok (< {pilot_min_ok})",
                            ),
                            indent=2,
                        )
                        + "\n",
                        encoding="utf-8",
                    )
                    return 1
                status_path.write_text(
                    json.dumps(
                        _build_status(
                            entry,
                            resolved_rev,
                            "full",
                            load_s=load_s,
                            wall_s=time.monotonic() - t_wall,
                            counts=counts,
                        ),
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )

    counts["pilot_passed"] = pilot_ok
    final_state = "done" if counts.get("error", 0) == 0 else "done_with_errors"
    status_path.write_text(
        json.dumps(
            _build_status(
                entry,
                resolved_rev,
                final_state,
                load_s=load_s,
                wall_s=time.monotonic() - t_wall,
                counts=counts,
                terminal=len(manifest_rows),
            ),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"[{key}] {final_state}: {counts}", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)

    cands = json.loads((args.pack / "candidates.json").read_text(encoding="utf-8"))
    if not isinstance(cands, list) or not cands:
        raise RuntimeError("candidates.json must be a non-empty list")

    overall_rc = 0
    for entry in cands:
        rc = run_candidate(entry, args.pack, args.out)
        if rc != 0:
            overall_rc = rc
    return overall_rc


if __name__ == "__main__":
    raise SystemExit(main())
