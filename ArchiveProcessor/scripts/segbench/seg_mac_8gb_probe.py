#!/usr/bin/env python3
"""Measure the shipped 2B local segmenter's real physical footprint through Archive Processor's
managed LocalModelWorker.py (W46.seg-mac-8gb).

Starts the app's own LocalModelWorker.py (`serve`) with the app's installed interpreter
(`~/Library/Application Support/ArchiveProcessor/Local Models/v1/env/bin/python`) and the
pinned shipped revision of `charlesapetersen/archive-suite-seg-qwen3.5-2b-8bit`, sends
seven-page segmentation windows formatted identically to the app's c3 prompt, and records:

- macOS `proc_pid_rusage` (`ri_lifetime_max_phys_footprint`, `ri_phys_footprint`, `ri_resident_size`)
- MLX allocator counters (`mx.get_peak_memory()`, `mx.get_active_memory()`)
- Request latency, reply JSON validity, and system swap / memory pressure deltas.

Each condition runs in a fresh worker process because `ri_lifetime_max_phys_footprint` is
monotone per process. Offline only (`HF_HUB_OFFLINE=1`); synthetic pages only; $0.

Run under the Mac heavy lock:
  python3 ops/autonomous/heavy-run.py run -- \
    "$HOME/Library/Application Support/ArchiveProcessor/Local Models/v1/env/bin/python" \
    ArchiveProcessor/scripts/segbench/seg_mac_8gb_probe.py \
    --out ArchiveProcessor/segbench-results/seg-mac-8gb.json
"""
import argparse
import base64
import ctypes
import io
import json
import os
import platform
import random
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import method_window as W  # noqa: E402
import method_window_cues as MWC  # noqa: E402
from magazine_rule import RULE10_G1, RULE10_G2  # noqa: E402

ROOT = Path.home() / "Library/Application Support/ArchiveProcessor/Local Models/v1"
WORKER = HERE.parents[1] / "macOS/Sources/ArchiveProcessor/LocalModels/LocalModelWorker.py"
REPO = "charlesapetersen/archive-suite-seg-qwen3.5-2b-8bit"
REVISION = "ef0333e7695c39cf810056c5b32f0aeceb2abe4e"
LOCAL_MODEL_DIR = Path.home() / "Models/archive-suite/seg-qwen3.5-2b-8bit"
MAX_TOKENS = 3000


def rusage_v4(pid: int) -> dict | None:
    """Read macOS rusage_info_v4 for a live child process."""
    buf = (ctypes.c_uint64 * 64)()
    libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    if libc.proc_pid_rusage(pid, 4, ctypes.byref(buf)) != 0:
        return None
    # rusage_info_v4 layout (sys/resource.h) after 16-byte uuid (u64[0..1]):
    # u64[8]: ri_resident_size, u64[9]: ri_phys_footprint, u64[30]: ri_lifetime_max_phys_footprint
    return {
        "resident_size_bytes": int(buf[8]),
        "phys_footprint_bytes": int(buf[9]),
        "lifetime_max_phys_footprint_bytes": int(buf[30]),
    }


def swap_used_mb() -> float:
    out = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, check=True).stdout
    return float(out.split("used = ")[1].split("M")[0])


def pressure_level() -> int:
    out = subprocess.run(
        ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return int(out)


def page_jpeg(seed: int, long_side: int = 1024) -> bytes:
    """Synthetic typewritten archival page at the given long edge (JPEG q=85)."""
    from PIL import Image, ImageDraw

    rng = random.Random(seed)
    w, h = long_side * 3 // 4, long_side
    img = Image.new("RGB", (w, h), (236, 230, 214))
    d = ImageDraw.Draw(img)
    y = int(h * 0.07)
    line_h = max(8, int(h * 0.011))
    step_lo, step_hi = max(14, int(h * 0.019)), max(18, int(h * 0.024))
    while y < h - int(h * 0.07):
        x = int(w * 0.07)
        while x < w - int(w * 0.12):
            ww = rng.randint(int(w * 0.025), int(w * 0.10))
            d.rectangle([x, y, x + ww, y + line_h], fill=(rng.randint(20, 60),) * 3)
            x += ww + rng.randint(int(w * 0.01), int(w * 0.02))
        y += rng.randint(step_lo, step_hi)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85)
    return out.getvalue()


def synthetic_page_text(seed: int, words_per_page: int, max_chars: int = W.MAX_TEXT) -> str:
    if words_per_page <= 0:
        return ""
    rng = random.Random(seed)
    vocab = (
        "the of and to in a that is for on with as by at from committee letter treasury "
        "dear sir report enclosed meeting account bank memorandum dated october november "
        "secretary chairman draft copy page continued paragraph resolution budget archive "
        "folder box record correspondence statement reply signed office department"
    ).split()
    text = " ".join(rng.choice(vocab) for _ in range(words_per_page))
    if len(text) > max_chars:
        text = text[:max_chars] + " [...]"
    return text


def build_c3_prompt(page_texts: list[str], start_page: int = 1) -> str:
    k = len(page_texts)
    nums = list(range(start_page, start_page + k))
    t = "\n".join(f"--- page {n} ---\n{txt}" for n, txt in zip(nums, page_texts))
    gaps = ", ".join(f"[{x}, {x + 1}]" for x in nums[:-1])
    files = "\n".join(f"- {W.fname(n)}  (page {n})" for n in nums)
    c1 = MWC.prompt_template("codex").format(
        k=k, files=files, texts=t, gaps=gaps, max_text=W.MAX_TEXT,
        pages=", ".join(str(n) for n in nums),
    )
    if c1.count(RULE10_G1) != 1:
        raise RuntimeError("rule 10 is not unique in c1")
    return c1.replace(RULE10_G1, RULE10_G2)


# Shim around LocalModelWorker.py: records MLX active/peak memory after load and after each
# stream_generate call without changing the worker's cache limit or generation parameters.
SHIM = r"""
import json, runpy, sys
import mlx.core as mx
import mlx_vlm

orig_load = mlx_vlm.load
def wrapped_load(*a, **k):
    res = orig_load(*a, **k)
    print("PROBE_MLX " + json.dumps({
        "phase": "loaded",
        "mlx_active_bytes": int(mx.get_active_memory()),
        "mlx_peak_bytes": int(mx.get_peak_memory()),
    }), file=sys.stderr, flush=True)
    mx.reset_peak_memory()
    return res
mlx_vlm.load = wrapped_load

orig_stream = mlx_vlm.stream_generate
req_idx = 0
def wrapped_stream(*a, **k):
    global req_idx
    req_idx += 1
    mx.reset_peak_memory()
    gen_tokens = 0
    prompt_tokens = 0
    for part in orig_stream(*a, **k):
        gen_tokens = getattr(part, "generation_tokens", gen_tokens)
        prompt_tokens = getattr(part, "prompt_tokens", prompt_tokens)
        yield part
    print("PROBE_MLX " + json.dumps({
        "phase": f"req_{req_idx}",
        "prompt_tokens": int(prompt_tokens),
        "generation_tokens": int(gen_tokens),
        "mlx_active_bytes": int(mx.get_active_memory()),
        "mlx_peak_bytes": int(mx.get_peak_memory()),
    }), file=sys.stderr, flush=True)
mlx_vlm.stream_generate = wrapped_stream

sys.argv = [sys.argv[1], "serve"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def parse_mlx_probes(stderr_text: str) -> list[dict]:
    out = []
    for line in stderr_text.splitlines():
        if line.startswith("PROBE_MLX "):
            out.append(json.loads(line[len("PROBE_MLX "):]))
    return out


def mb(n_bytes: int | None) -> float | None:
    return round(n_bytes / 1_000_000, 1) if n_bytes is not None else None


def gib(n_bytes: int | None) -> float | None:
    return round(n_bytes / (1024 ** 3), 3) if n_bytes is not None else None


def run_condition(name: str, windows: int, pages: int, long_side: int, words_per_page: int, hf_hub_cache: str | None) -> dict:
    secret = secrets.token_hex(16)
    env = {
        "HOME": str(Path.home()),
        "PATH": "/usr/bin:/bin",
        "LC_CTYPE": "UTF-8",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "ARCHIVE_MODEL_REPO": REPO,
        "ARCHIVE_MODEL_REVISION": REVISION,
        "ARCHIVE_MODEL_SECRET": secret,
    }
    if hf_hub_cache:
        env["HF_HUB_CACHE"] = hf_hub_cache
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as shim:
        shim.write(SHIM)
        shim_path = shim.name

    swap0 = swap_used_mb()
    p0 = pressure_level()
    log = tempfile.TemporaryFile()
    child = subprocess.Popen(
        [str(ROOT / "env/bin/python"), shim_path, str(WORKER)],
        env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
    )
    window_results = []
    try:
        t0 = time.time()
        line = child.stdout.readline().decode()
        if not line.startswith("ARCHIVE_MODEL_PORT"):
            log.seek(0)
            raise RuntimeError(f"worker failed to start: {log.read().decode(errors='replace')[-2000:]}")
        port = int(line.split()[1])
        load_s = round(time.time() - t0, 2)
        ru_loaded = rusage_v4(child.pid)

        for w_idx in range(windows):
            start_page = 1 + w_idx * 3
            imgs = [page_jpeg(seed=100 * w_idx + i + 1, long_side=long_side) for i in range(pages)]
            texts = [synthetic_page_text(seed=1000 * w_idx + i + 1, words_per_page=words_per_page) for i in range(pages)]
            prompt = build_c3_prompt(texts, start_page=start_page)
            content = [
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(im).decode()}}
                for im in imgs
            ]
            content.append({"type": "text", "text": prompt})
            body = json.dumps({
                "model": REPO,
                "max_tokens": MAX_TOKENS,
                "temperature": 0.0,
                "chat_template_kwargs": {"enable_thinking": False},
                "messages": [{"role": "user", "content": content}],
            }).encode()
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/v1/chat/completions",
                data=body,
                headers={"Authorization": secret, "Content-Type": "application/json", "Connection": "close"},
            )
            t1 = time.time()
            with urllib.request.urlopen(req, timeout=600) as resp:
                reply = json.loads(resp.read().decode())
            req_s = round(time.time() - t1, 2)
            text = reply["choices"][0]["message"]["content"]
            finish = reply["choices"][0].get("finish_reason")
            ru_after = rusage_v4(child.pid)
            # Check JSON parseability
            json_ok = False
            try:
                s = text.strip()
                i, j = s.find("{"), s.rfind("}")
                if i >= 0 and j > i:
                    obj = json.loads(s[i:j + 1])
                    json_ok = isinstance(obj.get("pages"), list) and isinstance(obj.get("boundaries"), list)
            except Exception:
                json_ok = False
            window_results.append({
                "window_index": w_idx + 1,
                "request_s": req_s,
                "finish_reason": finish,
                "reply_chars": len(text),
                "json_ok": json_ok,
                "phys_footprint_mb": mb(ru_after["phys_footprint_bytes"]),
                "resident_size_mb": mb(ru_after["resident_size_bytes"]),
                "lifetime_max_phys_footprint_mb": mb(ru_after["lifetime_max_phys_footprint_bytes"]),
                "lifetime_max_phys_footprint_gib": gib(ru_after["lifetime_max_phys_footprint_bytes"]),
            })

        ru_final = rusage_v4(child.pid)
        swap1 = swap_used_mb()
        p1 = pressure_level()
    finally:
        try:
            child.stdin.close()
        except Exception:
            pass
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.terminate()
            child.wait(timeout=5)
        os.unlink(shim_path)

    log.seek(0)
    stderr_text = log.read().decode(errors="replace")
    mlx_probes = parse_mlx_probes(stderr_text)
    mlx_loaded = next((p for p in mlx_probes if p["phase"] == "loaded"), None)
    mlx_reqs = [p for p in mlx_probes if p["phase"].startswith("req_")]
    mlx_peak_max = max((p["mlx_peak_bytes"] for p in mlx_reqs), default=(mlx_loaded["mlx_peak_bytes"] if mlx_loaded else 0))

    return {
        "condition": name,
        "windows": windows,
        "pages_per_window": pages,
        "long_side_px": long_side,
        "words_per_page": words_per_page,
        "load_s": load_s,
        "loaded_phys_footprint_mb": mb(ru_loaded["phys_footprint_bytes"]),
        "loaded_phys_footprint_gib": gib(ru_loaded["phys_footprint_bytes"]),
        "loaded_lifetime_max_phys_footprint_mb": mb(ru_loaded["lifetime_max_phys_footprint_bytes"]),
        "loaded_mlx_active_mb": mb(mlx_loaded["mlx_active_bytes"]) if mlx_loaded else None,
        "loaded_mlx_peak_mb": mb(mlx_loaded["mlx_peak_bytes"]) if mlx_loaded else None,
        "peak_phys_footprint_mb": mb(ru_final["lifetime_max_phys_footprint_bytes"]),
        "peak_phys_footprint_gib": gib(ru_final["lifetime_max_phys_footprint_bytes"]),
        "final_phys_footprint_mb": mb(ru_final["phys_footprint_bytes"]),
        "final_resident_size_mb": mb(ru_final["resident_size_bytes"]),
        "peak_mlx_mb": mb(mlx_peak_max),
        "peak_mlx_gib": gib(mlx_peak_max),
        "mlx_requests": [
            {
                "phase": p["phase"],
                "prompt_tokens": p["prompt_tokens"],
                "generation_tokens": p["generation_tokens"],
                "mlx_peak_mb": mb(p["mlx_peak_bytes"]),
                "mlx_active_after_mb": mb(p["mlx_active_bytes"]),
            }
            for p in mlx_reqs
        ],
        "window_results": window_results,
        "swap_before_mb": round(swap0, 1),
        "swap_after_mb": round(swap1, 1),
        "swap_delta_mb": round(swap1 - swap0, 1),
        "pressure_before": p0,
        "pressure_after": p1,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="Write JSON report to this path")
    args = ap.parse_args()

    import mlx.core as mx
    import mlx_vlm

    dev = mx.device_info() if hasattr(mx, "device_info") else mx.metal.device_info()
    conditions = [
        ("idle_loaded", 0, 7, 1024, 0),
        ("win7_1024_notext", 1, 7, 1024, 0),
        ("win7_1024_typical", 1, 7, 1024, 250),
        ("win7_1024_dense", 1, 7, 1024, 500),
        ("win7_1024_3windows", 3, 7, 1024, 250),
        ("win7_768_typical", 1, 7, 768, 250),
    ]
    import shutil

    # If the default HF cache lacks config.json for the pinned revision, stage a read-only
    # symlink cache pointing at ~/Models/archive-suite/seg-qwen3.5-2b-8bit so LocalModelWorker.py
    # runs unmodified through snapshot_download(..., local_files_only=True).
    default_snap = Path.home() / ".cache/huggingface/hub" / f"models--{REPO.replace('/', '--')}" / "snapshots" / REVISION
    tmp_cache = None
    hf_hub_cache = None
    if not (default_snap / "config.json").is_file():
        if not (LOCAL_MODEL_DIR / "config.json").is_file():
            raise SystemExit(f"Missing local 2B weights at {LOCAL_MODEL_DIR}")
        tmp_cache = tempfile.mkdtemp(prefix="seg-mac-8gb-hf-")
        snap_parent = Path(tmp_cache) / f"models--{REPO.replace('/', '--')}" / "snapshots"
        snap_parent.mkdir(parents=True, exist_ok=True)
        os.symlink(str(LOCAL_MODEL_DIR), str(snap_parent / REVISION))
        hf_hub_cache = tmp_cache

    rows = []
    try:
        for name, wins, pages, side, words in conditions:
            print(f"Running {name} (windows={wins}, pages={pages}, side={side}px, words/page={words})...", flush=True)
            r = run_condition(name, wins, pages, side, words, hf_hub_cache)
            rows.append(r)
            print(
                f"  -> peak_phys={r['peak_phys_footprint_mb']} MB ({r['peak_phys_footprint_gib']} GiB), "
                f"peak_mlx={r['peak_mlx_mb']} MB ({r['peak_mlx_gib']} GiB), "
                f"load={r['load_s']}s, swap_delta={r['swap_delta_mb']:+.1f} MB",
                flush=True,
            )
    finally:
        if tmp_cache:
            shutil.rmtree(tmp_cache, ignore_errors=True)

    payload = {
        "item": "W46.seg-mac-8gb",
        "date": time.strftime("%Y-%m-%d"),
        "machine": {
            "device_name": dev.get("device_name"),
            "memory_bytes": int(dev.get("memory_size", 0)),
            "memory_gib": round(int(dev.get("memory_size", 0)) / (1024 ** 3), 2),
            "max_recommended_working_set_bytes": int(dev.get("max_recommended_working_set_size", 0)),
            "max_recommended_working_set_gib": round(int(dev.get("max_recommended_working_set_size", 0)) / (1024 ** 3), 2),
            "macos": platform.mac_ver()[0],
        },
        "runtime": {
            "mlx": mx.__version__,
            "mlx_vlm": mlx_vlm.__version__,
            "python": platform.python_version(),
            "worker": "ArchiveProcessor/macOS/Sources/ArchiveProcessor/LocalModels/LocalModelWorker.py",
            "cache_limit_mib": 128,
        },
        "model": {
            "repo": REPO,
            "revision": REVISION,
            "prompt": "c3",
            "max_tokens": MAX_TOKENS,
        },
        "conditions": rows,
    }
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, indent=2) + "\n")
        print(f"Wrote {out_path}", flush=True)


if __name__ == "__main__":
    main()
