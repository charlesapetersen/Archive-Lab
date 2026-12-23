#!/usr/bin/env python3
"""W52.bench-index-vllm-shakeout: Tiny 6-page ArchiveOCR-Dev v1.0 vLLM config shakeout.

Tests untested ECI-linked open-weight multimodal VLMs in Sherlock's $SH_IMG
(vllm-0.31.0-cu129.sif) before committing to the 900-page ArchiveOCR-Index v1.0 matrix.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import shutil
import signal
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
        # One image and no video: by default vLLM profiles three video items, which left 9.88 GiB of the 13.76 GiB
        # of KV cache that 16,384 tokens need (job 56851208).
        "extra_args": ["--reasoning-parser", "gemma4", "--limit-mm-per-prompt", '{"image":1,"video":0}'],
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


SERVER = "http://127.0.0.1:18000"
SMOKE_MAX_TOKENS = 2048
LOAD_DEADLINE_S = 1500.0


def smoke_image(page: dict[str, Any], size: tuple[int, int] = (1700, 2200)) -> bytes:
    """A synthetic page (PNG), not an ArchiveOCR-Dev scan: those are not fetched or pinned yet (dev_manifest.json,
    fetch_status awaiting_fetch). It tests that the server takes an image and answers; nothing here is scored."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=40)
    draw.text((120, 100), "Smoke page: " + page["category"], fill="black", font=font)
    if page["prompt_mode"] == "html_table":
        for r in range(8):
            for c in range(4):
                x, y = 120 + c * 360, 240 + r * 110
                draw.rectangle([x, y, x + 360, y + 110], outline="black", width=3)
                draw.text((x + 30, y + 30), "row %d col %d" % (r + 1, c + 1), fill="black", font=font)
    else:
        for n in range(20):
            draw.text((120, 240 + n * 80), "Line %d: the ledger was closed on 14 March 1887." % (n + 1),
                      fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def chat_request(cand: dict[str, Any], page: dict[str, Any], png: bytes) -> dict[str, Any]:
    url = "data:image/png;base64," + base64.b64encode(png).decode()
    body: dict[str, Any] = {
        "model": cand["repo_id"],
        "temperature": 0,
        "max_tokens": SMOKE_MAX_TOKENS,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": url}},
            {"type": "text", "text": page["prompt_text"]},
        ]}],
    }
    if "mistral" not in cand.get("extra_args", []):  # the mistral tokenizer mode takes no template arguments
        body["chat_template_kwargs"] = {"enable_thinking": False}
    return body


def read_pages(cand: dict[str, Any], pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Send each page to the running server. A page that raises is recorded and the rest are still sent."""
    import urllib.request

    out = []
    for page in pages:
        t0 = time.monotonic()
        rec: dict[str, Any] = {"page_id": page["page_id"], "image": "synthetic"}
        try:
            data = json.dumps(chat_request(cand, page, smoke_image(page))).encode()
            req = urllib.request.Request(SERVER + "/v1/chat/completions", data=data,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as resp:
                reply = json.loads(resp.read())
            choice = reply["choices"][0]
            text = choice["message"].get("content") or ""
            rec.update(finish_reason=choice.get("finish_reason"), usage=reply.get("usage"), chars=len(text),
                       text_head=text[:500], answered=bool(text.strip()))
        except Exception as exc:  # noqa: BLE001 — per-page isolation is intentional
            body = getattr(exc, "read", None)
            detail = body().decode(errors="replace")[:500] if body else ""
            rec.update(answered=False, error=f"{type(exc).__name__}: {exc} {detail}".strip())
        rec["seconds"] = round(time.monotonic() - t0, 1)
        out.append(rec)
    return out


def stop_server(proc: subprocess.Popen) -> None:
    """The server and its engine workers, which hold the cards after the parent goes."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=60)
    except ProcessLookupError:
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _run_one_model(cand: dict[str, Any], pages: list[dict[str, Any]], out_file: Path,
                   log_file: Path) -> dict[str, Any]:
    """Load a single model with vLLM, measure startup, then send it the smoke pages. The whole server log goes to
    log_file: the error tail alone lost the cause of gemma-4-31b-it's failure (job 56814560), and an undrained
    pipe would stall a server that logs more than the pipe holds."""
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
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("wb") as log:
            proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        rec["server_log"] = str(log_file)
        try:
            import urllib.request
            deadline = time.monotonic() + LOAD_DEADLINE_S
            ready = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    break
                try:
                    with urllib.request.urlopen(SERVER + "/health", timeout=2) as resp:
                        if resp.status == 200:
                            ready = True
                            break
                except Exception:
                    time.sleep(5)
            rec["load_seconds"] = round(time.monotonic() - t0, 1)
            rec["status"] = "server_ready" if ready else "server_failed"
            if ready:
                rec["pages"] = read_pages(cand, pages)
                rec["pages_answered"] = sum(p["answered"] for p in rec["pages"])
            else:
                rec["error_tail"] = log_file.read_text(errors="replace")[-2000:]
        finally:
            stop_server(proc)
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
        # Written on $SCRATCH while the server runs, then copied beside the record.
        log = root / "server-logs" / f"{cand['model_id']}-{os.environ.get('SLURM_JOB_ID', 'local')}.log"
        results.append(_run_one_model(cand, pages, out, log))
        if log.is_file():
            (res / "shakeout" / "logs").mkdir(parents=True, exist_ok=True)
            shutil.copy2(log, res / "shakeout" / "logs" / log.name)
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
