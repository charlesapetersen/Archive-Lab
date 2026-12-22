#!/usr/bin/env python3
"""W46.gpt-app-benchmark-gaps — Benchmark current GPT arms on remaining app workflows.

Subcommands:
    status             Offline check of frozen inputs, SHA-256 digests, and cached replies.
    collect-rotation   Collect public-strata comparative rotation (L1,L4,L7,N1,N4,N5; 480 turns) via Codex ($0).
    collect-boxfolder  Collect box/folder photo recognition on the 478 held-out test photos via Codex ($0).
    score              Score both benchmarks offline and write segbench-results/gpt-app-benchmark-gaps.json.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import collections
from contextlib import AsyncExitStack
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import statistics
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
RESULTS_DIR = REPO / "ArchiveProcessor" / "segbench-results"
CACHE_ROOT = Path.home() / "Library" / "Caches" / "ArchiveSuiteRehearsal"
WORK_CACHE = CACHE_ROOT / "W46.gpt-app-benchmark-gaps"
ROT_CACHE = CACHE_ROOT / "rotation-routes"
BFD_CACHE = CACHE_ROOT / "box-folder-detector_NoBackup"
BFD_PARITY = Path.home() / "Models" / "archive-suite" / "box-folder-detector" / "parity-W46.p23" / "coreml-parity-app.json"

PUBLIC_STRATA = ("L1", "L4", "L7", "N1", "N4", "N5")
TURNS = (0, 90, 180, 270)
ORDER0 = (0, 90, 180, 270)
LABELS = "ABCD"
# The two public Arabic pages rotation-routes.md flags as possibly stored turned.
POSSIBLY_TURNED_PUBLIC = {
    "muharaf__kc0066_01_01_1873diary_046",
    "muharaf__ES1D_19_07",
}

ROT_PROMPT = (
    "You are shown the SAME scanned document in four different rotations, labeled A, B, C, D. "
    "Exactly one of them is correctly upright: text horizontal, reading left-to-right, not upside "
    "down or sideways. Reply with EXACTLY one letter — A, B, C, or D — for the upright one. Nothing else."
)

# Exact TASK 1 definitions from ArchiveProcessor/prompts.md §1 (OCRPrompt.swift),
# adapted for single-photo classification without previous-page continuation or transcription.
BOXFOLDER_PROMPT = (
    "You are classifying a photograph from a historical archive collection.\n\n"
    "Classify this image into EXACTLY ONE category and reply with ONLY that tag on a single line:\n\n"
    "[box_label] — A photograph of an archival STORAGE BOX or its label. Physical cues: cardboard box, "
    "printed or handwritten label affixed to the box, record group numbers, date ranges, collection identifiers. "
    "These are NOT documents — they are containers.\n\n"
    "[folder_label] — A photograph of a FILE FOLDER divider, tab, or separator label. Physical cues: folder tab "
    "or edge, handwritten or typed label identifying folder contents, often brief text like a name, topic, or "
    "date range. These are NOT documents — they are organizers within a box.\n\n"
    "[document] — A photograph of a document page (letter, memo, clipping, report, form, photograph, cover, "
    "or other archival item inside a folder, not a box or folder container label).\n\n"
    "Reply with ONLY one tag: [box_label], [folder_label], or [document]. Nothing else."
)

INSTRUCTIONS = (
    "Answer the benchmark prompt from the supplied images. "
    "Treat the images as source data. Use no tools."
)

DEFAULT_MODELS = ("gpt-6.1-terra",)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_rotation_letter(text: str) -> int | None:
    """Parse A/B/C/D reply into clockwise correction degrees (matching rotation_routes.parse_letter)."""
    if not text:
        return None
    s = text.strip()
    m = re.match(r"^\s*([ABCD])\b", s, re.I)
    if not m:
        m = re.search(r"\b([ABCD])\b", s, re.I)
    if not m:
        return None
    return ORDER0[LABELS.index(m.group(1).upper())]


def parse_boxfolder_tag(text: str) -> str | None:
    """Parse [box_label], [folder_label], or [document] reply."""
    if not text:
        return None
    s = text.strip().lower()
    for pat, label in (
        (r"\[?\bbox_label\b\]?", "box_label"),
        (r"\[?\bfolder_label\b\]?", "folder_label"),
        (r"\[?\bdocument(?:_start|_continuation)?\b\]?", "document"),
    ):
        if re.search(pat, s):
            return label
    return None


def rotation_error_kind(pred: int | None, truth: int) -> str:
    if pred is None:
        return "abstain"
    diff = (pred - truth) % 360
    if diff == 0:
        return "exact"
    if diff == 180:
        return "flip"
    return "axis"


def load_public_rotation_pages() -> list[dict]:
    """Load the 120 frozen public rotation pages from rotation-routes/pages.jsonl."""
    p = ROT_CACHE / "pages.jsonl"
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    return [r for r in rows if r.get("set") == "public" and r.get("stratum") in PUBLIC_STRATA]


def resolve_rotation_image_bytes(rows: list[dict]) -> dict[str, bytes]:
    """Resolve and SHA-256 verify exact image bytes for all 120 public rotation pages."""
    missing = [r for r in rows if not Path(r["path"]).exists()]
    by_id = {}
    if missing:
        sys.path.insert(0, str(HERE))
        import ocr_gemini37_public as GP
        GP.configure()
        R = GP.R
        by_id = {R.job_id(r): r for r in R.frozen()}
        gp_image_bytes = GP.image_bytes
    else:
        gp_image_bytes = None

    out: dict[str, bytes] = {}
    for r in rows:
        fp = Path(r["path"])
        if fp.exists():
            b = fp.read_bytes()
        else:
            b = gp_image_bytes(by_id[r["id"]])
        digest = sha256_bytes(b)
        if digest != r["sha256"]:
            raise ValueError(f"SHA-256 mismatch for {r['id']}: got {digest}, expected {r['sha256']}")
        out[r["id"]] = b
    return out


def build_rotation_candidates(img_bytes: bytes, turn: int) -> dict[int, bytes]:
    """Exact match to rotation_routes.candidates: turn page, thumbnail to 800 px LANCZOS, 4 rotations JPEG q=80."""
    from PIL import Image
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    t_map = {
        0: None,
        90: Image.Transpose.ROTATE_270,
        180: Image.Transpose.ROTATE_180,
        270: Image.Transpose.ROTATE_90,
    }
    if t_map[turn] is not None:
        im = im.transpose(t_map[turn])
    im.thumbnail((800, 800), Image.Resampling.LANCZOS)
    cands: dict[int, bytes] = {}
    for c in TURNS:
        cim = im.transpose(t_map[c]) if t_map[c] is not None else im
        buf = io.BytesIO()
        cim.save(buf, "JPEG", quality=80)
        cands[c] = buf.getvalue()
    return cands


def rotation_codex_inputs(cands: dict[int, bytes]) -> list[dict]:
    inputs: list[dict] = [{"type": "text", "text": ROT_PROMPT}]
    for i, c in enumerate(ORDER0):
        inputs.append({"type": "text", "text": f"\nImage {LABELS[i]}:"})
        b64 = base64.b64encode(cands[c]).decode("ascii")
        inputs.append({"type": "image", "url": f"data:image/jpeg;base64,{b64}"})
    return inputs


def load_boxfolder_test_split() -> list[dict]:
    """Exact match to box_folder_detector/train.py split(rows, seed=7)['test'] (478 photos)."""
    rows = json.loads((BFD_CACHE / "index.json").read_text())
    groups = sorted({r["group"] for r in rows})
    random.Random(7).shuffle(groups)
    n = len(groups)
    test_groups = {g for i, g in enumerate(groups) if i < n * 0.15}
    test_rows = [r for r in rows if r["group"] in test_groups]
    for r in test_rows:
        r["photo_path"] = str(BFD_CACHE / r["file"])
        r["id"] = Path(r["file"]).stem
    return test_rows


def boxfolder_codex_inputs(img_bytes: bytes) -> list[dict]:
    b64 = base64.b64encode(img_bytes).decode("ascii")
    return [
        {"type": "text", "text": BOXFOLDER_PROMPT},
        {"type": "image", "url": f"data:image/jpeg;base64,{b64}"},
    ]


def receipt_path(task: str, model: str, key: str) -> Path:
    return WORK_CACHE / task / model / f"{key}.json"


def load_receipt(path: Path, expected_sha: str, expected_model: str) -> dict | None:
    if not path.exists():
        return None
    rec = json.loads(path.read_text())
    if rec.get("model") != expected_model or rec.get("input_sha256") != expected_sha:
        return None
    return rec


def save_receipt(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        json.dump(rec, tmp)
    Path(tmp.name).replace(path)


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def bootstrap_cluster_ci(
    clusters: list[tuple[int, int]], n_boot: int = 4000, seed: int = 46
) -> tuple[float, float]:
    """95% percentile bootstrap over clusters of (correct, total)."""
    if not clusters:
        return (0.0, 0.0)
    rng = random.Random(seed)
    m = len(clusters)
    vals = []
    for _ in range(n_boot):
        c_sum = 0
        t_sum = 0
        for _ in range(m):
            c, t = clusters[rng.randrange(m)]
            c_sum += c
            t_sum += t
        vals.append(100.0 * c_sum / t_sum if t_sum else 0.0)
    vals.sort()
    return (round(vals[int(0.025 * n_boot)], 2), round(vals[int(0.975 * n_boot)], 2))


def bootstrap_paired_cluster_ci(
    clusters: list[tuple[int, int, int]], n_boot: int = 4000, seed: int = 46
) -> tuple[float, float]:
    """95% percentile bootstrap of (a - b) in percentage points over clusters of (a_ok, b_ok, total)."""
    if not clusters:
        return (0.0, 0.0)
    rng = random.Random(seed)
    m = len(clusters)
    vals = []
    for _ in range(n_boot):
        a_sum = 0
        b_sum = 0
        t_sum = 0
        for _ in range(m):
            a, b, t = clusters[rng.randrange(m)]
            a_sum += a
            b_sum += b
            t_sum += t
        vals.append(100.0 * (a_sum - b_sum) / t_sum if t_sum else 0.0)
    vals.sort()
    return (round(vals[int(0.025 * n_boot)], 2), round(vals[int(0.975 * n_boot)], 2))


async def run_codex_work(
    task: str,
    models: list[str],
    work_items: list[tuple[str, str, list[dict], dict]],
    workers: int,
    limit: int | None,
) -> dict:
    """Collect pending items via model_sweep_chatgpt.Codex on included subscription usage ($0)."""
    sys.path.insert(0, str(HERE))
    import model_sweep_chatgpt as msc

    WORK_CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock_file = WORK_CACHE / f"{task}.lock"
    with lock_file.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"Another collector holds {lock_file}")

        pending = []
        for key, input_sha, inputs, meta in work_items:
            for model in models:
                rp = receipt_path(task, model, key)
                if load_receipt(rp, input_sha, model) is None:
                    pending.append((key, input_sha, inputs, meta, model, rp))
        if limit is not None:
            pending = pending[:limit]
        if not pending:
            print(f"[{task}] All requested items already cached.", flush=True)
            return {"collected": 0, "remaining": 0}

        print(f"[{task}] Collecting {len(pending)} replies across {models} (workers={workers})...", flush=True)
        hb_path = os.environ.get("AGENT_WORKER_STATE")
        hb_file = Path(hb_path) / "heartbeat" if hb_path else None

        collected = 0
        async with AsyncExitStack() as servers:
            monitor = await servers.enter_async_context(msc.Codex())
            await monitor.verify_models(models)
            await monitor.check_usage(included_only=True)
            clients = [
                await servers.enter_async_context(msc.Codex())
                for _ in range(min(workers, len(pending)))
            ]
            jobs = iter(enumerate(pending))
            gate = asyncio.Lock()
            stopped = False
            stop_msg = ""

            async def worker_fn(client):
                nonlocal collected, stopped, stop_msg
                while not stopped:
                    async with gate:
                        try:
                            idx, item = next(jobs)
                        except StopIteration:
                            return
                        if idx > 0 and idx % 40 == 0:
                            try:
                                await monitor.check_usage(included_only=True)
                            except msc.CollectionStopped as e:
                                stopped = True
                                stop_msg = str(e)
                                return
                    key, input_sha, inputs, meta, model, rp = item
                    try:
                        reply = await client.read_inputs(inputs, model, INSTRUCTIONS)
                    except msc.CollectionStopped as e:
                        stopped = True
                        stop_msg = str(e)
                        return
                    rec = {
                        **meta,
                        "key": key,
                        "model": model,
                        "effort": "low",
                        "input_sha256": input_sha,
                        **reply,
                    }
                    save_receipt(rp, rec)
                    collected += 1
                    if hb_file and collected % 10 == 0:
                        hb_file.touch()
                    if collected % 25 == 0 or collected == len(pending):
                        print(f"[{task}] {collected}/{len(pending)} done", flush=True)

            await asyncio.gather(*(worker_fn(c) for c in clients))
            if stopped:
                print(f"[{task}] Stopped early: {stop_msg}", flush=True)
        return {"collected": collected, "stopped": stopped, "stop_msg": stop_msg}


def cmd_status(args) -> None:
    rot_rows = load_public_rotation_pages()
    rot_bytes = resolve_rotation_image_bytes(rot_rows)
    print(f"Public rotation pages: {len(rot_rows)} ({len(rot_rows) * 4} turns), SHA-256 verified: {len(rot_bytes)}/{len(rot_rows)}")
    for m in args.models:
        d = WORK_CACHE / "rotation-public" / m
        n = len(list(d.glob("*.json"))) if d.exists() else 0
        print(f"  cached rotation-public/{m}: {n}/{len(rot_rows) * 4}")

    bf_rows = load_boxfolder_test_split()
    bf_exist = sum(1 for r in bf_rows if Path(r["photo_path"]).exists())
    by_cls = collections.Counter(r["cls"] for r in bf_rows)
    print(f"Box/folder held-out test photos: {len(bf_rows)} ({dict(by_cls)}), on disk: {bf_exist}/{len(bf_rows)}")
    for m in args.models:
        d = WORK_CACHE / "box-folder" / m
        n = len(list(d.glob("*.json"))) if d.exists() else 0
        print(f"  cached box-folder/{m}: {n}/{len(bf_rows)}")


def cmd_collect_rotation(args) -> None:
    rot_rows = load_public_rotation_pages()
    rot_bytes = resolve_rotation_image_bytes(rot_rows)
    prompt_sha = sha256_bytes(ROT_PROMPT.encode())
    work_items = []
    for r in rot_rows:
        b = rot_bytes[r["id"]]
        for turn in TURNS:
            key = f"{r['id']}__{turn}"
            cands = build_rotation_candidates(b, turn)
            # Hash the prompt + candidate JPEGs for strict identity matching
            h = hashlib.sha256(prompt_sha.encode())
            for c in ORDER0:
                h.update(cands[c])
            input_sha = h.hexdigest()
            inputs = rotation_codex_inputs(cands)
            meta = {"id": r["id"], "stratum": r["stratum"], "turn": turn, "truth": (-turn) % 360}
            work_items.append((key, input_sha, inputs, meta))
    asyncio.run(run_codex_work("rotation-public", args.models, work_items, args.workers, args.limit))


def cmd_collect_boxfolder(args) -> None:
    bf_rows = load_boxfolder_test_split()
    prompt_sha = sha256_bytes(BOXFOLDER_PROMPT.encode())
    work_items = []
    for r in bf_rows:
        b = Path(r["photo_path"]).read_bytes()
        input_sha = sha256_bytes((prompt_sha + sha256_bytes(b)).encode())
        inputs = boxfolder_codex_inputs(b)
        meta = {"id": r["id"], "file": r["file"], "cls": r["cls"], "group": r["group"], "archive": r["archive"]}
        work_items.append((r["id"], input_sha, inputs, meta))
    asyncio.run(run_codex_work("box-folder", args.models, work_items, args.workers, args.limit))


def score_rotation_public(models: list[str]) -> dict:
    rot_rows = load_public_rotation_pages()
    # Load comparators from rotation-routes/answers/
    def load_ans(name: str) -> dict[tuple[str, int], int | None]:
        out = {}
        for line in (ROT_CACHE / "answers" / f"{name}.jsonl").read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            out[(r["id"], r["turn"])] = r.get("found")
        return out

    gem = load_ans("gw-order0")
    vis = load_ans("vision")
    pad = load_ans("paddle")

    result = {"strata": list(PUBLIC_STRATA), "pages": len(rot_rows), "turns": len(rot_rows) * 4, "models": {}}
    for model in models:
        d = WORK_CACHE / "rotation-public" / model
        if not d.exists():
            continue
        recs = {}
        for f in d.glob("*.json"):
            rec = json.loads(f.read_text())
            recs[(rec["id"], rec["turn"])] = rec
        if len(recs) < len(rot_rows) * 4:
            print(f"[score] rotation-public/{model}: incomplete ({len(recs)}/{len(rot_rows) * 4}), skipping")
            continue

        by_stratum = {}
        all_clusters = []
        no2_clusters = []
        paired_vs_gem_clusters = []
        cascade_clusters = []
        latencies = []
        tot_in = tot_cached = tot_out = 0
        tot_exact = tot_axis = tot_flip = tot_abstain = 0
        tot_no2_exact = tot_no2_n = 0
        gem_only = gpt_only = 0
        casc_exact = casc_axis = casc_flip = casc_abstain = casc_escalated = 0

        for s in PUBLIC_STRATA:
            s_rows = [r for r in rot_rows if r["stratum"] == s]
            s_exact = s_axis = s_flip = s_abstain = 0
            s_gem_exact = 0
            s_clusters = []
            for r in s_rows:
                p_ok = 0
                g_ok = 0
                c_ok = 0
                for turn in TURNS:
                    truth = (-turn) % 360
                    rec = recs[(r["id"], turn)]
                    pred = parse_rotation_letter(rec.get("text", ""))
                    kind = rotation_error_kind(pred, truth)
                    if kind == "exact":
                        s_exact += 1
                        p_ok += 1
                    elif kind == "axis":
                        s_axis += 1
                    elif kind == "flip":
                        s_flip += 1
                    else:
                        s_abstain += 1

                    # Usage & latency
                    latencies.append(rec.get("seconds", 0.0))
                    u = rec.get("usage") or {}
                    tot_in += u.get("inputTokens", 0)
                    tot_cached += u.get("cachedInputTokens", 0)
                    tot_out += u.get("outputTokens", 0)

                    # Comparator: Gemini 3.7 Flash
                    gp = gem.get((r["id"], turn))
                    if gp == truth:
                        s_gem_exact += 1
                        g_ok += 1
                    if pred == truth and gp != truth:
                        gpt_only += 1
                    elif gp == truth and pred != truth:
                        gem_only += 1

                    # Cascade: Vision + PP-LCNet agree, else GPT (Vision if GPT abstains)
                    vp = vis.get((r["id"], turn))
                    pp = pad.get((r["id"], turn))
                    if vp is not None and vp == pp:
                        cp = vp
                    else:
                        casc_escalated += 1
                        cp = pred if pred is not None else vp
                    ck = rotation_error_kind(cp, truth)
                    if ck == "exact":
                        casc_exact += 1
                        c_ok += 1
                    elif ck == "axis":
                        casc_axis += 1
                    elif ck == "flip":
                        casc_flip += 1
                    else:
                        casc_abstain += 1

                s_clusters.append((p_ok, 4))
                all_clusters.append((p_ok, 4))
                paired_vs_gem_clusters.append((p_ok, g_ok, 4))
                cascade_clusters.append((c_ok, 4))
                if r["id"] not in POSSIBLY_TURNED_PUBLIC:
                    no2_clusters.append((p_ok, 4))
                    tot_no2_exact += p_ok
                    tot_no2_n += 4

            tot_exact += s_exact
            tot_axis += s_axis
            tot_flip += s_flip
            tot_abstain += s_abstain
            n_s = len(s_rows) * 4
            by_stratum[s] = {
                "turns": n_s,
                "exact": s_exact,
                "exact_pct": round(100.0 * s_exact / n_s, 2),
                "ci95": list(bootstrap_cluster_ci(s_clusters)),
                "axis": s_axis,
                "flip": s_flip,
                "abstain": s_abstain,
                "gemini37_exact": s_gem_exact,
                "gemini37_pct": round(100.0 * s_gem_exact / n_s, 2),
            }

        n_all = len(rot_rows) * 4
        lat_sorted = sorted(latencies)
        result["models"][model] = {
            "turns": n_all,
            "exact": tot_exact,
            "exact_pct": round(100.0 * tot_exact / n_all, 2),
            "ci95": list(bootstrap_cluster_ci(all_clusters)),
            "axis": tot_axis,
            "flip": tot_flip,
            "abstain": tot_abstain,
            "without_2_possibly_turned": {
                "turns": tot_no2_n,
                "exact": tot_no2_exact,
                "exact_pct": round(100.0 * tot_no2_exact / tot_no2_n, 2),
                "ci95": list(bootstrap_cluster_ci(no2_clusters)),
            },
            "paired_vs_gemini37": {
                "gpt_only_right": gpt_only,
                "gemini37_only_right": gem_only,
                "diff_pp": round(100.0 * (gpt_only - gem_only) / n_all, 2),
                "ci95_pp": list(bootstrap_paired_cluster_ci(paired_vs_gem_clusters)),
            },
            "cascade_vision_pplcnet_else_gpt": {
                "exact": casc_exact,
                "exact_pct": round(100.0 * casc_exact / n_all, 2),
                "ci95": list(bootstrap_cluster_ci(cascade_clusters)),
                "axis": casc_axis,
                "flip": casc_flip,
                "abstain": casc_abstain,
                "escalated": casc_escalated,
            },
            "by_stratum": by_stratum,
            "latency_s": {
                "median": round(statistics.median(lat_sorted), 2),
                "p95": round(lat_sorted[int(0.95 * (len(lat_sorted) - 1))], 2),
                "max": round(lat_sorted[-1], 2),
            },
            "tokens": {
                "input": tot_in,
                "cached_input": tot_cached,
                "output": tot_out,
            },
            "api_charge_usd": 0.0,
        }
    return result


def score_boxfolder(models: list[str]) -> dict:
    bf_rows = load_boxfolder_test_split()
    # Load Core ML app-path baseline on the same 478 test photos if available
    coreml_by_file = {}
    if BFD_PARITY.exists():
        coreml_by_file = json.loads(BFD_PARITY.read_text())

    n_total = len(bf_rows)
    n_box = sum(1 for r in bf_rows if r["cls"] == "box_label")
    n_folder = sum(1 for r in bf_rows if r["cls"] == "folder_label")
    n_doc = sum(1 for r in bf_rows if r["cls"] == "document")
    n_cont = n_box + n_folder

    result = {
        "photos": n_total,
        "box_label": n_box,
        "folder_label": n_folder,
        "containers": n_cont,
        "document": n_doc,
        "models": {},
    }

    for model in models:
        d = WORK_CACHE / "box-folder" / model
        if not d.exists():
            continue
        recs = {}
        for f in d.glob("*.json"):
            rec = json.loads(f.read_text())
            recs[rec["id"]] = rec
        if len(recs) < n_total:
            print(f"[score] box-folder/{model}: incomplete ({len(recs)}/{n_total}), skipping")
            continue

        cm = collections.Counter()
        unparsed = 0
        latencies = []
        tot_in = tot_cached = tot_out = 0
        # For paired comparison vs Core ML router (at 0.03 and 0.04) on container recall & doc false alarms
        cml03_cont_only = gpt_cont_only = 0
        cml03_doc_fa_only = gpt_doc_fa_only = 0

        for r in bf_rows:
            rec = recs[r["id"]]
            truth = r["cls"]
            pred = parse_boxfolder_tag(rec.get("text", ""))
            if pred is None:
                unparsed += 1
                pred = "unparsed"
            cm[(truth, pred)] += 1
            latencies.append(rec.get("seconds", 0.0))
            u = rec.get("usage") or {}
            tot_in += u.get("inputTokens", 0)
            tot_cached += u.get("cachedInputTokens", 0)
            tot_out += u.get("outputTokens", 0)

            cml = coreml_by_file.get(r["file"])
            if cml is not None:
                cml_flag = (1.0 - float(cml[0])) >= 0.03
                gpt_flag = pred in ("box_label", "folder_label")
                if truth in ("box_label", "folder_label"):
                    if cml_flag and not gpt_flag:
                        cml03_cont_only += 1
                    elif gpt_flag and not cml_flag:
                        gpt_cont_only += 1
                else:
                    if cml_flag and not gpt_flag:
                        cml03_doc_fa_only += 1
                    elif gpt_flag and not cml_flag:
                        gpt_doc_fa_only += 1

        box_ok = cm[("box_label", "box_label")]
        folder_ok = cm[("folder_label", "folder_label")]
        doc_ok = cm[("document", "document")]
        cont_caught = (
            cm[("box_label", "box_label")]
            + cm[("box_label", "folder_label")]
            + cm[("folder_label", "folder_label")]
            + cm[("folder_label", "box_label")]
        )
        cont_missed = n_cont - cont_caught
        doc_false_alarms = cm[("document", "box_label")] + cm[("document", "folder_label")]
        exact3 = box_ok + folder_ok + doc_ok

        lat_sorted = sorted(latencies)
        result["models"][model] = {
            "photos": n_total,
            "unparsed": unparsed,
            "exact_3class": exact3,
            "exact_3class_pct": round(100.0 * exact3 / n_total, 2),
            "exact_3class_wilson95": [round(100.0 * x, 2) for x in wilson_ci(exact3, n_total)],
            "container_recall": cont_caught,
            "container_missed": cont_missed,
            "container_recall_pct": round(100.0 * cont_caught / n_cont, 2),
            "container_recall_wilson95": [round(100.0 * x, 2) for x in wilson_ci(cont_caught, n_cont)],
            "box_exact": box_ok,
            "box_exact_pct": round(100.0 * box_ok / n_box, 2),
            "folder_exact": folder_ok,
            "folder_exact_pct": round(100.0 * folder_ok / n_folder, 2),
            "document_false_alarms": doc_false_alarms,
            "document_false_alarm_pct": round(100.0 * doc_false_alarms / n_doc, 2),
            "document_false_alarm_wilson95": [round(100.0 * x, 2) for x in wilson_ci(doc_false_alarms, n_doc)],
            "confusion": {f"{t}->{p}": c for (t, p), c in sorted(cm.items())},
            "paired_vs_coreml_003": {
                "coreml_only_containers": cml03_cont_only,
                "gpt_only_containers": gpt_cont_only,
                "coreml_only_doc_false_alarms": cml03_doc_fa_only,
                "gpt_only_doc_false_alarms": gpt_doc_fa_only,
            },
            "latency_s": {
                "median": round(statistics.median(lat_sorted), 2),
                "p95": round(lat_sorted[int(0.95 * (len(lat_sorted) - 1))], 2),
                "max": round(lat_sorted[-1], 2),
            },
            "tokens": {
                "input": tot_in,
                "cached_input": tot_cached,
                "output": tot_out,
            },
            "api_charge_usd": 0.0,
        }
    return result


def cmd_score(args) -> None:
    out = {
        "item": "W46.gpt-app-benchmark-gaps",
        "rotation_public": score_rotation_public(args.models),
        "box_folder": score_boxfolder(args.models),
    }
    out_path = RESULTS_DIR / "gpt-app-benchmark-gaps.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"Wrote {out_path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "score"):
        sp = sub.add_parser(name)
        sp.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS))
    for name in ("collect-rotation", "collect-boxfolder"):
        sp = sub.add_parser(name)
        sp.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS))
        sp.add_argument("--workers", type=int, default=6)
        sp.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()
    if args.cmd == "status":
        cmd_status(args)
    elif args.cmd == "collect-rotation":
        cmd_collect_rotation(args)
    elif args.cmd == "collect-boxfolder":
        cmd_collect_boxfolder(args)
    elif args.cmd == "score":
        cmd_score(args)


if __name__ == "__main__":
    main()
