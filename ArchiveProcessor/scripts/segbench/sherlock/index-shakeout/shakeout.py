#!/usr/bin/env python3
"""W52.bench-index-vllm-shakeout: Tiny 6-page ArchiveOCR-Dev v1.0 vLLM config shakeout.

Tests untested ECI-linked open-weight multimodal VLMs in Sherlock's $SH_IMG
(vllm-0.31.0-cu129.sif) before committing to the 900-page ArchiveOCR-Index v1.0 matrix.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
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
        # Four cards: on one H100 80 GB the weights leave 9.88 GiB of the 13.76 GiB of KV cache that 16,384 tokens
        # need (jobs 56851208 and 56851946; limiting video changed nothing).
        "group": "h100-4x",
        "repo_id": "google/gemma-4-31b-it",
        "tp": 4,
        "max_model_len": 16384,
        "gpu_memory_utilization": 0.92,
        "extra_args": ["--reasoning-parser", "gemma4"],
        "license": "Apache-2.0",
        "notes": "Dense flagship multimodal VLM; 4x H100 80 GB TP=4.",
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


IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
               ".tif": "image/tiff", ".tiff": "image/tiff"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stage_image(page: dict[str, Any], source: dict[str, Any], dev_root: Path, staging: Path) -> None:
    from fetch_dev import ALLOWED_LICENSES, sha256_file

    sid = source["source_id"]
    archive = dev_root / f"{sid}.tar.gz"
    image_license = source.get("license_evidence", {}).get("image", {}).get("license", source["license"])
    if source["license"] not in ALLOWED_LICENSES or image_license not in ALLOWED_LICENSES:
        raise ValueError(f"{sid}: expected an openly licensed Dev image")
    if source.get("fetch_status") != "fetched" or sha256_file(archive) != source["sha256"]:
        raise ValueError(f"{sid}: Dev archive does not match its pin")

    with tarfile.open(archive) as tf:
        def read_member(name: str) -> bytes:
            member = tf.getmember(f"{sid}/{name}")
            if not member.isfile():
                raise ValueError(f"{sid}: expected a regular file for {name}")
            with tf.extractfile(member) as fh:
                return fh.read()

        evidence = json.loads(read_member("source.json"))
        if evidence["source_id"] != sid:
            raise ValueError(f"{sid}: wrong source.json")
        matches = [row for row in evidence["pages"] if row["page_id"] == page["page_id"]]
        if len(matches) != 1:
            raise ValueError(f"{sid}: expected one source record for {page['page_id']}")
        images = [name for name in matches[0]["files"] if Path(name).suffix.lower() in IMAGE_TYPES]
        if len(images) != 1 or Path(images[0]).name != images[0]:
            raise ValueError(f"{sid}: expected one image filename for {page['page_id']}")
        name = images[0]
        original = read_member(name)
        file_pin = matches[0]["files"][name]
        if len(original) != file_pin["bytes"] or digest(original) != file_pin["sha256"]:
            raise ValueError(f"{sid}/{name}: image does not match its member pin")

    suffix = Path(name).suffix.lower()
    payload = original
    if IMAGE_TYPES[suffix] == "image/tiff":
        from PIL import Image

        # Preserve the source pixels while using a format accepted by the image endpoint.
        with Image.open(io.BytesIO(original)) as img, io.BytesIO() as buf:
            img.convert("RGB").save(buf, format="PNG")
            payload = buf.getvalue()
        suffix = ".png"
    path = f"images/{page['category']}{suffix}"
    (staging / path).write_bytes(payload)
    page.update(
        image=path, image_media_type=IMAGE_TYPES[suffix], image_sha256=digest(payload),
        image_license=image_license, archive_sha256=source["sha256"],
        source_image=name, source_image_sha256=file_pin["sha256"],
    )


def stage_pack(pack_dir: Path, dev_root: Path, dev_harness: Path = DEV_HARNESS) -> Path:
    """Stage one pinned page per category, without including reference text."""
    if pack_dir.exists():
        raise FileExistsError(f"Pack already exists: {pack_dir}")
    dev = json.loads((dev_harness / "dev_manifest.json").read_text(encoding="utf-8"))
    prompts = json.loads((dev_harness / "canonical_prompts.json").read_text(encoding="utf-8"))["bundles"]
    categories = dev["categories"]
    if len(categories) != 6:
        raise ValueError(f"Expected 6 Dev categories, found {len(categories)}")
    pack_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".index-shakeout-", dir=pack_dir.parent) as scratch:
        staging = Path(scratch) / pack_dir.name
        (staging / "images").mkdir(parents=True)
        pages = []
        for category, cat in sorted(categories.items()):
            src = cat["sources"][0]
            mode = cat["output_mode"]
            prompt = prompts[{"html_table": "html_table_default", "plain_text": "plain_text_default"}[mode]]
            page = {
                "page_id": src["page_ids"][0],
                "category": category,
                "source_id": src["source_id"],
                "archive": src["archive"],
                "source_url": src["url"],
                "prompt_mode": mode,
                "prompt_sha256": prompt["sha256"],
                "prompt_text": prompt["text"],
            }
            stage_image(page, src, dev_root, staging)
            pages.append(page)
        manifest = {
            "schema_version": 2,
            "pack_kind": "archiveocr-index-vllm-shakeout",
            "source_manifest_sha256": digest((dev_harness / "dev_manifest.json").read_bytes()),
            "page_count": len(pages),
            "pages": pages,
            "candidates": CANDIDATES,
        }
        (staging / "shakeout.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        sh_dst = staging / "support" / "sherlock"
        for rel in ("sh.env", "bin/py", "index-shakeout/job.sh", "index-shakeout/submit.sh",
                    "index-shakeout/shakeout.py"):
            dst = sh_dst / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(HERE.parent / rel, dst)
        check_pack(staging)
        staging.rename(pack_dir)
    return pack_dir


def check_pack(pack: Path) -> dict[str, Any]:
    manifest = json.loads((pack / "shakeout.json").read_text(encoding="utf-8"))
    pages = manifest["pages"]
    if (manifest["schema_version"] != 2 or manifest["page_count"] != 6 or len(pages) != 6
            or len({page["category"] for page in pages}) != 6
            or len({page["image_sha256"] for page in pages}) != 6
            or sum(page["prompt_mode"] == "html_table" for page in pages) != 1):
        raise ValueError("Expected six distinct pinned Dev images, including one table page")
    for page in pages:
        image = Path(page["image"])
        if (image.parts[:1] != ("images",) or len(image.parts) != 2 or image.name == ".."
                or page["image_media_type"] not in {"image/png", "image/jpeg"}
                or digest((pack / image).read_bytes()) != page["image_sha256"]):
            raise ValueError(f"{page['page_id']}: staged image does not match its pin")
    return manifest


def cmd_prepare(pack: Path, root: Path, groups: list[str]) -> int:
    """CPU prepare job: verify imports and pre-download HF snapshots into $HF_HOME."""
    from huggingface_hub import snapshot_download
    check_pack(pack)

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


def chat_request(cand: dict[str, Any], page: dict[str, Any], image: bytes) -> dict[str, Any]:
    url = f"data:{page['image_media_type']};base64," + base64.b64encode(image).decode()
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


def read_pages(cand: dict[str, Any], pages: list[dict[str, Any]], pack: Path, server: str = SERVER) -> list[dict[str, Any]]:
    """Send each page to the running server. A page that raises is recorded and the rest are still sent."""
    import urllib.request

    out = []
    for page in pages:
        t0 = time.monotonic()
        rec: dict[str, Any] = {
            "page_id": page["page_id"], "category": page["category"],
            "image_sha256": page["image_sha256"], "prompt_mode": page["prompt_mode"],
            "prompt_sha256": page["prompt_sha256"], "max_tokens": SMOKE_MAX_TOKENS,
        }
        try:
            data = json.dumps(chat_request(cand, page, (pack / page["image"]).read_bytes())).encode()
            req = urllib.request.Request(server + "/v1/chat/completions", data=data,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as resp:
                reply = json.loads(resp.read())
            choice = reply["choices"][0]
            text = choice["message"].get("content") or ""
            rec.update(finish_reason=choice.get("finish_reason"), usage=reply.get("usage"), chars=len(text),
                       text_head=text[:500], answered=bool(text.strip()),
                       capped=choice.get("finish_reason") == "length")
            if page["prompt_mode"] == "html_table":
                rec["table_output"] = text
                rec["has_html_table"] = bool(re.search(r"<table\b[^>]*>.*?</table\s*>", text, re.I | re.S))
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
                   log_file: Path, pack: Path) -> dict[str, Any]:
    """Load a single model with vLLM, measure startup, then send it the smoke pages. The whole server log goes to
    log_file: the error tail alone lost the cause of gemma-4-31b-it's failure (job 56814560), and an undrained
    pipe would stall a server that logs more than the pipe holds."""
    t0 = time.monotonic()
    port = _pick_free_port()
    server = f"http://127.0.0.1:{port}"
    cmd = [
        sys.executable, "-m", "vllm.entrypoints.openai.api_server",
        "--model", cand["repo_id"],
        "--tensor-parallel-size", str(cand["tp"]),
        "--max-model-len", str(cand["max_model_len"]),
        "--gpu-memory-utilization", str(cand["gpu_memory_utilization"]),
        "--port", str(port),
        *cand.get("extra_args", []),
    ]
    rec: dict[str, Any] = {
        "model_id": cand["model_id"],
        "repo_id": cand["repo_id"],
        "group": cand["group"],
        "tp": cand["tp"],
        "port": port,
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
            rec["status"] = "server_ready" if ready else "server_failed"
            if ready:
                rec["pages"] = read_pages(cand, pages, pack, server=server)
                rec["pages_answered"] = sum(p["answered"] for p in rec["pages"])
                rec["pages_capped"] = sum(p.get("capped", False) for p in rec["pages"])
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
    manifest = check_pack(pack)
    pages = manifest["pages"]
    cands = [c for c in manifest["candidates"] if c["group"] == group]
    results = []
    for cand in cands:
        out = res / "shakeout" / f"{cand['model_id']}.json"
        # Written on $SCRATCH while the server runs, then copied beside the record.
        log = root / "server-logs" / f"{cand['model_id']}-{os.environ.get('SLURM_JOB_ID', 'local')}.log"
        results.append(_run_one_model(cand, pages, out, log, pack))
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
    sp_stage.add_argument("--dev-root", type=Path, required=True)

    sp_check = sub.add_parser("check", help="Verify all staged Dev images against the pack")
    sp_check.add_argument("pack", type=Path)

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
        sys.path.insert(0, str(DEV_HARNESS))
        stage_pack(args.pack_dir, args.dev_root)
        print(f"staged shakeout pack at {args.pack_dir}")
        return 0
    if args.cmd == "check":
        check_pack(args.pack)
        return 0
    if args.cmd == "prepare":
        return cmd_prepare(args.pack, args.root, args.groups)
    return cmd_run(args.pack, args.root, args.res, args.group)


if __name__ == "__main__":
    raise SystemExit(main())
