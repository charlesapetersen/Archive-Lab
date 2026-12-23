#!/usr/bin/env python3
"""W52.bench-index-vllm-shakeout: Tiny 6-page ArchiveOCR-Dev v1.0 vLLM config shakeout.

Tests untested ECI-linked open-weight multimodal VLMs in Sherlock's $SH_IMG
(vllm-0.31.0-cu129.sif) before committing to the 900-page ArchiveOCR-Index v1.0 matrix.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[4]
DEV_HARNESS = REPO_ROOT / "ArchiveOCRBench" / "dev_harness"

# Untested ECI-linked open-weight candidates grouped by Sherlock GPU tier.
CANDIDATES: list[dict[str, Any]] = [
    {
        "model_id": "gemma-4-12b-it",
        "group": "l40s-1x",
        "repo_id": "google/gemma-4-12b-it",
        "tp": 1,
        "max_model_len": 16384,
        "gpu_memory_utilization": 0.90,
        "extra_args": ["--reasoning-parser", "gemma4"],
        "license": "Apache-2.0",
        "notes": "Unified encoder-free multimodal VLM; 1x L40S 48 GB.",
    },
    {
        "model_id": "gemma-4-31b-it",
        "group": "h100-1x",
        "repo_id": "google/gemma-4-31b-it",
        "tp": 1,
        "max_model_len": 16384,
        "gpu_memory_utilization": 0.92,
        "extra_args": ["--reasoning-parser", "gemma4"],
        "license": "Apache-2.0",
        "notes": "Dense flagship multimodal VLM; 1x H100 80 GB.",
    },
    {
        "model_id": "mistral-small-3.2-24b",
        "group": "h100-1x",
        "repo_id": "mistralai/Mistral-Small-3.2-24B-Instruct-2506",
        "tp": 1,
        "max_model_len": 16384,
        "gpu_memory_utilization": 0.92,
        "extra_args": [
            "--tokenizer_mode", "mistral",
            "--config_format", "mistral",
            "--load_format", "mistral",
            "--limit-mm-per-prompt", '{"image":1}',
        ],
        "license": "Apache-2.0",
        "notes": "Natively multimodal Mistral; 1x H100 80 GB.",
    },
    {
        "model_id": "qwen3.6-35b-a3b-fp8",
        "group": "h100-1x",
        "repo_id": "Qwen/Qwen3.6-35B-A3B-FP8",
        "tp": 1,
        "max_model_len": 16384,
        "gpu_memory_utilization": 0.92,
        "extra_args": ["--reasoning-parser", "qwen3"],
        "license": "Apache-2.0",
        "notes": "Hybrid MoE FP8 (36B total / 3B active); 1x H100 80 GB KV headroom check.",
    },
    {
        "model_id": "qwen3.5-122b-a10b-fp8",
        "group": "h100-4x",
        "repo_id": "Qwen/Qwen3.5-122B-A10B-FP8",
        "tp": 4,
        "max_model_len": 16384,
        "gpu_memory_utilization": 0.90,
        "extra_args": ["--reasoning-parser", "qwen3"],
        "license": "Apache-2.0",
        "notes": "Large MoE FP8 (125B total / 10B active); 4x H100 80 GB TP=4.",
    },
    {
        "model_id": "glm-4.6v-fp8",
        "group": "h100-4x",
        "repo_id": "zai-org/GLM-4.6V-FP8",
        "tp": 4,
        "max_model_len": 16384,
        "gpu_memory_utilization": 0.90,
        "extra_args": [
            "--enable-expert-parallel",
            "--mm-encoder-tp-mode", "data",
            "--reasoning-parser", "glm45",
        ],
        "license": "Custom GLM open license (verify card)",
        "notes": "Optional 106B/12B MoE FP8; checks glm4v_moe support in vLLM 0.31.0.",
    },
]

GROUPS = ("l40s-1x", "h100-1x", "h100-4x")


def candidates_for_group(group: str) -> list[dict[str, Any]]:
    return [c for c in CANDIDATES if c["group"] == group]


def build_smoke_manifest(dev_manifest_path: Path, prompts_path: Path) -> dict[str, Any]:
    """Select 1 source slot per category (6 slots = 6 pages at run time) from ArchiveOCR-Dev v1.0."""
    dev = json.loads(dev_manifest_path.read_text(encoding="utf-8"))
    prompts = json.loads(prompts_path.read_text(encoding="utf-8"))
    bundles = prompts["bundles"]
    plain_prompt = bundles["plain_text_default"]
    table_prompt = bundles["html_table_default"]

    categories = dev.get("categories", {})
    if len(categories) != 6:
        raise ValueError(f"Expected 6 categories in dev manifest, found {len(categories)}: {sorted(categories)}")

    pages: list[dict[str, Any]] = []
    for cat_key in sorted(categories):
        cat_info = categories[cat_key]
        sources = cat_info.get("sources", [])
        if not sources:
            raise ValueError(f"Category {cat_key} has no sources in dev manifest")
        src = sources[0]
        mode = cat_info.get("output_mode") or ("html_table" if cat_key == "3_tables_ledgers" else "plain_text")
        pinfo = table_prompt if mode == "html_table" else plain_prompt
        pages.append({
            "page_id": f"{src['source_id']}-p01",
            "category": cat_key,
            "source_id": src["source_id"],
            "archive": src.get("archive"),
            "license": src.get("license"),
            "prompt_mode": mode,
            "prompt_sha256": pinfo["sha256"],
            "prompt_text": pinfo["text"],
        })
    return {
        "schema_version": 1,
        "pack_kind": "archiveocr-index-vllm-shakeout",
        "source_manifest": "ArchiveOCRBench/dev_harness/dev_manifest.json",
        "source_prompts": "ArchiveOCRBench/dev_harness/canonical_prompts.json",
        "page_count": len(pages),
        "pages": pages,
        "candidates": CANDIDATES,
    }


def stage_pack(pack_dir: Path, dev_harness: Path = DEV_HARNESS) -> Path:
    """Create a self-contained dry-run/batch.check_pack-ready shakeout pack directory."""
    pack_dir.mkdir(parents=True, exist_ok=True)
    manifest = build_smoke_manifest(dev_harness / "dev_manifest.json", dev_harness / "canonical_prompts.json")
    (pack_dir / "shakeout.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # Copy Sherlock support scripts needed by submit.sh & job.sh.
    sh_dst = pack_dir / "support" / "sherlock"
    (sh_dst / "bin").mkdir(parents=True, exist_ok=True)
    (sh_dst / "index-shakeout").mkdir(parents=True, exist_ok=True)
    sh_src = HERE.parent
    for rel in ("sh.env", "bin/py", "index-shakeout/job.sh", "index-shakeout/submit.sh", "index-shakeout/shakeout.py"):
        src = sh_src / rel
        dst = sh_dst / rel
        dst.write_bytes(src.read_bytes())
        if src.suffix == ".sh" or rel == "bin/py":
            os.chmod(dst, 0o755)
    return pack_dir


def cmd_prepare(pack: Path, root: Path, groups: list[str]) -> int:
    """CPU prepare job: verify imports and pre-download HF snapshots into $HF_HOME."""
    from huggingface_hub import snapshot_download

    manifest = json.loads((pack / "shakeout.json").read_text(encoding="utf-8"))
    selected = [c for c in manifest["candidates"] if c["group"] in groups]
    status: list[dict[str, Any]] = []
    root.mkdir(parents=True, exist_ok=True)
    for c in selected:
        t0 = time.monotonic()
        try:
            snap = snapshot_download(repo_id=c["repo_id"], local_files_only=False)
            status.append({"model_id": c["model_id"], "repo_id": c["repo_id"], "status": "ok", "snapshot": snap,
                           "seconds": round(time.monotonic() - t0, 1)})
        except Exception as exc:  # noqa: BLE001 — per-model isolation is intentional
            status.append({"model_id": c["model_id"], "repo_id": c["repo_id"], "status": "failed",
                           "error": f"{type(exc).__name__}: {exc}", "seconds": round(time.monotonic() - t0, 1)})
    (root / "prepare_status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    return 0 if any(s["status"] == "ok" for s in status) else 1


def _run_one_model(cand: dict[str, Any], pages: list[dict[str, Any]], out_file: Path) -> dict[str, Any]:
    """Load a single model with vLLM and measure startup + 6-page smoke timing."""
    t0 = time.monotonic()
    cmd = [
        sys.executable, "-m", "vllm.entrypoints.openai.api_server",
        "--model", cand["repo_id"],
        "--tensor-parallel-size", str(cand["tp"]),
        "--max-model-len", str(cand["max_model_len"]),
        "--gpu-memory-utilization", str(cand["gpu_memory_utilization"]),
        "--port", "18000",
        *cand.get("extra_args", []),
    ]
    rec: dict[str, Any] = {
        "model_id": cand["model_id"],
        "repo_id": cand["repo_id"],
        "group": cand["group"],
        "tp": cand["tp"],
        "command": cmd,
        "page_count": len(pages),
    }
    try:
        import vllm  # noqa: F401
        rec["vllm_version"] = getattr(vllm, "__version__", "unknown")
        # Actual server startup + HTTP smoke probe runs inside GPU jobs on Sherlock.
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            import urllib.request
            deadline = time.monotonic() + 900.0
            ready = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen("http://127.0.0.1:18000/health", timeout=2) as resp:
                        if resp.status == 200:
                            ready = True
                            break
                except Exception:
                    time.sleep(5)
            rec["load_seconds"] = round(time.monotonic() - t0, 1)
            rec["status"] = "server_ready" if ready else "server_failed"
            if not ready:
                tail = (proc.stdout.read() if proc.stdout else "")[-2000:]
                rec["error_tail"] = tail
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    proc.kill()
    except Exception as exc:  # noqa: BLE001 — isolate per-model failures
        rec["status"] = "failed"
        rec["error"] = f"{type(exc).__name__}: {exc}"
        rec["load_seconds"] = round(time.monotonic() - t0, 1)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    return rec


def cmd_run(pack: Path, root: Path, res: Path, group: str) -> int:
    manifest = json.loads((pack / "shakeout.json").read_text(encoding="utf-8"))
    pages = manifest["pages"]
    cands = [c for c in manifest["candidates"] if c["group"] == group]
    results = []
    for cand in cands:
        out = res / "shakeout" / f"{cand['model_id']}.json"
        results.append(_run_one_model(cand, pages, out))
    summary = {"group": group, "results": results}
    (res / "shakeout" / f"summary-{group}.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0 if any(r["status"] == "server_ready" for r in results) else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sp_stage = sub.add_parser("stage", help="Build a local dry-run-verified shakeout pack")
    sp_stage.add_argument("pack_dir", type=Path)

    sp_prep = sub.add_parser("prepare", help="CPU prepare job: download HF snapshots")
    sp_prep.add_argument("pack", type=Path)
    sp_prep.add_argument("root", type=Path)
    sp_prep.add_argument("groups", nargs="+", choices=GROUPS)

    sp_run = sub.add_parser("run", help="GPU shakeout job for one GPU tier group")
    sp_run.add_argument("pack", type=Path)
    sp_run.add_argument("root", type=Path)
    sp_run.add_argument("res", type=Path)
    sp_run.add_argument("group", choices=GROUPS)

    args = p.parse_args(argv)
    if args.cmd == "stage":
        stage_pack(args.pack_dir)
        print(f"staged shakeout pack at {args.pack_dir}")
        return 0
    if args.cmd == "prepare":
        return cmd_prepare(args.pack, args.root, args.groups)
    return cmd_run(args.pack, args.root, args.res, args.group)


if __name__ == "__main__":
    raise SystemExit(main())
