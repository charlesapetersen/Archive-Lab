#!/usr/bin/env python3
"""Self-contained Transformers and PEFT VLM OCR runner for `peft-vlm-ocr-ext` Colab packs (W52.bench-lang-script-expand).

Loads a pinned Hugging Face vision-language base model (e.g. `Qwen/Qwen3-VL-2B-Instruct`)
with a pinned PEFT LoRA adapter (e.g. `OmgItsAmmer/urdu-nastaliq-ocr-qwen3vl-2b-GGUF`,
subfolder `lora-adapter`) without vLLM, writing `<slug>.json` and `status.json` in the
exact schema expected by `ext_colab_score.py`. Also loads pinned full checkpoints
with the `transformers` adapter.

Usage:
  peft_vlm_ocr_ext_run.py --pack /path/to/pack --out /path/to/results
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import sys
import time
from functools import partial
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


def _installed_version(pkg: str) -> str | None:
    try:
        return importlib.metadata.version(pkg)
    except importlib.metadata.PackageNotFoundError:
        return None


def _default_model_factory(entry: dict[str, Any]) -> tuple[Any, Any, str, str | None]:
    import torch  # noqa: PLC0415
    from huggingface_hub import snapshot_download  # noqa: PLC0415
    from transformers import AutoModelForImageTextToText, AutoProcessor  # noqa: PLC0415

    device_map = "auto" if torch.cuda.is_available() else None
    if not torch.cuda.is_available():
        dtype = torch.float32
    elif torch.cuda.is_bf16_supported():
        dtype = torch.bfloat16
    else:
        dtype = torch.float16

    attn_impl = entry.get("attn_implementation")
    attn_kwargs: dict[str, Any] = {"attn_implementation": str(attn_impl)} if attn_impl else {}

    if entry.get("adapter") == "transformers":
        revision = entry["ref"]
        local_dir = snapshot_download(repo_id=entry["model"], revision=revision)
        processor = AutoProcessor.from_pretrained(local_dir)
        model = AutoModelForImageTextToText.from_pretrained(
            local_dir, dtype=dtype, device_map=device_map, **attn_kwargs,
        )
        model.eval()
        return model, processor, revision, None

    from peft import PeftModel  # noqa: PLC0415

    base_model_id = str(entry["base_model"])
    base_rev = str(entry["base_ref"])
    adapter_repo = str(entry["model"])
    adapter_rev = str(entry["ref"])
    adapter_subfolder = entry.get("adapter_subfolder") or None

    base_dir = snapshot_download(repo_id=base_model_id, revision=base_rev)
    allow_patterns = [f"{adapter_subfolder}/*"] if adapter_subfolder else None
    adapter_root = Path(
        snapshot_download(
            repo_id=adapter_repo,
            revision=adapter_rev,
            allow_patterns=allow_patterns,
        )
    )
    adapter_dir = (adapter_root / adapter_subfolder) if adapter_subfolder else adapter_root
    if not adapter_dir.is_dir():
        raise FileNotFoundError(f"Adapter directory not found: {adapter_dir}")

    processor = AutoProcessor.from_pretrained(base_dir)
    base_model = AutoModelForImageTextToText.from_pretrained(
        base_dir,
        torch_dtype=dtype,
        device_map=device_map,
        **attn_kwargs,
    )
    model = PeftModel.from_pretrained(base_model, str(adapter_dir))
    model = model.merge_and_unload()
    model.eval()
    return model, processor, adapter_rev, base_rev


def _default_image_loader(path: Path, min_long_edge: int = 0, max_long_edge: int = 0) -> Any:
    from PIL import Image  # noqa: PLC0415

    img = Image.open(path).convert("RGB")
    if min_long_edge > 0 and max(img.size) < min_long_edge:
        scale = min_long_edge / float(max(img.size))
        new_size = (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
        img = img.resize(new_size, Image.Resampling.BICUBIC)
    if max_long_edge > 0 and max(img.size) > max_long_edge:
        img.thumbnail((max_long_edge, max_long_edge), Image.Resampling.LANCZOS)
    return img


def _default_generate(
    model: Any,
    processor: Any,
    image: Any,
    prompt: str,
    max_new_tokens: int,
    *,
    sequential_image_positions: bool = False,
) -> tuple[str, int, str]:
    import torch  # noqa: PLC0415

    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": prompt},
            ],
        }
    ]
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = processor(text=[text], images=[image], padding=True, return_tensors="pt")
    device = next(model.parameters()).device
    inputs = {k: v.to(device) if hasattr(v, "to") else v for k, v in inputs.items()}
    if sequential_image_positions:
        # Yigdzin was trained with sequential positions for image tokens.
        inputs["mm_token_type_ids"] = torch.zeros_like(inputs["input_ids"])
    in_len = int(inputs["input_ids"].shape[1])

    with torch.inference_mode():
        gen_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
        )
    out_ids = gen_ids[:, in_len:]
    out_tokens = int(out_ids.shape[1])
    finish = "length" if out_tokens >= max_new_tokens else "stop"
    raw = processor.batch_decode(out_ids, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
    return str(raw).strip(), out_tokens, finish


def _build_status(
    entry: dict[str, Any],
    adapter_rev: str,
    base_rev: str | None,
    state: str,
    *,
    load_s: float,
    wall_s: float,
    counts: dict[str, int],
    terminal: int | None = None,
    detail: str | None = None,
) -> dict[str, Any]:
    prompt = str(entry.get("prompt") or "")
    max_new_tokens = int(entry.get("max_new_tokens", 2048))
    payload: dict[str, Any] = {
        "state": state,
        "counts": counts,
        "load_s": round(load_s, 3),
        "wall_s": round(wall_s, 3),
        "settings": {
            "model": entry["model"],
            "revision": adapter_rev,
            "base_model": entry.get("base_model"),
            "base_revision": base_rev,
            "adapter": entry.get("adapter") or "peft-vlm",
            "adapter_subfolder": entry.get("adapter_subfolder") or "",
            "greedy": True,
            "max_new_tokens": max_new_tokens,
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "versions": {
                "torch": _installed_version("torch"),
                "transformers": _installed_version("transformers"),
                "peft": _installed_version("peft"),
                "vllm": None,
            },
            "settings": {
                "engine": {"max_model_len": max_new_tokens},
                "reduce": entry.get("reduce") or "plain",
            },
        },
    }
    if entry.get("max_long_edge"):
        payload["settings"]["settings"]["max_long_edge"] = int(entry["max_long_edge"])
    if entry.get("attn_implementation"):
        payload["settings"]["settings"]["attn_implementation"] = str(entry["attn_implementation"])
    if entry.get("sequential_image_positions"):
        payload["settings"]["image_token_positions"] = "sequential"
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
    model: Any,
    processor: Any,
    entry: dict[str, Any],
    image_loader: Callable[[Path, int], Any],
    generate_fn: Callable[[Any, Any, Any, str, int], tuple[str, int, str]],
) -> dict[str, Any]:
    sl = slug_for_row(row)
    expected_sha = str(row.get("sha256") or row["image_sha256"])
    actual_sha = sha256_file(img_path)
    if actual_sha != expected_sha:
        raise ValueError(f"Image SHA-256 mismatch for {sl}: expected {expected_sha}, got {actual_sha}")

    prompt = str(entry.get("prompt") or "")
    max_new_tokens = int(entry.get("max_new_tokens", 2048))
    min_long_edge = int(entry.get("min_long_edge", 0))

    max_long_edge = int(entry.get("max_long_edge", 0))

    t0 = time.monotonic()
    try:
        if max_long_edge:
            img = image_loader(img_path, min_long_edge, max_long_edge)
        else:
            img = image_loader(img_path, min_long_edge)
        raw, out_tokens, finish = generate_fn(model, processor, img, prompt, max_new_tokens)
        status = "cap" if finish == "length" else "ok"
        error = None
    except Exception as exc:  # noqa: BLE001
        raw = ""
        out_tokens = 0
        finish = "error"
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
        "out_tokens": out_tokens,
        "finish": finish,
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
    model_factory: Callable[[dict[str, Any]], tuple[Any, Any, str, str | None]] = _default_model_factory,
    image_loader: Callable[[Path, int], Any] = _default_image_loader,
    generate_fn: Callable[[Any, Any, Any, str, int], tuple[str, int, str]] | None = None,
) -> dict[str, Any]:
    key = entry["key"]
    manifest_rows = load_jsonl(pack_dir / "ext_manifest.jsonl")
    pilot_path = pack_dir / "pilot3.jsonl"
    pilot_rows = load_jsonl(pilot_path) if pilot_path.is_file() else manifest_rows[:3]
    pilot_min_ok = int(entry.get("pilot_min_ok", 1))
    if generate_fn is None:
        generate_fn = partial(
            _default_generate,
            sequential_image_positions=bool(entry.get("sequential_image_positions")),
        )

    cand_dir = out_dir / "ext" / key
    res_dir = cand_dir / "results" / "ocr" / key
    pilot_dir = cand_dir / "pilot"
    res_dir.mkdir(parents=True, exist_ok=True)
    pilot_dir.mkdir(parents=True, exist_ok=True)
    status_path = cand_dir / "status.json"

    t_load0 = time.monotonic()
    model, processor, adapter_rev, base_rev = model_factory(entry)
    load_s = time.monotonic() - t_load0

    # 3-page pilot gate (fail fast before running the full manifest).
    pilot_ok = 0
    for row in pilot_rows:
        sl = slug_for_row(row)
        pfile = pilot_dir / f"{sl}.json"
        if pfile.is_file():
            existing = json.loads(pfile.read_text(encoding="utf-8"))
            if existing.get("sha256") == (row.get("sha256") or row["image_sha256"]):
                if existing.get("status") in ("ok", "cap") and (existing.get("raw") or "").strip():
                    pilot_ok += 1
                continue
        rec = _run_page(row, _resolve_image_path(pack_dir, row), model, processor, entry, image_loader, generate_fn)
        pfile.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if rec["status"] in ("ok", "cap") and rec["raw"].strip():
            pilot_ok += 1

    if pilot_ok < pilot_min_ok:
        detail = f"Pilot failed ({pilot_ok}/{len(pilot_rows)} pilot pages answered, {pilot_min_ok} needed); no full run"
        status = _build_status(
            entry,
            adapter_rev,
            base_rev,
            "PILOT_FAILED",
            load_s=load_s,
            wall_s=0.0,
            counts={"ok": 0, "cap": 0, "error": 0, "pilot_ok": pilot_ok},
            detail=detail,
        )
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return status

    # Full run with resume support.
    t_run0 = time.monotonic()
    counts = {"ok": 0, "cap": 0, "error": 0}
    for row in manifest_rows:
        sl = slug_for_row(row)
        rfile = res_dir / f"{sl}.json"
        if rfile.is_file():
            existing = json.loads(rfile.read_text(encoding="utf-8"))
            if existing.get("sha256") == (row.get("sha256") or row["image_sha256"]) and existing.get("status") in ("ok", "cap", "error"):
                counts[existing["status"]] = counts.get(existing["status"], 0) + 1
                continue
        rec = _run_page(row, _resolve_image_path(pack_dir, row), model, processor, entry, image_loader, generate_fn)
        rfile.write_text(json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        counts[rec["status"]] = counts.get(rec["status"], 0) + 1

    wall_s = time.monotonic() - t_run0
    status = _build_status(
        entry,
        adapter_rev,
        base_rev,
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
        print(f"=== Running peft-vlm-ocr-ext candidate {entry['key']} ({entry['model']}) ===", flush=True)
        status = run_candidate(args.pack, args.out, entry)
        print(f"Candidate {entry['key']} state={status['state']} counts={status['counts']}", flush=True)
        if status["state"] != "COMPLETED":
            failed.append(entry["key"])

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
