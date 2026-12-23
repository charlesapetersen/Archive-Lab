#!/usr/bin/env python3
"""Self-contained Calamari line-level OCR runner for `calamari-ocr-ext` Colab packs (W52.bench-lang-script-expand).

Downloads the pinned 5-fold `CopticScriptorium/OCR` (`models/coptic-all`) Calamari v2/tfaip
voting ensemble directly from `raw.githubusercontent.com/<repo>/<commit>/<subdir>/<file>`,
verifies exact byte size and Git blob SHA-1 on every file, installs `calamari-ocr` +
`tensorflow<2.16` into an isolated venv (`/content/venvs/calamari` so warm Colab VMs are
never mutated), segments page scans into ordered line crops using a pure-NumPy/Pillow
projection segmenter (supporting 1- and 2-column pages), and runs `calamari-predict`.

Writes `<slug>.json` and `status.json` in the exact schema expected by `ext_colab_score.py`.

Usage:
  calamari_ocr_ext_run.py --pack /path/to/pack --out /path/to/results
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob_sha1_file(path: Path) -> str:
    """Compute the Git blob SHA-1 (`sha1('blob <len>\\0' + data)`) of a local file."""
    size = path.stat().st_size
    h = hashlib.sha1()
    h.update(f"blob {size}\0".encode("ascii"))
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def page_id_for_row(row: dict[str, Any]) -> str:
    if row.get("page_id"):
        return str(row["page_id"])
    return str(row["id"])


def sha256_for_row(row: dict[str, Any]) -> str | None:
    val = row.get("image_sha256") or row.get("sha256")
    return str(val) if val else None


def slug_for_row(row: dict[str, Any]) -> str:
    if row.get("slug"):
        return str(row["slug"])
    if row.get("page_id"):
        return f"{row['stratum']}-{row['page_id']}"
    return str(row["id"])


def verify_model_file(path: Path, expected_size: int, expected_git_sha1: str) -> None:
    if not path.is_file():
        raise RuntimeError(f"Missing model file: {path}")
    actual_size = path.stat().st_size
    if expected_size and actual_size != expected_size:
        raise RuntimeError(f"Size mismatch for {path.name}: got {actual_size}, expected {expected_size}")
    if expected_git_sha1:
        actual_sha = git_blob_sha1_file(path)
        if actual_sha != expected_git_sha1:
            raise RuntimeError(f"Git blob SHA-1 mismatch for {path.name}: got {actual_sha}, expected {expected_git_sha1}")


def download_pinned_ensemble(entry: dict[str, Any], dest_dir: Path) -> list[Path]:
    """Download all pinned ensemble files from GitHub raw URLs and verify size + Git blob SHA-1.

    Returns the sorted list of `.ckpt.json` checkpoint stems (without `.json`) for `calamari-predict`.
    """
    repo = str(entry["model"]).strip()
    ref = str(entry["ref"]).strip()
    expected_ref = str(entry.get("expected_sha") or ref).strip()
    if ref != expected_ref:
        raise RuntimeError(f"Ref mismatch: {ref} != {expected_ref}")
    subdir = str(entry.get("model_subdir") or "").strip("/")
    files = list(entry.get("files") or [])
    if not files:
        raise RuntimeError("Candidate entry must declare a non-empty 'files' list")

    weight_limit = int(entry.get("weight_limit_bytes") or 0)
    total_expected = sum(int(f.get("size") or 0) for f in files)
    if weight_limit and total_expected > weight_limit:
        raise RuntimeError(f"Ensemble size {total_expected} exceeds weight_limit_bytes {weight_limit}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    for spec in files:
        name = str(spec["name"]).strip()
        size = int(spec.get("size") or 0)
        git_sha1 = str(spec.get("git_sha1") or "").strip()
        target = dest_dir / name
        if target.is_file():
            try:
                verify_model_file(target, size, git_sha1)
                continue
            except RuntimeError:
                target.unlink(missing_ok=True)

        url = f"https://raw.githubusercontent.com/{repo}/{ref}/{subdir}/{name}" if subdir else f"https://raw.githubusercontent.com/{repo}/{ref}/{name}"
        tmp = target.with_suffix(target.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as resp, tmp.open("wb") as out_fh:  # noqa: S310
            shutil.copyfileobj(resp, out_fh)
        verify_model_file(tmp, size, git_sha1)
        tmp.replace(target)

    ckpts = sorted(dest_dir / f["name"][:-5] for f in files if str(f["name"]).endswith(".ckpt.json"))
    if not ckpts:
        raise RuntimeError(f"No .ckpt.json files found in {dest_dir}")
    return ckpts


def ensure_calamari_venv(entry: dict[str, Any]) -> Path:
    """Create/reuse an isolated venv for Calamari + TF<2.16 and return path to `calamari-predict`."""
    venv_dir = Path(os.environ.get("CALAMARI_VENV") or entry.get("venv_dir") or "/content/venvs/calamari")
    predict_bin = venv_dir / "bin" / "calamari-predict"
    if predict_bin.is_file():
        return predict_bin

    pip_specs = [str(p).strip() for p in (entry.get("pip") or []) if str(p).strip()]
    if not pip_specs:
        pip_specs = ["calamari-ocr==2.3.1", "tensorflow>=2.12,<2.16", "pillow", "numpy"]

    venv_dir.parent.mkdir(parents=True, exist_ok=True)
    uv = shutil.which("uv")
    if not uv:
        print("[calamari] uv not found; installing uv to provision Python 3.11 for TF<2.16", flush=True)
        subprocess.call([sys.executable, "-m", "pip", "install", "-q", "uv"])
        uv = shutil.which("uv")
    errors: list[str] = []
    if uv:
        for pyver in ("3.11", "3.10", "3.9"):
            if venv_dir.exists():
                shutil.rmtree(venv_dir, ignore_errors=True)
            vproc = subprocess.run(
                [uv, "venv", "--python", pyver, str(venv_dir)],
                capture_output=True,
                text=True,
            )
            if vproc.returncode != 0:
                errors.append(f"uv venv {pyver} rc={vproc.returncode}: {(vproc.stderr or vproc.stdout).strip()[-300:]}")
                continue
            iproc = subprocess.run(
                [uv, "pip", "install", "--python", str(venv_dir / "bin" / "python"), *pip_specs],
                capture_output=True,
                text=True,
            )
            if iproc.returncode == 0 and predict_bin.is_file():
                print(f"[calamari] Provisioned venv with uv python {pyver}: {venv_dir}", flush=True)
                return predict_bin
            errors.append(f"uv pip {pyver} rc={iproc.returncode}: {(iproc.stderr or iproc.stdout).strip()[-500:]}")
            if venv_dir.exists():
                shutil.rmtree(venv_dir, ignore_errors=True)

    py_bin = None
    for cand in ("python3.11", "python3.10", "python3.9"):
        found = shutil.which(cand)
        if found:
            py_bin = found
            break
    if py_bin is None:
        raise RuntimeError(
            "Unable to provision Python 3.9–3.11 venv for calamari-ocr/tensorflow<2.16. "
            f"Host python={sys.version.split()[0]}. Errors: {' ; '.join(errors)}"
        )

    if venv_dir.exists():
        shutil.rmtree(venv_dir, ignore_errors=True)
    subprocess.check_call([py_bin, "-m", "venv", str(venv_dir)])
    venv_py = venv_dir / "bin" / "python"
    subprocess.check_call([str(venv_py), "-m", "pip", "install", "-q", "--upgrade", "pip"])
    subprocess.check_call([str(venv_py), "-m", "pip", "install", "-q", *pip_specs])
    if not predict_bin.is_file():
        raise RuntimeError(f"calamari-predict not found in {venv_dir}/bin after install")
    return predict_bin


def otsu_threshold(gray: Any) -> int:
    """Compute Otsu binarization threshold on a 2D uint8 grayscale NumPy array."""
    import numpy as np  # noqa: PLC0415

    hist = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    total = float(gray.size)
    if total <= 0:
        return 128
    sum_all = float(np.dot(np.arange(256, dtype=np.float64), hist))
    sum_bg = 0.0
    w_bg = 0.0
    max_var = -1.0
    best_thr = 128
    for t in range(256):
        w_bg += hist[t]
        if w_bg == 0.0:
            continue
        w_fg = total - w_bg
        if w_fg == 0.0:
            break
        sum_bg += float(t) * hist[t]
        m_bg = sum_bg / w_bg
        m_fg = (sum_all - sum_bg) / w_fg
        var_between = w_bg * w_fg * (m_bg - m_fg) ** 2
        if var_between > max_var:
            max_var = var_between
            best_thr = t
    return best_thr


def _find_runs(mask: Any, *, min_len: int = 1, max_gap: int = 0) -> list[tuple[int, int]]:
    """Return inclusive-exclusive `(start, end)` runs of True values after bridging gaps <= `max_gap`."""
    import numpy as np  # noqa: PLC0415

    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    runs: list[tuple[int, int]] = []
    start = int(idx[0])
    prev = start
    for raw in idx[1:]:
        cur = int(raw)
        if cur - prev - 1 > max_gap:
            if (prev + 1 - start) >= min_len:
                runs.append((start, prev + 1))
            start = cur
        prev = cur
    if (prev + 1 - start) >= min_len:
        runs.append((start, prev + 1))
    return runs


def clear_edge_bands(ink: Any, *, edge_frac: float = 0.10, solid_frac: float = 0.6) -> Any:
    """Blank mostly-dark rows/columns near the page edge (scan shadows), which otherwise glue a page into one line."""
    out = ink.copy()
    h, w = ink.shape
    cols = ink.mean(axis=0) > solid_frac
    rows = ink.mean(axis=1) > solid_frac
    mx, my = int(w * edge_frac), int(h * edge_frac)
    cols[mx : w - mx] = False
    rows[my : h - my] = False
    out[:, cols] = False
    out[rows, :] = False
    return out


def binarize_line(crop: Any, *, height: int = 96) -> Any:
    """Upscale a grayscale line crop and Otsu-binarize it; the OCR4all-trained ensemble reads only blank or dots on grayscale."""
    import numpy as np  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415

    gray = crop.convert("L")
    if gray.height < height:
        gray = gray.resize((max(1, round(gray.width * height / gray.height)), height), Image.LANCZOS)
    arr = np.asarray(gray, dtype=np.uint8)
    return Image.fromarray(np.where(arr <= otsu_threshold(arr), 0, 255).astype(np.uint8))


def detect_column_bounds(ink: Any, *, min_col_frac: float = 0.18) -> list[tuple[int, int]]:
    """Detect 1 or 2 vertical columns via a clear central gutter valley in ink projection."""
    h, w = ink.shape
    if w < 100 or h < 40:
        return [(0, w)]
    # Ignore narrow outer scan borders when finding column gutters.
    x0 = int(w * 0.04)
    x1 = int(w * 0.96)
    col_sum = ink[:, x0:x1].sum(axis=0)
    if col_sum.max() <= 0:
        return [(0, w)]

    mid_lo = int((x1 - x0) * 0.35)
    mid_hi = int((x1 - x0) * 0.65)
    mid_slice = col_sum[mid_lo:mid_hi]
    if mid_slice.size == 0:
        return [(0, w)]

    # Gutter threshold: <= 2% of 95th percentile ink density in the page columns.
    import numpy as np  # noqa: PLC0415

    ref_ink = float(np.percentile(col_sum[col_sum > 0], 95)) if np.any(col_sum > 0) else 0.0
    gutter_thr = max(1.0, ref_ink * 0.02)
    zero_mask = mid_slice <= gutter_thr
    min_gutter_w = max(8, int(w * 0.018))
    gutters = _find_runs(zero_mask, min_len=min_gutter_w, max_gap=1)
    if gutters:
        best_g = max(gutters, key=lambda g: g[1] - g[0])
        split = x0 + mid_lo + (best_g[0] + best_g[1]) // 2
        left_ink = int(ink[:, x0:split].sum())
        right_ink = int(ink[:, split:x1].sum())
        total_ink = left_ink + right_ink
        if total_ink > 0 and min(left_ink, right_ink) / total_ink >= min_col_frac:
            return [(0, split), (split, w)]
    return [(0, w)]


def segment_lines_projection(
    image: Any,
    *,
    min_line_height: int = 8,
    max_line_gap: int = 3,
    pad_x: int = 6,
    pad_y: int = 4,
    max_lines: int = 120,
) -> list[tuple[tuple[int, int, int, int], Any]]:
    """Segment a page PIL image into ordered `(bbox, grayscale_crop)` line pairs.

    Uses pure NumPy + Pillow Otsu binarization, optional 2-column gutter split,
    and horizontal ink projection with small-gap merging (preserving Coptic
    supralinear strokes and diacritics).
    """
    import numpy as np  # noqa: PLC0415

    gray_img = image.convert("L")
    gray = np.asarray(gray_img, dtype=np.uint8)
    h, w = gray.shape
    if h == 0 or w == 0:
        return []

    thr = otsu_threshold(gray)
    # Clamp threshold away from degenerate extremes on blank/inverted scans.
    thr = max(20, min(235, thr))
    ink = clear_edge_bands(gray <= thr)
    if not np.any(ink):
        return []

    columns = detect_column_bounds(ink)
    results: list[tuple[tuple[int, int, int, int], Any]] = []
    for cx0, cx1 in columns:
        col_ink = ink[:, cx0:cx1]
        row_proj = col_ink.sum(axis=1)
        row_max = int(row_proj.max())
        if row_max <= 0:
            continue
        # Adaptive row threshold: tolerate faint lines without gluing full-page noise.
        row_thr = max(2, min(8, int(row_max * 0.015)))
        bands = _find_runs(row_proj >= row_thr, min_len=min_line_height, max_gap=max_line_gap)
        for by0, by1 in bands:
            band_ink = col_ink[by0:by1, :]
            col_hits = np.flatnonzero(band_ink.sum(axis=0) > 0)
            if col_hits.size == 0:
                continue
            bx0 = cx0 + int(col_hits[0])
            bx1 = cx0 + int(col_hits[-1]) + 1
            if (bx1 - bx0) < 6:
                continue
            px0 = max(0, bx0 - pad_x)
            py0 = max(0, by0 - pad_y)
            px1 = min(w, bx1 + pad_x)
            py1 = min(h, by1 + pad_y)
            crop = gray_img.crop((px0, py0, px1, py1))
            results.append(((px0, py0, px1, py1), crop))
            if len(results) >= max_lines:
                return results
    return results


def predict_crops_calamari(
    predict_bin: Path,
    ckpts: list[Path],
    crops: list[Any],
    *,
    timeout_s: int = 300,
) -> list[str]:
    """Run `calamari-predict` on line crops in a temp directory and return ordered line texts."""
    if not crops:
        return []
    with tempfile.TemporaryDirectory(prefix="calamari-lines-") as td:
        tdir = Path(td)
        img_paths: list[Path] = []
        for idx, crop in enumerate(crops):
            p = tdir / f"line_{idx:04d}.png"
            binarize_line(crop).save(p, format="PNG")
            img_paths.append(p)

        cmd = [
            str(predict_bin),
            "--checkpoint",
            *[str(c) for c in ckpts],
            "--data.images",
            *[str(p) for p in img_paths],
            "--output_dir",
            str(tdir),
            "--data.pred_extension",
            ".pred.txt",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s, check=False)
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout or "")[-800:]
            raise RuntimeError(f"calamari-predict failed (rc={proc.returncode}): {tail}")

        lines: list[str] = []
        for p in img_paths:
            pred_path = tdir / f"{p.stem}.pred.txt"
            if pred_path.is_file():
                lines.append(pred_path.read_text(encoding="utf-8", errors="replace").strip())
        return lines


def _package_versions() -> dict[str, str]:
    out: dict[str, str] = {}
    for pkg in ("numpy", "pillow"):
        try:
            out[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            pass
    return out


def _build_status(
    entry: dict[str, Any],
    resolved_rev: str,
    state: str,
    *,
    load_s: float,
    wall_s: float,
    counts: dict[str, Any],
    terminal: int | None = None,
    detail: str | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "key": entry["key"],
        "model": entry["model"],
        "ref": entry["ref"],
        "resolved_revision": resolved_rev,
        "adapter": entry.get("adapter", "calamari"),
        "mode": entry.get("mode", "lines"),
        "reduce": entry.get("reduce", "calamari-projection-lines"),
        "state": state,
        "load_seconds": round(load_s, 3),
        "wall_seconds": round(wall_s, 3),
        "counts": counts,
        "versions": _package_versions(),
    }
    if terminal is not None:
        out["terminal"] = terminal
    if detail:
        out["detail"] = detail
    return out


def _order_rows_with_pilots(rows: list[dict[str, Any]], pilot_slugs: list[str]) -> list[dict[str, Any]]:
    pset = set(pilot_slugs)
    pilot_rows = [r for r in rows if slug_for_row(r) in pset]
    other_rows = [r for r in rows if slug_for_row(r) not in pset]
    return pilot_rows + other_rows


def run_candidate(
    entry: dict[str, Any],
    pack_dir: Path,
    out_dir: Path,
    *,
    segment_fn: Callable[[Any], list[tuple[tuple[int, int, int, int], Any]]] | None = None,
    predict_fn: Callable[[list[Any]], list[str]] | None = None,
    image_loader: Callable[[Path], Any] | None = None,
) -> int:
    # Calamari upgrades older checkpoints in place. Each run gets a clean
    # copy, reused across pages, so a warm runtime cannot reuse a partial
    # conversion or rewrite the pinned download cache.
    with tempfile.TemporaryDirectory(prefix="calamari-model-") as model_work_dir:
        return _run_candidate(
            entry, pack_dir, out_dir, Path(model_work_dir),
            segment_fn=segment_fn, predict_fn=predict_fn, image_loader=image_loader,
        )


def _run_candidate(
    entry: dict[str, Any],
    pack_dir: Path,
    out_dir: Path,
    model_work_dir: Path,
    *,
    segment_fn: Callable[[Any], list[tuple[tuple[int, int, int, int], Any]]] | None,
    predict_fn: Callable[[list[Any]], list[str]] | None,
    image_loader: Callable[[Path], Any] | None,
) -> int:
    key = str(entry["key"])
    cand_out = out_dir / key
    cand_out.mkdir(parents=True, exist_ok=True)
    status_path = cand_out / "status.json"

    manifest_path = pack_dir / "ext_manifest.jsonl"
    if not manifest_path.is_file():
        manifest_path = pack_dir / "pages.jsonl"
    rows = load_jsonl(manifest_path)
    pilot3_path = pack_dir / "pilot3.jsonl"
    pilots_path = pack_dir / "pilots.json"
    if pilot3_path.is_file():
        pilot_slugs = [slug_for_row(r) for r in load_jsonl(pilot3_path)]
    elif pilots_path.is_file():
        pilot_slugs = [str(x) for x in json.loads(pilots_path.read_text(encoding="utf-8"))]
    else:
        pilot_slugs = [slug_for_row(r) for r in rows[:3]]
    ordered_rows = _order_rows_with_pilots(rows, pilot_slugs)
    pilot_min_ok = int(entry.get("pilot_min_ok", 1))
    max_lines = int(entry.get("max_lines", 120))

    resolved_rev = str(entry["ref"])
    t_load = time.monotonic()
    if predict_fn is None:
        model_dir = Path(os.environ.get("CALAMARI_MODEL_DIR") or "/content/cache/calamari") / key / resolved_rev[:12]
        try:
            print(f"[{key}] Downloading pinned ensemble to {model_dir}...", flush=True)
            cached_ckpts = download_pinned_ensemble(entry, model_dir)
            for spec in entry["files"]:
                name = str(spec["name"]).strip()
                shutil.copyfile(model_dir / name, model_work_dir / name)
            ckpts = [model_work_dir / ckpt.name for ckpt in cached_ckpts]
            print(f"[{key}] Ensuring isolated Calamari venv...", flush=True)
            predict_bin = ensure_calamari_venv(entry)
        except Exception as exc:  # noqa: BLE001
            detail = f"{type(exc).__name__}: {exc}"
            print(f"[{key}] Setup failed: {detail}", flush=True)
            status_path.write_text(
                json.dumps(
                    _build_status(
                        entry,
                        resolved_rev,
                        "failed",
                        load_s=time.monotonic() - t_load,
                        wall_s=0.0,
                        counts={"ok": 0, "cap": 0, "error": 0},
                        terminal=1,
                        detail=detail,
                    ),
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            raise

        def _real_predict(crops: list[Any]) -> list[str]:
            return predict_crops_calamari(predict_bin, ckpts, crops)

        predict_fn = _real_predict

    if segment_fn is None:

        def _real_segment(image: Any) -> list[tuple[tuple[int, int, int, int], Any]]:
            return segment_lines_projection(image, max_lines=max_lines)

        segment_fn = _real_segment

    if image_loader is None:
        from PIL import Image  # noqa: PLC0415

        def _real_loader(path: Path) -> Any:
            with Image.open(path) as im:
                return im.convert("L")

        image_loader = _real_loader

    load_s = time.monotonic() - t_load
    t_wall = time.monotonic()
    counts: dict[str, Any] = {"ok": 0, "cap": 0, "error": 0}
    pilot_ok = 0
    pilot_done = 0

    status_path.write_text(
        json.dumps(
            _build_status(entry, resolved_rev, "pilot", load_s=load_s, wall_s=0.0, counts=counts),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    for row in ordered_rows:
        slug = slug_for_row(row)
        res_path = cand_out / f"{slug}.json"
        if res_path.is_file():
            existing = json.loads(res_path.read_text(encoding="utf-8"))
            st = existing.get("status", "ok")
            counts[st] = counts.get(st, 0) + 1
            if slug in pilot_slugs:
                pilot_done += 1
                if st == "ok" and (existing.get("raw") or "").strip():
                    pilot_ok += 1
            continue

        img_path = pack_dir / row["image"]
        expected_sha = sha256_for_row(row)
        if expected_sha and sha256_file(img_path) != expected_sha:
            raise RuntimeError(f"Image SHA-256 mismatch for {slug}: {img_path}")

        t0 = time.monotonic()
        try:
            image = image_loader(img_path)
            seg = segment_fn(image)
            crops = [c for _, c in seg]
            lines = predict_fn(crops)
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
            "page_id": page_id_for_row(row),
            "status": status,
            "raw": raw,
            "seconds": elapsed,
            "tokens": n_lines,
            "line_crops": n_crops,
        }
        if error_msg:
            rec["error"] = error_msg
        res_path.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        counts[status] = counts.get(status, 0) + 1

        if slug in pilot_slugs:
            pilot_done += 1
            if status == "ok" and raw.strip():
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
                terminal=0 if final_state == "done" else 1,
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
