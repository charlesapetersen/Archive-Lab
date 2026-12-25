#!/usr/bin/env python3
"""W52.proc-note-link-vlm-mac-verify: isolated-host Mac RAM, swap, and end-to-end latency harness.

Measures on an isolated, quiescent 18 GB Apple M3 Pro (no concurrent heavy load or sleep/wake cycles):
  1. P26-8 image-processor pixel-bound pinning in `LocalModelWorker.py` (`3,136..500,192 px`) against
     the frozen `v2` 4-bit MLX model (`~/Models/archive-suite/note-link-v2-frozen/mlx-4bit-local`),
     without mutating the frozen model directory or its SHA256SUMS.txt.
  2. Combined concurrent Archive Processor (`ArchiveProcessor.app` headless, zero windows) +
     `LocalModelWorker.py` (frozen `v2` 4-bit MLX) physical footprint (`<= 10.0 GB` target).
  3. Isolated-host swap growth (`<= 0.250 GiB` peak delta) with `pmset -g log` sleep/wake verification.
  4. True end-to-end whole-book wall time: fresh Apple Vision OCR (NOT `capture_s = 0`) +
     target-gated VLM crops (uncached 4-bit MLX, zero tile-cache reuse) + post-fix matching/writing
     + scratch PDF readback on anonymized untouched-panel books.

Run under the Mac heavy lock once the host is quiescent:
  python3 ops/autonomous/heavy-run.py run -- \\
    python3 ArchiveProcessor/scripts/segbench/note_link_mac_verify.py run \\
    --out ~/Library/Caches/ArchiveSuiteRehearsal/W52.proc-note-link-vlm-mac-verify/scorecard.json
"""
from __future__ import annotations

import argparse
import base64
import ctypes
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))

WORKER_SCRIPT = REPO / "ArchiveProcessor/macOS/Sources/ArchiveProcessor/LocalModels/LocalModelWorker.py"
LOCAL_MODEL_PYTHON = Path.home() / "Library/Application Support/ArchiveProcessor/Local Models/v1/env/bin/python"
MLX_PY = Path.home() / ".local/share/visionocr-ocrlab/venv/bin/python"
FROZEN_MODEL_DIR = Path.home() / "Models/archive-suite/note-link-v2-frozen/mlx-4bit-local"
FROZEN_CFG_PATH = Path.home() / "Models/archive-suite/note-link-v2-frozen/frozen_eval_config.json"
DEFAULT_PANEL_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.proc-note-link-def-and-router/untouched-2026-12-20"
DEFAULT_APP_BIN = (
    REPO
    / "ArchiveProcessor/macOS/build/DD/Build/Products/Debug/ArchiveProcessor.app/Contents/MacOS/ArchiveProcessor"
)

V2_MIN_PIXELS = 3136
V2_MAX_PIXELS = 500192
COMBINED_RAM_GATE_BYTES = 10_000_000_000  # 10.0 GB decimal
SWAP_GROWTH_GATE_BYTES = int(0.250 * (1024 ** 3))  # 0.250 GiB = 268,435,456 B

BUSY_PROCESS_PATTERNS = (
    "phase2_assemble.py",
    "--corpus-conversion",
    "xcodebuild",
    "freeze_stratum.py",
    "ext_colab_batch.py",
    "note_link_vlm_replay_v2.py",
    "seg_mac_8gb_probe.py",
    "worker_peak.py",
    "LocalModelWorker.py",
    "mlx_vlm",
)

# Shim around LocalModelWorker.py that reports the pinned image_processor bounds and MLX memory
# counters on stderr without altering the worker's own loading or generation logic.
WORKER_PROBE_SHIM = r"""
import json, runpy, sys
import mlx.core as mx
import mlx_vlm

orig_load = mlx_vlm.load
def wrapped_load(*a, **k):
    model, processor = orig_load(*a, **k)
    return model, processor
mlx_vlm.load = wrapped_load

orig_stream = mlx_vlm.stream_generate
seen_pin = False
req_idx = 0
def wrapped_stream(model, processor, *a, **k):
    global seen_pin, req_idx
    if not seen_pin:
        seen_pin = True
        ip = getattr(processor, "image_processor", None)
        print("PROBE_PINNED " + json.dumps({
            "min_pixels": getattr(ip, "min_pixels", None),
            "max_pixels": getattr(ip, "max_pixels", None),
            "size": getattr(ip, "size", None),
            "mlx_active_bytes": int(mx.get_active_memory()),
            "mlx_peak_bytes": int(mx.get_peak_memory()),
        }), file=sys.stderr, flush=True)
    req_idx += 1
    mx.reset_peak_memory()
    try:
        yield from orig_stream(model, processor, *a, **k)
    finally:
        print("PROBE_MLX " + json.dumps({
            "request": req_idx,
            "mlx_active_bytes": int(mx.get_active_memory()),
            "mlx_peak_bytes": int(mx.get_peak_memory()),
        }), file=sys.stderr, flush=True)
mlx_vlm.stream_generate = wrapped_stream

sys.argv = [sys.argv[1], "serve"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def rusage_v4(pid: int) -> dict[str, int] | None:
    """Read macOS proc_pid_rusage (rusage_info_v4) for a live process."""
    buf = (ctypes.c_uint64 * 64)()
    libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    if libc.proc_pid_rusage(pid, 4, ctypes.byref(buf)) != 0:
        return None
    return {
        "resident_size_bytes": int(buf[8]),
        "phys_footprint_bytes": int(buf[9]),
        "lifetime_max_phys_footprint_bytes": int(buf[30]),
    }


def parse_swapusage(raw: str) -> dict[str, int]:
    """Parse `sysctl -n vm.swapusage` output into exact integer bytes (MiB * 1024^2)."""
    def _extract(field: str) -> int:
        m = re.search(rf"{field}\s*=\s*([0-9]+(?:\.[0-9]+)?)([MGK])", raw)
        if not m:
            raise ValueError(f"cannot parse {field!r} from vm.swapusage: {raw!r}")
        val = float(m.group(1))
        unit = m.group(2)
        scale = {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}[unit]
        return int(round(val * scale))

    return {
        "total_bytes": _extract("total"),
        "used_bytes": _extract("used"),
        "free_bytes": _extract("free"),
    }


def read_swap_bytes() -> dict[str, int]:
    out = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, check=True).stdout
    return parse_swapusage(out)


def read_pressure_level() -> int:
    out = subprocess.run(
        ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return int(out)


def parse_ps_lines(ps_output: str, self_pid: int, patterns: tuple[str, ...] = BUSY_PROCESS_PATTERNS) -> list[dict]:
    """Return any busy processes matching heavy-workload patterns (excluding self)."""
    busy: list[dict] = []
    for line in ps_output.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split(None, 3)
        if len(parts) < 4:
            continue
        try:
            pid = int(parts[0])
            pcpu = float(parts[1])
            rss_kb = int(parts[2])
        except ValueError:
            continue
        if pid == self_pid:
            continue
        args = parts[3]
        if "note_link_mac_verify.py" in args:
            continue
        # Agent CLI harnesses embed prompt text (which mentions xcodebuild, mlx_vlm, etc.) in argv.
        exe = args.split(None, 1)[0]
        if any(tok in exe for tok in ("/antigravity", "/claude", "/codex")):
            continue
        # Inspect only the executable and first 320 chars of argv (avoids matching shell heredoc comments).
        head = args[:320]
        matched = [p for p in patterns if p in head]
        if matched:
            busy.append({
                "pid": pid,
                "pcpu": pcpu,
                "rss_mb": round(rss_kb / 1024.0, 1),
                "matched": matched,
                "cmd": args[:160],
            })
    return busy


def check_quiescence(*, max_load_1m: float = 4.0) -> dict:
    """Verify the Mac has no concurrent heavy workers before an isolated-host measurement."""
    ps_out = subprocess.run(
        ["ps", "-eo", "pid=,pcpu=,rss=,args="],
        capture_output=True, text=True, check=True,
    ).stdout
    busy = parse_ps_lines(ps_out, os.getpid())
    load1, load5, load15 = os.getloadavg()
    swap = read_swap_bytes()
    pressure = read_pressure_level()
    reasons: list[str] = []
    if busy:
        reasons.append(f"{len(busy)} concurrent heavy process(es) active")
    if load1 > max_load_1m:
        reasons.append(f"1-min load average {load1:.2f} > {max_load_1m:.2f}")
    if pressure > 1:
        reasons.append(f"memory pressure level {pressure} > 1 (normal)")
    return {
        "quiescent": not reasons,
        "reasons": reasons,
        "load_avg": [round(load1, 2), round(load5, 2), round(load15, 2)],
        "swap_used_gib": round(swap["used_bytes"] / (1024 ** 3), 4),
        "swap_used_bytes": swap["used_bytes"],
        "pressure_level": pressure,
        "busy_processes": busy,
    }


def parse_pmset_sleep_wake(log_text: str, start_ts: float, end_ts: float) -> list[str]:
    """Return any Sleep / Wake lines from `pmset -g log` occurring within [start_ts, end_ts]."""
    events: list[str] = []
    ts_re = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s+[+-]\d{4}\s+(\S+)\s+(.*)$")
    for line in log_text.splitlines():
        m = ts_re.match(line)
        if not m:
            continue
        kind = m.group(2)
        if kind not in ("Sleep", "Wake", "DarkWake"):
            continue
        try:
            dt = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        epoch = dt.timestamp()
        if start_ts - 1.0 <= epoch <= end_ts + 1.0:
            events.append(line.strip()[:200])
    return events


def check_sleep_wake_events(start_ts: float, end_ts: float) -> list[str]:
    proc = subprocess.run(["pmset", "-g", "log"], capture_output=True, text=True)
    if proc.returncode != 0:
        return []
    return parse_pmset_sleep_wake(proc.stdout, start_ts, end_ts)


def make_synthetic_strip_png(seed: int, width: int = 1600, height: int = 384) -> bytes:
    """Create a realistic 300-DPI archival text strip PNG (offline, deterministic)."""
    import random
    from PIL import Image, ImageDraw

    rng = random.Random(seed)
    img = Image.new("RGB", (width, height), (242, 238, 226))
    draw = ImageDraw.Draw(img)
    y = 28
    while y < height - 32:
        x = 36
        while x < width - 80:
            ww = rng.randint(24, 110)
            draw.rectangle([x, y, x + ww, y + 18], fill=(rng.randint(25, 65),) * 3)
            x += ww + rng.randint(10, 18)
        y += rng.randint(36, 46)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def stage_offline_hf_symlink(model_dir: Path, tmp_root: Path, repo_id: str, revision: str) -> Path:
    """Create an offline HF_HOME symlink cache pointing at `model_dir` without copying weights."""
    hf_home = tmp_root / "hf_home"
    snap = hf_home / "hub" / ("models--" + repo_id.replace("/", "--")) / "snapshots" / revision
    snap.parent.mkdir(parents=True, exist_ok=True)
    snap.symlink_to(model_dir, target_is_directory=True)
    return hf_home


def measure_combined_processor_and_worker(
    *,
    app_bin: Path,
    worker_python: Path,
    model_dir: Path,
    n_strips: int = 6,
) -> dict:
    """Measure combined concurrent ArchiveProcessor + LocalModelWorker.py (v2 4-bit MLX) RAM and P26-8 pin."""
    from note_link_vlm_common import build_prompt

    prompt_text = build_prompt("qwen3_norm1000")

    if not app_bin.is_file():
        raise FileNotFoundError(f"ArchiveProcessor binary missing: {app_bin}")
    if not worker_python.is_file():
        raise FileNotFoundError(f"LocalModelWorker python missing: {worker_python}")
    if not model_dir.is_dir():
        raise FileNotFoundError(f"Frozen v2 4-bit MLX model missing: {model_dir}")

    repo_id = "local/note-link-v2-frozen-4bit"
    revision = "0" * 40
    secret = secrets.token_hex(16)

    with tempfile.TemporaryDirectory(prefix="nl-mac-verify-comb-") as td:
        tmp = Path(td)
        hf_home = stage_offline_hf_symlink(model_dir, tmp, repo_id, revision)
        shim_path = tmp / "shim.py"
        shim_path.write_text(WORKER_PROBE_SHIM)

        # 1. Render a full 300-DPI archival page PNG for real concurrent ArchiveProcessor Vision OCR.
        page_png = tmp / "full_page_300dpi.png"
        page_png.write_bytes(make_synthetic_strip_png(seed=999, width=2100, height=3000))
        read_req_json = tmp / "read_req.json"
        read_req_json.write_text(json.dumps(str(page_png)))

        swap_start = read_swap_bytes()["used_bytes"]
        start_ts = time.time()
        pressure_peak = read_pressure_level()

        app_proc = None
        worker_proc = None
        worker_stderr = tempfile.TemporaryFile()
        app_peaks: list[int] = []
        app_phys_lock = threading.Lock()
        current_app_pid: list[int | None] = [None]
        try:
            # 2. Start LocalModelWorker.py with P26-8 pixel bounds pinned.
            env = {
                "HOME": str(Path.home()),
                "PATH": "/usr/bin:/bin",
                "LC_CTYPE": "UTF-8",
                "HF_HOME": str(hf_home),
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "HF_HUB_DISABLE_TELEMETRY": "1",
                "ARCHIVE_MODEL_REPO": repo_id,
                "ARCHIVE_MODEL_REVISION": revision,
                "ARCHIVE_MODEL_SECRET": secret,
                "ARCHIVE_MODEL_MIN_PIXELS": str(V2_MIN_PIXELS),
                "ARCHIVE_MODEL_MAX_PIXELS": str(V2_MAX_PIXELS),
            }
            t_load0 = time.monotonic()
            worker_proc = subprocess.Popen(
                [str(worker_python), str(shim_path), str(WORKER_SCRIPT)],
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=worker_stderr,
            )
            port_line = worker_proc.stdout.readline().decode(errors="replace").strip()
            if not port_line.startswith("ARCHIVE_MODEL_PORT"):
                worker_stderr.seek(0)
                raise RuntimeError("LocalModelWorker failed: " + worker_stderr.read().decode(errors="replace")[-1500:])
            port = int(port_line.split()[1])
            cold_load_s = time.monotonic() - t_load0

            # Run ArchiveProcessor.app real Vision OCR concurrently while LocalModelWorker.py serves strips.
            stop_poll = threading.Event()
            samples: list[dict] = []

            def run_app_ocr_loop() -> None:
                while not stop_poll.is_set():
                    p = subprocess.Popen(
                        [str(app_bin), "--corpus-conversion", "read", str(read_req_json)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    with app_phys_lock:
                        current_app_pid[0] = p.pid
                    while p.poll() is None:
                        ru = rusage_v4(p.pid)
                        if ru:
                            app_peaks.append(ru["lifetime_max_phys_footprint_bytes"])
                        if stop_poll.is_set():
                            break
                        time.sleep(0.1)
                    ru = rusage_v4(p.pid)
                    if ru:
                        app_peaks.append(ru["lifetime_max_phys_footprint_bytes"])
                    p.wait(timeout=30)
                    with app_phys_lock:
                        current_app_pid[0] = None

            def poll_loop() -> None:
                while not stop_poll.is_set():
                    with app_phys_lock:
                        apid = current_app_pid[0]
                    a_ru = rusage_v4(apid) if apid else None
                    w_ru = rusage_v4(worker_proc.pid)
                    sw = read_swap_bytes()["used_bytes"]
                    pr = read_pressure_level()
                    if w_ru:
                        a_phys = a_ru["phys_footprint_bytes"] if a_ru else 0
                        a_max = a_ru["lifetime_max_phys_footprint_bytes"] if a_ru else 0
                        a_rss = a_ru["resident_size_bytes"] if a_ru else 0
                        samples.append({
                            "app_phys": a_phys,
                            "app_max": a_max,
                            "app_rss": a_rss,
                            "worker_phys": w_ru["phys_footprint_bytes"],
                            "worker_max": w_ru["lifetime_max_phys_footprint_bytes"],
                            "worker_rss": w_ru["resident_size_bytes"],
                            "combined_phys": a_phys + w_ru["phys_footprint_bytes"],
                            "swap_used": sw,
                            "pressure": pr,
                        })
                    stop_poll.wait(0.2)

            app_thread = threading.Thread(target=run_app_ocr_loop, daemon=True)
            poller = threading.Thread(target=poll_loop, daemon=True)
            app_thread.start()
            poller.start()

            latencies_s: list[float] = []
            valid_replies = 0
            try:
                for i in range(n_strips):
                    png_bytes = make_synthetic_strip_png(seed=100 + i)
                    body = json.dumps({
                        "image": base64.b64encode(png_bytes).decode("ascii"),
                        "prompt": prompt_text,
                        "max_tokens": 96,
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}/read",
                        data=body,
                        headers={"Authorization": secret, "Content-Type": "application/json"},
                    )
                    t0 = time.monotonic()
                    with urllib.request.urlopen(req, timeout=180) as resp:
                        reply = json.loads(resp.read().decode("utf-8"))
                    latencies_s.append(round(time.monotonic() - t0, 3))
                    if isinstance(reply.get("text"), str):
                        valid_replies += 1
            finally:
                stop_poll.set()
                poller.join(timeout=2.0)
                app_thread.join(timeout=30.0)

            # Final rusage snapshot before teardown
            w_final = rusage_v4(worker_proc.pid) or {}
            swap_end = read_swap_bytes()["used_bytes"]
            end_ts = time.time()

            worker_stderr.seek(0)
            stderr_text = worker_stderr.read().decode(errors="replace")
        finally:
            if worker_proc is not None:
                try:
                    if worker_proc.stdin:
                        worker_proc.stdin.close()
                    worker_proc.wait(timeout=10)
                except Exception:
                    worker_proc.kill()
                    worker_proc.wait(timeout=5)
            worker_stderr.close()

    pinned_info: dict = {}
    mlx_peaks: list[int] = []
    for line in stderr_text.splitlines():
        if line.startswith("PROBE_PINNED "):
            pinned_info = json.loads(line.split(" ", 1)[1])
        elif line.startswith("PROBE_MLX "):
            mlx_peaks.append(int(json.loads(line.split(" ", 1)[1])["mlx_peak_bytes"]))

    app_lifetime_max = max(app_peaks + [s["app_max"] for s in samples], default=0)
    worker_lifetime_max = max(
        [w_final.get("lifetime_max_phys_footprint_bytes", 0)] + [s["worker_max"] for s in samples]
    )
    concurrent_peak_phys = max((s["combined_phys"] for s in samples), default=0)
    swap_peak = max([swap_start, swap_end] + [s["swap_used"] for s in samples])
    pressure_peak = max([pressure_peak] + [s["pressure"] for s in samples])
    sleep_events = check_sleep_wake_events(start_ts, end_ts)

    pin_ok = (
        pinned_info.get("min_pixels") == V2_MIN_PIXELS
        and pinned_info.get("max_pixels") == V2_MAX_PIXELS
    )
    combined_lifetime_sum = app_lifetime_max + worker_lifetime_max
    return {
        "worker_script": str(WORKER_SCRIPT.relative_to(REPO)),
        "cold_load_s": round(cold_load_s, 3),
        "strips_run": n_strips,
        "valid_replies": valid_replies,
        "strip_latencies_s": latencies_s,
        "pinned_image_processor": pinned_info,
        "pin_ok": pin_ok,
        "app_lifetime_max_phys_bytes": app_lifetime_max,
        "worker_lifetime_max_phys_bytes": worker_lifetime_max,
        "concurrent_peak_phys_bytes": concurrent_peak_phys,
        "combined_lifetime_sum_bytes": combined_lifetime_sum,
        "combined_ram_gate_bytes": COMBINED_RAM_GATE_BYTES,
        "combined_ram_ok": (
            concurrent_peak_phys <= COMBINED_RAM_GATE_BYTES
            and combined_lifetime_sum <= COMBINED_RAM_GATE_BYTES
        ),
        "mlx_peak_bytes": max(mlx_peaks, default=0),
        "swap_start_bytes": swap_start,
        "swap_end_bytes": swap_end,
        "swap_peak_bytes": swap_peak,
        "swap_peak_delta_bytes": max(0, swap_peak - swap_start),
        "swap_signed_delta_bytes": swap_end - swap_start,
        "swap_ok": max(0, swap_peak - swap_start) <= SWAP_GROWTH_GATE_BYTES,
        "pressure_peak": pressure_peak,
        "sleep_wake_events": sleep_events,
    }


def run_e2e_book(
    *,
    panel_dir: Path,
    work_key: str,
    anon_name: str,
    fixed_bin: Path,
    strip_bin: Path,
    model_dir: Path,
    frozen_cfg: dict,
    scratch_root: Path,
    app_bin: Path,
) -> dict:
    """Measure true end-to-end whole-book wall time (fresh Vision OCR + uncached target-gated VLM + write)
    and isolated-host swap growth with a live concurrent headless ArchiveProcessor process."""
    from note_link_vlm_replay_v2 import _extract_book_peak_footprint_bytes, normalize_evidence

    src_pdf = panel_dir / "input" / work_key / "book.pdf"
    frozen_manifest_path = panel_dir / "frozen" / f"{work_key}_manifest.json"
    if not src_pdf.is_file() or not frozen_manifest_path.is_file():
        raise FileNotFoundError(f"Missing prepared PDF or frozen reference for {anon_name}")
    frozen_manifest = json.loads(frozen_manifest_path.read_text())
    ref_path = panel_dir / "frozen" / frozen_manifest["reference_file"]

    book_dir = scratch_root / anon_name
    if book_dir.exists():
        shutil.rmtree(book_dir)
    book_dir.mkdir(parents=True)
    scratch_pdf = book_dir / "book.pdf"
    shutil.copyfile(src_pdf, scratch_pdf)

    # Keep a live headless ArchiveProcessor process running alongside the whole-book run.
    app_proc = subprocess.Popen(
        [str(app_bin), "--corpus-conversion", "assemble-stream"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    swap_start = read_swap_bytes()["used_bytes"]
    start_ts = time.time()
    stop_poll = threading.Event()
    swap_samples: list[int] = [swap_start]
    pressure_samples: list[int] = [read_pressure_level()]
    app_max_samples: list[int] = []

    def monitor() -> None:
        while not stop_poll.is_set():
            swap_samples.append(read_swap_bytes()["used_bytes"])
            pressure_samples.append(read_pressure_level())
            ru = rusage_v4(app_proc.pid)
            if ru:
                app_max_samples.append(ru["lifetime_max_phys_footprint_bytes"])
            stop_poll.wait(2.0)

    mon_thread = threading.Thread(target=monitor, daemon=True)
    mon_thread.start()
    try:
        ready = app_proc.stdout.readline().strip()
        if '"ready":true' not in ready:
            raise RuntimeError(f"ArchiveProcessor headless stream failed: {ready!r}")

        # Stage A: Fresh whole-book Apple Vision OCR (NOT capture_s=0)
        raw_ev = book_dir / "raw_evidence.json"
        norm_ev = book_dir / "evidence.json"
        t_ocr0 = time.monotonic()
        subprocess.run([str(strip_bin), "capture", str(scratch_pdf), "-", str(raw_ev)], check=True)
        norm_ev.write_text(json.dumps(normalize_evidence(json.loads(raw_ev.read_text()))))
        vision_ocr_s = time.monotonic() - t_ocr0

        # Stage B: Target-gated VLM (uncached, zero tile cache!) + post-fix matching + scratch PDF write + readback
        manifest_path = book_dir / "manifest.json"
        manifest_path.write_text(json.dumps({
            "work_key": anon_name,
            "pdf": str(scratch_pdf),
            "evidence": str(norm_ev),
            "reference": str(ref_path),
        }))
        report_path = book_dir / "report.json"
        flags = frozen_cfg["replay_flags"]
        hf = str(Path.home() / "Library/Caches/ArchiveSuiteRehearsal/mlx-hf")
        env = os.environ | {"HF_HOME": hf, "ARCHIVE_MODEL_HF_HOME": hf, "HF_HUB_OFFLINE": "1"}
        t_replay0 = time.monotonic()
        subprocess.run(
            [
                str(MLX_PY),
                str(HERE / "note_link_vlm_replay_v2.py"),
                "book",
                "--manifest", str(manifest_path),
                "--model", str(model_dir),
                "--scratch", str(book_dir / "replay"),
                "--out", str(report_path),
                "--exact-bin", str(fixed_bin),
                "--strip-bin", str(strip_bin),
                "--route-mode", "targets",
                "--prune-tiles" if flags["prune_tiles"] else "--no-prune-tiles",
                "--tile-overlap-lines", str(flags["tile_overlap_lines"]),
                "--tile-min-height", str(flags["tile_min_height"]),
                "--tile-h-thresh", str(flags["tile_h_thresh"]),
            ],
            env=env,
            check=True,
        )
        replay_s = time.monotonic() - t_replay0
        report = json.loads(report_path.read_text())
    finally:
        stop_poll.set()
        mon_thread.join(timeout=3.0)
        try:
            if app_proc.stdin:
                app_proc.stdin.close()
            app_proc.wait(timeout=10)
        except Exception:
            app_proc.kill()
            app_proc.wait(timeout=5)

    swap_end = read_swap_bytes()["used_bytes"]
    end_ts = time.time()
    swap_peak = max(swap_samples + [swap_end])
    swap_peak_delta = max(0, swap_peak - swap_start)
    sleep_events = check_sleep_wake_events(start_ts, end_ts)
    worker_peak = _extract_book_peak_footprint_bytes(report) or 0
    app_peak = max(app_max_samples, default=0)
    timing = report.get("timing") or {}
    counts = report.get("counts") or {}
    routing = report.get("routing") or {}

    return {
        "book": anon_name,
        "pages": report.get("pages") or len(json.loads(norm_ev.read_text()).get("pages", [])),
        "vision_ocr_s": round(vision_ocr_s, 2),
        "replay_s": round(replay_s, 2),
        "total_e2e_s": round(vision_ocr_s + replay_s, 2),
        "routed_pages": routing.get("routed_pages", 0),
        "pages_with_tiles": routing.get("pages_with_tiles", 0),
        "tiles": timing.get("tiles", 0),
        "cached_tiles": timing.get("cached_tiles", 0),
        "cold_load_s": round(float(timing.get("cold_load_s", 0.0)), 2),
        "strip_render_s": round(float(timing.get("strip_render_s", 0.0)), 2),
        "vlm_infer_s": round(float(timing.get("vlm_infer_s", 0.0)), 2),
        "exact": counts.get("exact", 0),
        "wrong": counts.get("wrong", 0),
        "duplicates": counts.get("duplicates", 0),
        "scored_emitted": counts.get("scored_emitted", 0),
        "whole_book_emitted": counts.get("whole_book_emitted", 0),
        "worker_lifetime_max_phys_bytes": worker_peak,
        "app_lifetime_max_phys_bytes": app_peak,
        "combined_lifetime_sum_bytes": worker_peak + app_peak,
        "combined_ram_ok": (worker_peak + app_peak) <= COMBINED_RAM_GATE_BYTES,
        "swap_start_bytes": swap_start,
        "swap_end_bytes": swap_end,
        "swap_peak_bytes": swap_peak,
        "swap_peak_delta_bytes": swap_peak_delta,
        "swap_signed_delta_bytes": swap_end - swap_start,
        "swap_ok": swap_peak_delta <= SWAP_GROWTH_GATE_BYTES,
        "pressure_peak": max(pressure_samples, default=1),
        "sleep_wake_events": sleep_events,
    }


def build_scorecard(quiescence: dict, combined: dict, books: list[dict]) -> dict:
    """Aggregate all phases into the W52.proc-note-link-vlm-mac-verify scorecard."""
    max_combined_bytes = max(
        [combined["combined_lifetime_sum_bytes"]] + [b["combined_lifetime_sum_bytes"] for b in books]
    )
    max_swap_delta_bytes = max(
        [combined["swap_peak_delta_bytes"]] + [b["swap_peak_delta_bytes"] for b in books]
    )
    all_sleep = list(combined["sleep_wake_events"]) + [e for b in books for e in b["sleep_wake_events"]]
    gates = {
        "quiescent_host": bool(quiescence["quiescent"]),
        "no_sleep_wake": len(all_sleep) == 0,
        "p26_8_worker_pin": bool(combined["pin_ok"]),
        "combined_ram_le_10gb": max_combined_bytes <= COMBINED_RAM_GATE_BYTES,
        "isolated_swap_le_0_250_gib": max_swap_delta_bytes <= SWAP_GROWTH_GATE_BYTES,
        "zero_cached_tiles": all(b["cached_tiles"] == 0 for b in books),
        "zero_wrong_and_dups": all(b["wrong"] == 0 and b["duplicates"] == 0 for b in books),
    }
    return {
        "item": "W52.proc-note-link-vlm-mac-verify",
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "quiescence": quiescence,
        "combined_processor_worker": combined,
        "e2e_books": books,
        "summary": {
            "max_combined_lifetime_bytes": max_combined_bytes,
            "max_combined_lifetime_gb": round(max_combined_bytes / 1e9, 3),
            "max_swap_peak_delta_bytes": max_swap_delta_bytes,
            "max_swap_peak_delta_gib": round(max_swap_delta_bytes / (1024 ** 3), 4),
            "sleep_wake_event_count": len(all_sleep),
            "gates": gates,
            "all_gates_passed": all(gates.values()),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="W52.proc-note-link-vlm-mac-verify isolated-host harness")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_q = sub.add_parser("check-quiescence", help="Check whether the Mac is quiescent for isolated measurement")
    p_q.add_argument("--max-load-1m", type=float, default=4.0)

    p_run = sub.add_parser("run", help="Run full isolated-host verification")
    p_run.add_argument("--out", type=Path, required=True)
    p_run.add_argument("--panel-dir", type=Path, default=DEFAULT_PANEL_DIR)
    p_run.add_argument("--model-dir", type=Path, default=FROZEN_MODEL_DIR)
    p_run.add_argument("--frozen-cfg", type=Path, default=FROZEN_CFG_PATH)
    p_run.add_argument("--app-bin", type=Path, default=DEFAULT_APP_BIN)
    p_run.add_argument("--worker-python", type=Path, default=LOCAL_MODEL_PYTHON)
    p_run.add_argument("--books", nargs="+", default=["HVLDNXA4", "HDF8BLN6"],
                       help="Work keys from panel.json to run end-to-end (anonymized in output)")
    p_run.add_argument("--n-combined-strips", type=int, default=6)
    p_run.add_argument("--max-load-1m", type=float, default=4.0)
    p_run.add_argument("--skip-quiescence-check", action="store_true")
    p_run.add_argument("--combined-only", action="store_true",
                       help="Run only Phase 1 (P26-8 worker pin + combined ArchiveProcessor+worker RAM)")

    args = parser.parse_args(argv)
    if args.cmd == "check-quiescence":
        q = check_quiescence(max_load_1m=args.max_load_1m)
        print(json.dumps(q, indent=2))
        return 0 if q["quiescent"] else 2

    quiescence = check_quiescence(max_load_1m=args.max_load_1m)
    if not quiescence["quiescent"] and not args.skip_quiescence_check:
        print(json.dumps({"error": "host not quiescent", "quiescence": quiescence}, indent=2), file=sys.stderr)
        return 2

    combined = measure_combined_processor_and_worker(
        app_bin=args.app_bin,
        worker_python=args.worker_python,
        model_dir=args.model_dir,
        n_strips=args.n_combined_strips,
    )
    if args.combined_only:
        scorecard = build_scorecard(quiescence, combined, [])
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(scorecard, indent=2) + "\n")
        print(json.dumps(scorecard, indent=2))
        return 0 if combined["pin_ok"] and combined["combined_ram_ok"] else 1

    panel_doc = json.loads((args.panel_dir / "panel.json").read_text())
    anon_map: dict[str, str] = {}
    seen: dict[str, int] = {}
    for w in panel_doc["works"]:
        seen[w["stratum"]] = seen.get(w["stratum"], 0) + 1
        anon_map[w["work_key"]] = f"fresh-{w['stratum']}-{seen[w['stratum']]}"

    frozen_cfg = json.loads(args.frozen_cfg.read_text())

    from note_link_strip_compare import build_strip_bin
    from note_link_vlm_pilot import build_replay_bin

    with tempfile.TemporaryDirectory(prefix="nl-mac-verify-e2e-") as td:
        tmp = Path(td)
        fixed_bin = build_replay_bin(tmp / "bins/fixed")
        strip_bin = build_strip_bin(tmp / "bins/strip")
        book_rows: list[dict] = []
        for key in args.books:
            if key not in anon_map:
                raise ValueError(f"Unknown panel work key: {key}")
            row = run_e2e_book(
                panel_dir=args.panel_dir,
                work_key=key,
                anon_name=anon_map[key],
                fixed_bin=fixed_bin,
                strip_bin=strip_bin,
                model_dir=args.model_dir,
                frozen_cfg=frozen_cfg,
                scratch_root=tmp / "books",
                app_bin=args.app_bin,
            )
            book_rows.append(row)

    scorecard = build_scorecard(quiescence, combined, book_rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(scorecard, indent=2) + "\n")
    print(json.dumps(scorecard["summary"], indent=2))
    return 0 if scorecard["summary"]["all_gates_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
