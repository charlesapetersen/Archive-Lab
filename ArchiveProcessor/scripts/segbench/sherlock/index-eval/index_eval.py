#!/usr/bin/env python3
"""W52.bench-index-eval-sherlock-wave1: Sherlock open-weight VLM eval runner keyed by (image_sha256, prompt_sha256).

Reuses the proven vLLM server lifecycle from index-shakeout/shakeout.py, adds concurrent HTTP batching
and atomic (image_sha256, prompt_sha256) skip-ok caching so I16 reuses every unchanged page at freeze.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
import random
import shutil
import signal
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[4]
DEV_HARNESS = REPO_ROOT / "ArchiveOCRBench" / "dev_harness"
STRATA_META = REPO_ROOT / "ArchiveOCRBench" / "data" / "strata_index_meta.json"

WAVE1A_CANDIDATES: list[dict[str, Any]] = [
    {
        "model_id": "qwen3-vl-8b-instruct",
        "group": "l40s-1x",
        "repo_id": "Qwen/Qwen3-VL-8B-Instruct",
        "tp": 1,
        "max_model_len": 32768,
        "max_num_seqs": 32,
        "gpu_memory_utilization": 0.90,
        "extra_args": [],
        "license": "Apache-2.0",
    },
    {
        "model_id": "qwen3.5-9b",
        "group": "l40s-1x",
        "repo_id": "Qwen/Qwen3.5-9B",
        "tp": 1,
        "max_model_len": 32768,
        "max_num_seqs": 32,
        "gpu_memory_utilization": 0.90,
        "extra_args": ["--reasoning-parser", "qwen3"],
        "license": "Apache-2.0",
    },
    {
        "model_id": "gemma-4-12b-it",
        "group": "l40s-1x",
        "repo_id": "google/gemma-4-12b-it",
        "tp": 1,
        "max_model_len": 32768,
        "max_num_seqs": 16,
        "gpu_memory_utilization": 0.90,
        "extra_args": ["--reasoning-parser", "gemma4"],
        "license": "Apache-2.0",
    },
    {
        "model_id": "qwen3.6-27b-fp8",
        "group": "l40s-1x",
        "repo_id": "Qwen/Qwen3.6-27B-FP8",
        "tp": 1,
        "max_model_len": 24576,
        "max_num_seqs": 16,
        "gpu_memory_utilization": 0.92,
        "extra_args": ["--reasoning-parser", "qwen3"],
        "license": "Apache-2.0",
    },
    {
        "model_id": "mistral-small-3.2-24b",
        "group": "h100-1x",
        "repo_id": "mistralai/Mistral-Small-3.2-24B-Instruct-2506",
        "tp": 1,
        "max_model_len": 32768,
        "max_num_seqs": 16,
        "gpu_memory_utilization": 0.92,
        "extra_args": [
            "--tokenizer_mode", "mistral",
            "--config_format", "mistral",
            "--load_format", "mistral",
            "--limit-mm-per-prompt", '{"image":1}',
        ],
        "license": "Apache-2.0",
    },
    {
        "model_id": "qwen3.6-35b-a3b-fp8",
        "group": "h100-1x",
        "repo_id": "Qwen/Qwen3.6-35B-A3B-FP8",
        "tp": 1,
        "max_model_len": 32768,
        "max_num_seqs": 32,
        "gpu_memory_utilization": 0.92,
        "extra_args": ["--reasoning-parser", "qwen3"],
        "license": "Apache-2.0",
    },
    {
        "model_id": "qwen3.5-27b-fp8",
        "group": "h100-1x",
        "repo_id": "Qwen/Qwen3.5-27B-FP8",
        "tp": 1,
        "max_model_len": 32768,
        "max_num_seqs": 32,
        "gpu_memory_utilization": 0.92,
        "extra_args": ["--reasoning-parser", "qwen3"],
        "license": "Apache-2.0",
    },
]

WAVE1B_CANDIDATES: list[dict[str, Any]] = [
    {
        "model_id": "gemma-4-31b-it",
        "group": "h100-4x",
        "repo_id": "google/gemma-4-31b-it",
        "tp": 4,
        "max_model_len": 32768,
        "max_num_seqs": 16,
        "gpu_memory_utilization": 0.92,
        "extra_args": ["--reasoning-parser", "gemma4"],
        "license": "Apache-2.0",
    },
    {
        "model_id": "qwen3.5-122b-a10b-fp8",
        "group": "h100-4x",
        "repo_id": "Qwen/Qwen3.5-122B-A10B-FP8",
        "tp": 4,
        "max_model_len": 32768,
        "max_num_seqs": 32,
        "gpu_memory_utilization": 0.90,
        "extra_args": ["--reasoning-parser", "qwen3"],
        "license": "Apache-2.0",
    },
    {
        "model_id": "glm-4.6v-fp8",
        "group": "h100-4x",
        "repo_id": "zai-org/GLM-4.6V-FP8",
        "tp": 4,
        "max_model_len": 32768,
        "max_num_seqs": 16,
        "gpu_memory_utilization": 0.90,
        "extra_args": [
            "--enable-expert-parallel",
            "--mm-encoder-tp-mode", "data",
            "--reasoning-parser", "glm45",
        ],
        "license": "Custom GLM open license",
    },
]

GROUPS = ("l40s-1x", "h100-1x", "h100-4x")
IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
SERVER = "http://127.0.0.1:18000"
MAX_TOKENS = 8192
LOAD_DEADLINE_S = 1500.0
DEFAULT_CONCURRENCY = 8

WAVE1A_CATEGORIES = (
    ("1_historical_print_complex_layout", ("eligible",), 15, 2),
    ("2_degraded_microfilm", ("pending", "eligible"), 15, 2),
    ("4_historical_handwriting_cursive", ("eligible",), 15, 2),
    ("5_pre_modern_paleography", ("eligible",), 15, 2),
    ("6_underrepresented_languages_scripts", ("eligible",), 15, 2),
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cache_key(image_sha256: str, prompt_sha256: str) -> str:
    return f"{image_sha256}__{prompt_sha256}"


def clone_file(src: Path, dst: Path) -> None:
    if sys.platform != "darwin" or subprocess.call(["cp", "-c", str(src), str(dst)], stderr=subprocess.DEVNULL):
        shutil.copy2(src, dst)


def stage_wave1a(pack_dir: Path, seed: int = 20261224, pages_per_cluster: int = 10) -> dict[str, Any]:
    """Stage deterministic Wave 1a pack across ready Cat 1/4/5/6 + pending Cat 2 clusters (no GT text)."""
    if pack_dir.exists():
        raise FileExistsError(f"Pack already exists: {pack_dir}")
    sys.path.insert(0, str(REPO_ROOT / "ArchiveOCRBench"))
    sys.path.insert(0, str(REPO_ROOT / "ArchiveProcessor" / "scripts" / "segbench" / "corpus"))
    import build_strata_index_meta as M
    import ext_colab_batch as B

    meta = json.loads(STRATA_META.read_text(encoding="utf-8"))
    prompts = json.loads((DEV_HARNESS / "canonical_prompts.json").read_text(encoding="utf-8"))["bundles"]
    prompt = prompts["plain_text_default"]

    manifest_rows = [json.loads(ln) for ln in B.MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip()]
    by_stratum: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in manifest_rows:
        by_stratum[row["stratum"]].append(row)

    by_cluster: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for stratum, srows in by_stratum.items():
        cid_map = M.assign_page_cluster_ids(stratum, srows)
        for row in srows:
            cid = cid_map.get(row["page_id"])
            if cid:
                by_cluster[cid].append(row)

    # Locate hash-verified images on disk.
    rng = random.Random(seed)
    selected_clusters: list[tuple[str, dict[str, Any], list[dict[str, Any]]]] = []
    for cat, allowed_status, target_n, sf_cap in WAVE1A_CATEGORIES:
        cands = [
            c for c in meta["clusters"].values()
            if c["category"] == cat
            and c["page_count"] >= pages_per_cluster
            and c["eligibility"]["status"] in allowed_status
            and len(by_cluster.get(c["source_cluster_id"], [])) >= pages_per_cluster
        ]
        cands.sort(key=lambda c: c["source_cluster_id"])
        rng.shuffle(cands)
        by_sf: Counter[str] = Counter()
        picked = []
        for c in cands:
            sf = c.get("script_family") or "unknown"
            if sf_cap and by_sf[sf] >= sf_cap:
                continue
            by_sf[sf] += 1
            picked.append(c)
            if len(picked) >= target_n:
                break
        for c in sorted(picked, key=lambda x: x["source_cluster_id"]):
            crows = sorted(by_cluster[c["source_cluster_id"]], key=lambda r: r["page_id"])
            # Deterministic evenly-spaced sample of pages_per_cluster rows.
            if len(crows) > pages_per_cluster:
                step = len(crows) / pages_per_cluster
                sampled = [crows[int(i * step)] for i in range(pages_per_cluster)]
            else:
                sampled = crows[:pages_per_cluster]
            selected_clusters.append((cat, c, sampled))

    wanted_keys = {key for _, _, srows in selected_clusters for r in srows for key in (B.slug(r), r["page_id"])}
    index = B.index_names(B.default_search(), wanted_keys)

    pack_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".index-eval-", dir=pack_dir.parent) as scratch:
        staging = Path(scratch) / pack_dir.name
        (staging / "images").mkdir(parents=True)
        pages: list[dict[str, Any]] = []
        seen_sha: set[str] = set()
        skipped_missing: list[str] = []
        cat_counts: Counter[str] = Counter()

        for cat, c, srows in selected_clusters:
            cluster_pages = []
            ok = True
            for r in srows:
                cands_paths = list(dict.fromkeys(index.get(B.slug(r), []) + index.get(r["page_id"], [])))
                try:
                    img_path, _ = B.locate(r, cands_paths)
                except Exception:
                    ok = False
                    skipped_missing.append(c["source_cluster_id"])
                    break
                suf = img_path.suffix.lower()
                if suf not in IMAGE_TYPES:
                    # Convert non-JPEG/PNG (e.g., TIFF) to PNG preserving pixels.
                    from PIL import Image
                    import io
                    with Image.open(img_path) as im, io.BytesIO() as buf:
                        im.convert("RGB").save(buf, format="PNG")
                        raw = buf.getvalue()
                    img_sha = digest(raw)
                    rel = f"images/{img_sha[:16]}_{B.slug(r)}.png"
                    (staging / rel).write_bytes(raw)
                    media = "image/png"
                else:
                    img_sha = r["image_sha256"]
                    rel = f"images/{img_sha[:16]}_{B.slug(r)}{suf}"
                    if not (staging / rel).exists():
                        clone_file(img_path, staging / rel)
                    media = IMAGE_TYPES[suf]
                cluster_pages.append({
                    "page_id": B.slug(r),
                    "stratum": r["stratum"],
                    "source_cluster_id": c["source_cluster_id"],
                    "category": cat,
                    "script_family": c.get("script_family"),
                    "image": rel,
                    "image_media_type": media,
                    "image_sha256": img_sha,
                    "source_image_sha256": r["image_sha256"],
                    "prompt_mode": "plain_text",
                    "prompt_sha256": prompt["sha256"],
                })
            if not ok:
                continue
            for p in cluster_pages:
                if p["image_sha256"] in seen_sha:
                    continue
                seen_sha.add(p["image_sha256"])
                pages.append(p)
                cat_counts[cat] += 1

        manifest = {
            "schema_version": 1,
            "pack_kind": "archiveocr-index-eval-wave1a",
            "seed": seed,
            "pages_per_cluster": pages_per_cluster,
            "page_count": len(pages),
            "category_counts": dict(cat_counts),
            "skipped_missing_clusters": skipped_missing,
            "prompts": {prompt["sha256"]: prompt["text"]},
            "candidates": WAVE1A_CANDIDATES,
            "pages": pages,
        }
        (staging / "eval_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        sh_dst = staging / "support" / "sherlock"
        for rel in ("sh.env", "bin/py", "index-eval/job.sh", "index-eval/submit.sh", "index-eval/index_eval.py"):
            dst = sh_dst / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(HERE.parent / rel, dst)
        check_pack(staging)
        staging.rename(pack_dir)
        return {
            "pack_dir": str(pack_dir),
            "pages": len(pages),
            "category_counts": dict(cat_counts),
            "skipped_missing_clusters": skipped_missing,
            "candidates": [c["model_id"] for c in WAVE1A_CANDIDATES],
        }


def stage_wave1b(pack_dir: Path, from_pack: Path) -> dict[str, Any]:
    """Stage Wave 1b (4x H100 flagship VLMs) reusing the exact verified pages and prompts from a Wave 1a pack."""
    if pack_dir.exists():
        raise FileExistsError(f"Pack already exists: {pack_dir}")
    src_manifest = check_pack(from_pack)
    pack_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".index-eval-1b-", dir=pack_dir.parent) as scratch:
        staging = Path(scratch) / pack_dir.name
        (staging / "images").mkdir(parents=True)
        for p in src_manifest["pages"]:
            clone_file(from_pack / p["image"], staging / p["image"])
        manifest = {
            "schema_version": 1,
            "pack_kind": "archiveocr-index-eval-wave1b",
            "source_pack": from_pack.name,
            "seed": src_manifest.get("seed"),
            "pages_per_cluster": src_manifest.get("pages_per_cluster"),
            "page_count": src_manifest["page_count"],
            "category_counts": src_manifest.get("category_counts", {}),
            "prompts": src_manifest["prompts"],
            "candidates": WAVE1B_CANDIDATES,
            "pages": src_manifest["pages"],
        }
        (staging / "eval_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        sh_dst = staging / "support" / "sherlock"
        for rel in ("sh.env", "bin/py", "index-eval/job.sh", "index-eval/submit.sh", "index-eval/index_eval.py"):
            dst = sh_dst / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(HERE.parent / rel, dst)
        check_pack(staging)
        staging.rename(pack_dir)
        return {
            "pack_dir": str(pack_dir),
            "pages": manifest["page_count"],
            "category_counts": manifest["category_counts"],
            "candidates": [c["model_id"] for c in WAVE1B_CANDIDATES],
        }


def check_pack(pack: Path) -> dict[str, Any]:
    manifest = json.loads((pack / "eval_manifest.json").read_text(encoding="utf-8"))
    pages = manifest["pages"]
    prompts = manifest["prompts"]
    if manifest["schema_version"] != 1 or not pages or len(pages) != manifest["page_count"]:
        raise ValueError("Invalid eval_manifest.json page count or schema")
    for page in pages:
        if page["prompt_sha256"] not in prompts:
            raise ValueError(f"{page['page_id']}: missing prompt text for {page['prompt_sha256']}")
        image = Path(page["image"])
        if image.parts[:1] != ("images",) or len(image.parts) != 2 or image.name == "..":
            raise ValueError(f"{page['page_id']}: unsafe image path {page['image']}")
        if page["image_media_type"] not in {"image/png", "image/jpeg", "image/webp"}:
            raise ValueError(f"{page['page_id']}: unsupported media type {page['image_media_type']}")
        if digest((pack / image).read_bytes()) != page["image_sha256"]:
            raise ValueError(f"{page['page_id']}: staged image SHA-256 mismatch")
    return manifest


def cmd_prepare(pack: Path, root: Path, groups: list[str]) -> int:
    from huggingface_hub import snapshot_download
    manifest = check_pack(pack)
    selected = [c for c in manifest["candidates"] if c["group"] in groups]
    status: list[dict[str, Any]] = []
    root.mkdir(parents=True, exist_ok=True)
    for c in selected:
        t0 = time.monotonic()
        try:
            snap = snapshot_download(repo_id=c["repo_id"], local_files_only=False)
            status.append({"model_id": c["model_id"], "repo_id": c["repo_id"], "status": "ok",
                           "snapshot": snap, "seconds": round(time.monotonic() - t0, 1)})
        except Exception as exc:  # noqa: BLE001
            status.append({"model_id": c["model_id"], "repo_id": c["repo_id"], "status": "failed",
                           "error": f"{type(exc).__name__}: {exc}", "seconds": round(time.monotonic() - t0, 1)})
    (root / "prepare_status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    return 0 if all(s["status"] == "ok" for s in status) else 1


def chat_request(cand: dict[str, Any], page: dict[str, Any], prompt_text: str, image: bytes) -> dict[str, Any]:
    url = f"data:{page['image_media_type']};base64," + base64.b64encode(image).decode()
    body: dict[str, Any] = {
        "model": cand["repo_id"],
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": url}},
            {"type": "text", "text": prompt_text},
        ]}],
    }
    if "mistral" not in cand.get("extra_args", []):
        body["chat_template_kwargs"] = {"enable_thinking": False}
    return body


def stop_server(proc: subprocess.Popen) -> None:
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


def _is_done(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d.get("status") in ("ok", "cap")
    except Exception:
        return False


def _pick_free_port() -> int:
    """Bind an ephemeral localhost port so co-located Sherlock jobs never collide on port 18000."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _server_has_model(server: str, repo_id: str) -> bool:
    import urllib.request

    with urllib.request.urlopen(server + "/v1/models", timeout=2) as resp:
        if resp.status != 200:
            return False
        payload = json.loads(resp.read())
    return any(m.get("id") == repo_id for m in payload.get("data", []))


def _read_one_page(cand: dict[str, Any], page: dict[str, Any], prompt_text: str,
                   pack: Path, out_path: Path, server: str = SERVER) -> dict[str, Any]:
    import urllib.request

    t0 = time.monotonic()
    rec: dict[str, Any] = {
        "model_id": cand["model_id"],
        "repo_id": cand["repo_id"],
        "page_id": page["page_id"],
        "stratum": page["stratum"],
        "source_cluster_id": page["source_cluster_id"],
        "category": page["category"],
        "image_sha256": page["image_sha256"],
        "prompt_sha256": page["prompt_sha256"],
        "prompt_mode": page["prompt_mode"],
        "max_tokens": MAX_TOKENS,
    }
    try:
        data = json.dumps(chat_request(cand, page, prompt_text, (pack / page["image"]).read_bytes())).encode()
        req = urllib.request.Request(server + "/v1/chat/completions", data=data,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as resp:
            reply = json.loads(resp.read())
        choice = reply["choices"][0]
        text = choice["message"].get("content") or ""
        fin = choice.get("finish_reason")
        status = "cap" if fin == "length" else "ok"
        rec.update(status=status, finish_reason=fin, usage=reply.get("usage"), raw=text, chars=len(text))
    except Exception as exc:  # noqa: BLE001
        body = getattr(exc, "read", None)
        detail = body().decode(errors="replace")[:500] if body else ""
        rec.update(status="error", error=f"{type(exc).__name__}: {exc} {detail}".strip())
    rec["seconds"] = round(time.monotonic() - t0, 2)
    tmp = out_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(out_path)
    return {"status": rec["status"], "seconds": rec["seconds"]}


def _run_one_model(cand: dict[str, Any], pages: list[dict[str, Any]], prompts: dict[str, str],
                   model_dir: Path, log_file: Path, pack: Path, concurrency: int = DEFAULT_CONCURRENCY) -> dict[str, Any]:
    model_dir.mkdir(parents=True, exist_ok=True)
    todo = [p for p in pages if not _is_done(model_dir / f"{cache_key(p['image_sha256'], p['prompt_sha256'])}.json")]
    skipped = len(pages) - len(todo)
    if not todo:
        summary = {"model_id": cand["model_id"], "status": "completed", "pages": len(pages),
                   "skipped": skipped, "ran": 0, "counts": {}}
        (model_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        return summary

    t0 = time.monotonic()
    port = _pick_free_port()
    server = f"http://127.0.0.1:{port}"
    cmd = [
        sys.executable, "-m", "vllm.entrypoints.openai.api_server",
        "--model", cand["repo_id"],
        "--tensor-parallel-size", str(cand["tp"]),
        "--max-model-len", str(cand["max_model_len"]),
        "--max-num-seqs", str(cand.get("max_num_seqs", 32)),
        "--gpu-memory-utilization", str(cand["gpu_memory_utilization"]),
        "--port", str(port),
        *cand.get("extra_args", []),
    ]
    rec: dict[str, Any] = {
        "model_id": cand["model_id"], "repo_id": cand["repo_id"], "group": cand["group"],
        "tp": cand["tp"], "port": port, "command": cmd, "pages": len(pages), "skipped": skipped,
    }
    try:
        import vllm  # noqa: F401
        rec["vllm_version"] = getattr(vllm, "__version__", "unknown")
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("wb") as log:
            proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        rec["server_log"] = str(log_file)
        try:
            deadline = time.monotonic() + LOAD_DEADLINE_S
            ready = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    break
                try:
                    if _server_has_model(server, cand["repo_id"]):
                        ready = True
                        break
                except Exception:
                    pass
                time.sleep(5)
            rec["load_seconds"] = round(time.monotonic() - t0, 1)
            if not ready:
                rec["status"] = "server_failed"
                rec["error_tail"] = log_file.read_text(errors="replace")[-2000:]
            else:
                t_run = time.monotonic()
                counts: Counter[str] = Counter()
                with ThreadPoolExecutor(max_workers=concurrency) as pool:
                    futs = [
                        pool.submit(
                            _read_one_page, cand, p, prompts[p["prompt_sha256"]], pack,
                            model_dir / f"{cache_key(p['image_sha256'], p['prompt_sha256'])}.json",
                            server,
                        )
                        for p in todo
                    ]
                    for f in as_completed(futs):
                        counts[f.result()["status"]] += 1
                rec["status"] = "completed"
                rec["ran"] = len(todo)
                rec["counts"] = dict(counts)
                rec["run_seconds"] = round(time.monotonic() - t_run, 1)
        finally:
            stop_server(proc)
    except Exception as exc:  # noqa: BLE001
        rec["status"] = "failed"
        rec["error"] = f"{type(exc).__name__}: {exc}"
    (model_dir / "summary.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    return rec


def cmd_run(pack: Path, root: Path, res: Path, group: str, concurrency: int = DEFAULT_CONCURRENCY) -> int:
    manifest = check_pack(pack)
    pages = manifest["pages"]
    prompts = manifest["prompts"]
    cands = [c for c in manifest["candidates"] if c["group"] == group]
    results = []
    for cand in cands:
        model_dir = res / "results" / cand["model_id"]
        log = root / "server-logs" / f"{cand['model_id']}-{os.environ.get('SLURM_JOB_ID', 'local')}.log"
        results.append(_run_one_model(cand, pages, prompts, model_dir, log, pack, concurrency=concurrency))
        if log.is_file():
            (res / "logs").mkdir(parents=True, exist_ok=True)
            shutil.copy2(log, res / "logs" / log.name)
    (res / f"summary-{group}.json").write_text(json.dumps({"group": group, "results": results}, indent=2) + "\n",
                                               encoding="utf-8")
    return 0 if all(r.get("status") == "completed" for r in results) else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sp_stage = sub.add_parser("stage")
    sp_stage.add_argument("pack_dir", type=Path)
    sp_stage.add_argument("--seed", type=int, default=20261224)
    sp_stage.add_argument("--pages-per-cluster", type=int, default=10)

    sp_stage1b = sub.add_parser("stage-wave1b")
    sp_stage1b.add_argument("pack_dir", type=Path)
    sp_stage1b.add_argument("--from-pack", type=Path, required=True)

    sp_check = sub.add_parser("check")
    sp_check.add_argument("pack", type=Path)

    sp_prep = sub.add_parser("prepare")
    sp_prep.add_argument("pack", type=Path)
    sp_prep.add_argument("root", type=Path)
    sp_prep.add_argument("groups", nargs="+", choices=GROUPS)

    sp_run = sub.add_parser("run")
    sp_run.add_argument("pack", type=Path)
    sp_run.add_argument("root", type=Path)
    sp_run.add_argument("res", type=Path)
    sp_run.add_argument("group", choices=GROUPS)
    sp_run.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY)

    args = p.parse_args(argv)
    if args.cmd == "stage":
        info = stage_wave1a(args.pack_dir, seed=args.seed, pages_per_cluster=args.pages_per_cluster)
        print(json.dumps(info, indent=2))
        return 0
    if args.cmd == "stage-wave1b":
        info = stage_wave1b(args.pack_dir, from_pack=args.from_pack)
        print(json.dumps(info, indent=2))
        return 0
    if args.cmd == "check":
        check_pack(args.pack)
        return 0
    if args.cmd == "prepare":
        return cmd_prepare(args.pack, args.root, args.groups)
    return cmd_run(args.pack, args.root, args.res, args.group, concurrency=args.concurrency)


if __name__ == "__main__":
    raise SystemExit(main())
