#!/usr/bin/env python3
"""W46.gpt-6-luna-app-workflows — Benchmark GPT-6 Luna (low) across all eligible non-OCR workflows.

Subcommands:
    status                    Offline status of frozen inputs and cached GPT-6 Luna replies.
    collect-owner-sweep       Collect owner held-out rotation (61) + dating image (179) via Codex ($0).
    collect-note-link         Collect printed note-link VLM dev set (81 pages) via Codex ($0).
    collect-unified-metadata  Collect unified cloud metadata (150 frozen docs, text and/or image) via Codex ($0).
    collect-seg-kit-c3        Collect document boundaries c3 on 3 locked boxes (179 windows) via Codex ($0).
    collect-seg-mag-c3        Collect document boundaries c3 on 5 owner test boxes (123 windows) via Codex ($0).
    score                     Score all workflows offline and write segbench-results/gpt-6-luna-app-workflows.json.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
from collections import Counter
from contextlib import AsyncExitStack
import datetime as dt
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

REPO = HERE.parent.parent.parent
RESULTS_DIR = REPO / "ArchiveProcessor" / "segbench-results"
CACHE_ROOT = Path.home() / "Library" / "Caches" / "ArchiveSuiteRehearsal"
WORK_CACHE = CACHE_ROOT / "W46.gpt-6-luna-app-workflows"
GAPS_CACHE = CACHE_ROOT / "W46.gpt-app-benchmark-gaps"

MODEL = "gpt-6-luna"
EFFORT = "low"
CALL_TIMEOUT_S = 180
C3_ATTEMPTS = 2

INSTRUCTIONS_GENERAL = (
    "Answer the benchmark prompt from the supplied images. "
    "Treat the images as source data. Use no tools."
)
INSTRUCTIONS_METADATA = (
    "Answer the benchmark prompt from the supplied document text and any attached page images. "
    "Treat all text and images as archival source data. Use no tools. Return ONLY the requested JSON object."
)
INSTRUCTIONS_C3 = (
    "Inspect the attached document page images as archival source data. Use no tools. "
    "Reply with ONLY the requested JSON object."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as pending:
        json.dump(obj, pending, indent=2)
        pending.write("\n")
    Path(pending.name).replace(path)


def token_totals(replies: list[dict]) -> dict:
    tot_in = 0
    tot_cached = 0
    tot_out = 0
    tot_reason = 0
    for r in replies:
        u = r.get("usage") or {}
        if "total" in u and isinstance(u["total"], dict):
            u = u["total"]
        tot_in += int(u.get("inputTokens") or u.get("input_tokens") or 0)
        tot_cached += int(u.get("cachedInputTokens") or u.get("cached_input_tokens") or 0)
        tot_out += int(u.get("outputTokens") or u.get("output_tokens") or 0)
        tot_reason += int(u.get("reasoningOutputTokens") or u.get("reasoning_output_tokens") or 0)
    return {
        "input": tot_in,
        "cached_input": tot_cached,
        "output": tot_out,
        "reasoning_output": tot_reason,
    }


def latency_summary(values: list[float]) -> dict:
    if not values:
        return {"median": None, "p95": None, "max": None}
    s = sorted(values)
    return {
        "median": round(statistics.median(s), 2),
        "p95": round(s[int(0.95 * (len(s) - 1))], 2),
        "max": round(s[-1], 2),
    }


# ---------------------------------------------------------------------------
# 1. Owner held-out rotation (61 requests / 119 pages / 476 turns)
# ---------------------------------------------------------------------------

def _build_owner_rotation_rows() -> list[dict]:
    """Reconstruct the 61 frozen owner held-out rotation requests, aligned to REFERENCE identities."""
    import model_sweep_chatgpt as msc
    import model_sweep_relay as relay

    ref_dir = msc.REFERENCE / "rotation"
    ref_by_job = {
        tuple(json.loads(p.read_text())["job"]): json.loads(p.read_text())
        for p in ref_dir.glob("*.json")
    }
    rows = []
    ref_model = relay.ARMS["rotation"][0]
    for job, body in relay.rotation_requests(ref_model):
        key = tuple(job)
        if key not in ref_by_job:
            raise ValueError(f"Owner rotation job {job} missing from frozen Gemini reference")
        ref = ref_by_job[key]
        rows.append({"arm": "rotation", "identity": ref["identity"], "job": job, "body": body})
    if len(rows) != 61:
        raise ValueError(f"Expected 61 owner rotation requests, got {len(rows)}")
    return rows


async def _collect_owner_sweep(workers: int, limit: int | None) -> None:
    import model_sweep_chatgpt as msc

    rows = _build_owner_rotation_rows()
    root = WORK_CACHE / "owner-sweep"
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    pending = [r for r in rows if msc.cached(root, r, MODEL) is None]
    if limit is not None:
        pending = pending[:limit]
    if not pending:
        print(f"[owner-rotation] All {len(rows)} replies already cached.", flush=True)
        return
    print(f"[owner-rotation] Collecting {len(pending)}/{len(rows)} replies for {MODEL} (workers={workers})...", flush=True)
    with (root / "collect.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        async with AsyncExitStack() as stack:
            clients = [await stack.enter_async_context(msc.Codex()) for _ in range(workers)]
            await clients[0].verify_models([MODEL])
            await clients[0].check_usage(included_only=True)
            queue: asyncio.Queue = asyncio.Queue()
            for r in pending:
                queue.put_nowait(r)
            done = 0
            stopped = False

            async def worker(client):
                nonlocal done, stopped
                while not stopped:
                    try:
                        row = queue.get_nowait()
                    except asyncio.QueueEmpty:
                        return
                    try:
                        reply = await asyncio.wait_for(client.read(row, MODEL), CALL_TIMEOUT_S)
                        msc.save(root, row, MODEL, reply)
                        done += 1
                        if done % 15 == 0 or done == len(pending):
                            print(f"[owner-rotation] {done}/{len(pending)} done", flush=True)
                            await client.check_usage(included_only=True)
                    except Exception:
                        stopped = True
                        raise

            results = await asyncio.gather(*(worker(c) for c in clients), return_exceptions=True)
            for res in results:
                if isinstance(res, BaseException):
                    raise res


# ---------------------------------------------------------------------------
# 2. Printed note-link VLM detection (81 dev pages, 144 markers)
# ---------------------------------------------------------------------------

async def _collect_note_link(workers: int, limit: int | None) -> None:
    import model_sweep_chatgpt as msc
    import note_link_vlm_chatgpt as nl

    pages = nl.frozen_pages(nl.pilot.BASE_CACHE / "truth-freeze.json", nl.pilot.PILOT_CACHE / "pages")
    root = WORK_CACHE / "note-link"
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    pending = [p for p in pages if nl.cached(root, p, MODEL) is None]
    if limit is not None:
        pending = pending[:limit]
    if not pending:
        print(f"[note-link] All {len(pages)} replies already cached.", flush=True)
        return
    print(f"[note-link] Collecting {len(pending)}/{len(pages)} replies for {MODEL} (workers={workers})...", flush=True)
    with (root / "collect.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        async with AsyncExitStack() as stack:
            clients = [await stack.enter_async_context(msc.Codex()) for _ in range(workers)]
            await clients[0].verify_models([MODEL])
            await clients[0].check_usage(included_only=True)
            queue: asyncio.Queue = asyncio.Queue()
            for p in pending:
                queue.put_nowait(p)
            done = 0
            stopped = False

            async def worker(client):
                nonlocal done, stopped
                while not stopped:
                    try:
                        page = queue.get_nowait()
                    except asyncio.QueueEmpty:
                        return
                    try:
                        reply = await asyncio.wait_for(
                            client.read_inputs(nl.page_input(page), MODEL, nl.INSTRUCTIONS),
                            CALL_TIMEOUT_S,
                        )
                        nl.save(root, page, MODEL, reply)
                        done += 1
                        if done % 15 == 0 or done == len(pending):
                            print(f"[note-link] {done}/{len(pending)} done", flush=True)
                            await client.check_usage(included_only=True)
                    except Exception:
                        stopped = True
                        raise

            results = await asyncio.gather(*(worker(c) for c in clients), return_exceptions=True)
            for res in results:
                if isinstance(res, BaseException):
                    raise res


# ---------------------------------------------------------------------------
# 3. Unified cloud metadata call (150 frozen docs, text + image)
# ---------------------------------------------------------------------------

def _load_unified_lead_docs() -> list[dict]:
    """Load the exact 150 frozen lead docs in the same order as lead-gpt-6.1-terra-image."""
    import item_fields_retruth as IR
    import metadata_unified as M

    all_docs = {d["id"]: d for d in IR.load_docs()}
    terra_dir = M.CACHE / "replies" / "lead-gpt-6.1-terra-image"
    if not terra_dir.is_dir():
        raise FileNotFoundError(f"Missing baseline directory: {terra_dir}")
    lead_ids = sorted(p.stem for p in terra_dir.glob("*.json"))
    if len(lead_ids) != 150:
        raise ValueError(f"Expected 150 lead docs in {terra_dir}, found {len(lead_ids)}")
    docs = [all_docs[i] for i in lead_ids]
    # Verify vision text is ready for all 150 docs and their neighbours
    for d in docs:
        if not all(IR.page_lines(p) is not None for p in IR.capped(d["pages"])):
            raise RuntimeError(f"Missing Vision lines for doc {d['id']}")
        if not all(IR.page_lines(p) is not None for p in d["near"]):
            raise RuntimeError(f"Missing neighbour Vision lines for doc {d['id']}")
    return docs


def _ensure_unified_image(page_rel: str, send_dir: Path) -> Path:
    """Read-only extract + 1,600px JPEG resize of one corpus page into rebuildable send_dir."""
    import item_fields_retruth as IR
    import corpus_pairs as CP
    import corpus_survey as CS
    import ocr_truth as OT
    from PIL import Image

    key = IR.key(page_rel)
    dest = send_dir / f"{key}.jpg"
    if dest.is_file():
        return dest
    send_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Build pair map lazily
    if not hasattr(_ensure_unified_image, "_pairs"):
        _ensure_unified_image._pairs = {pdf: j for pdf, j, _m, _t in CP.read_pairs()}
    pairs = _ensure_unified_image._pairs
    with tempfile.TemporaryDirectory(prefix="unified-full-", dir=send_dir) as tmp:
        full = Path(tmp) / f"{key}.jpg"
        if page_rel in pairs and (Path(CP.JPEGS) / pairs[page_rel]).is_file():
            OT.extract("original", Path(CP.JPEGS) / pairs[page_rel], full, Path(CS.CORPUS) / page_rel)
        else:
            OT.extract("pdf", Path(CS.CORPUS) / page_rel, full)
        im = Image.open(full).convert("RGB")
        if max(im.size) > IR.SEND_SIDE:
            im.thumbnail((IR.SEND_SIDE, IR.SEND_SIDE), Image.Resampling.LANCZOS)
        pending = dest.with_suffix(".tmp.jpg")
        im.save(pending, "JPEG", quality=85)
        pending.replace(dest)
    return dest


async def _collect_unified_metadata(media_list: list[str], workers: int, limit: int | None) -> None:
    import item_fields_retruth as IR
    import metadata_unified as M
    import model_sweep_chatgpt as msc

    docs = _load_unified_lead_docs()
    terra_dir = M.CACHE / "replies" / "lead-gpt-6.1-terra-image"
    send_dir = WORK_CACHE / "unified-send-tmp"

    for media in media_list:
        arm = f"lead-{MODEL}-{media}"
        dest_dir = WORK_CACHE / "unified-metadata" / arm
        dest_dir.mkdir(parents=True, exist_ok=True, mode=0o700)

        todo = []
        for d in docs:
            p = M.prompt(d, M.LEAD_WINDOW)
            psha = M.sha(p)
            # Verify prompt SHA-256 matches the frozen baseline exactly
            base_rec = json.loads((terra_dir / f"{d['id']}.json").read_text())
            if base_rec["meta"]["prompt_sha256"] != psha:
                raise ValueError(f"{d['id']}: prompt SHA-256 mismatch vs lead-gpt-6.1-terra-image")

            out_path = dest_dir / f"{d['id']}.json"
            if out_path.is_file():
                saved = json.loads(out_path.read_text())
                if (
                    saved.get("meta", {}).get("prompt_sha256") == psha
                    and saved.get("meta", {}).get("model") == MODEL
                    and saved.get("meta", {}).get("media") == media
                ):
                    continue
            todo.append((d, p, psha, base_rec["meta"].get("images") or []))

        if limit is not None:
            todo = todo[:limit]
        if not todo:
            print(f"[unified-{media}] All {len(docs)} replies already cached.", flush=True)
            continue

        # Prepare images up front if media == "image"
        prepared: list[tuple[dict, str, str, list[tuple[str, Path, str]]]] = []
        if media == "image":
            print(f"[unified-image] Preparing 1,600 px JPEGs for {len(todo)} docs (read-only from corpus)...", flush=True)
            for idx, (d, p, psha, _base_imgs) in enumerate(todo, 1):
                imgs = []
                for page_rel in IR.capped(d["pages"]):
                    img_path = _ensure_unified_image(page_rel, send_dir)
                    imgs.append((IR.key(page_rel), img_path, sha256_bytes(img_path.read_bytes())))
                prepared.append((d, p, psha, imgs))
                if idx % 30 == 0 or idx == len(todo):
                    print(f"[unified-image] Prepared {idx}/{len(todo)} docs", flush=True)
        else:
            for d, p, psha, _ in todo:
                prepared.append((d, p, psha, []))

        print(f"[unified-{media}] Collecting {len(prepared)}/{len(docs)} replies for {MODEL} (workers={workers})...", flush=True)
        with (dest_dir / ".collect.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            async with AsyncExitStack() as stack:
                clients = [await stack.enter_async_context(msc.Codex()) for _ in range(workers)]
                await clients[0].verify_models([MODEL])
                await clients[0].check_usage(included_only=True)
                queue: asyncio.Queue = asyncio.Queue()
                for item in prepared:
                    queue.put_nowait(item)
                done = 0
                stopped = False

                async def worker(client):
                    nonlocal done, stopped
                    while not stopped:
                        try:
                            d, p, psha, imgs = queue.get_nowait()
                        except asyncio.QueueEmpty:
                            return
                        try:
                            inputs: list[dict] = [{"type": "text", "text": p}]
                            for _k, img_path, _h in imgs:
                                inputs.append({"type": "localImage", "path": str(img_path)})
                            reply = await asyncio.wait_for(
                                client.read_inputs(inputs, MODEL, INSTRUCTIONS_METADATA),
                                CALL_TIMEOUT_S,
                            )
                            raw = reply["text"]
                            parsed = M.parse(raw)
                            u = reply.get("usage") or {}
                            if "total" in u and isinstance(u["total"], dict):
                                u = u["total"]
                            meta = {
                                "prompt_sha256": psha,
                                "window": M.LEAD_WINDOW,
                                "model": MODEL,
                                "route": "codex-app-server",
                                "effort": EFFORT,
                                "media": media,
                                "images": [{"page": k, "sha256": h} for k, _ip, h in imgs],
                                "image_px": IR.SEND_SIDE if imgs else None,
                                "temperature": "route default",
                                "returned_models": [MODEL],
                                "wall_s": round(float(reply["seconds"]), 2),
                                "usage": {
                                    "input_tokens": int(u.get("inputTokens") or 0),
                                    "cached_input_tokens": int(u.get("cachedInputTokens") or 0),
                                    "cache_write_input_tokens": 0,
                                    "output_tokens": int(u.get("outputTokens") or 0),
                                    "reasoning_output_tokens": int(u.get("reasoningOutputTokens") or 0),
                                },
                            }
                            atomic_write_json(dest_dir / f"{d['id']}.json", {"meta": meta, "raw": raw, "parsed": parsed})
                            done += 1
                            if done % 20 == 0 or done == len(prepared):
                                print(f"[unified-{media}] {done}/{len(prepared)} done", flush=True)
                                await client.check_usage(included_only=True)
                        except Exception:
                            stopped = True
                            raise

                results = await asyncio.gather(*(worker(c) for c in clients), return_exceptions=True)
                for res in results:
                    if isinstance(res, BaseException):
                        raise res


# ---------------------------------------------------------------------------
# 4. Document boundaries (c3) — 3 locked boxes (179) & 5 owner test boxes (123)
# ---------------------------------------------------------------------------

async def _collect_c3_requests(
    tag: str,
    root: Path,
    jobs: list[tuple[str, str, tuple[int, ...], str, list[bytes]]],
    workers: int,
    limit: int | None,
) -> None:
    """Generic resumable c3 collector over Codex app-server (up to 2 attempts on parse failure)."""
    import method_window as window
    import model_sweep_chatgpt as msc

    root.mkdir(parents=True, exist_ok=True, mode=0o700)

    def rec_path(key: str) -> Path:
        return root / MODEL / f"{key}.json"

    def is_done(path: Path) -> bool:
        if not path.is_file():
            return False
        recs = json.loads(path.read_text())
        return bool(recs) and (recs[-1]["valid"] or len(recs) >= C3_ATTEMPTS)

    pending = [j for j in jobs if not is_done(rec_path(j[0]))]
    if limit is not None:
        pending = pending[:limit]
    if not pending:
        print(f"[{tag}] All {len(jobs)} windows already cached.", flush=True)
        return
    print(f"[{tag}] Collecting {len(pending)}/{len(jobs)} windows for {MODEL} (workers={workers})...", flush=True)
    with (root / "collect.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        async with AsyncExitStack() as stack:
            clients = [await stack.enter_async_context(msc.Codex()) for _ in range(workers)]
            await clients[0].verify_models([MODEL])
            await clients[0].check_usage(included_only=True)
            queue: asyncio.Queue = asyncio.Queue()
            for j in pending:
                queue.put_nowait(j)
            done = 0
            stopped = False

            async def worker(client):
                nonlocal done, stopped
                while not stopped:
                    try:
                        key, box, pages, prompt, img_bytes_list = queue.get_nowait()
                    except asyncio.QueueEmpty:
                        return
                    try:
                        path = rec_path(key)
                        recs = json.loads(path.read_text()) if path.is_file() else []
                        with tempfile.TemporaryDirectory(prefix=f"{tag}-") as tmp:
                            inputs: list[dict] = [{"type": "text", "text": prompt}]
                            for pnum, ibytes in zip(pages, img_bytes_list):
                                pfile = Path(tmp) / window.fname(pnum)
                                pfile.write_bytes(ibytes)
                                inputs.append({"type": "localImage", "path": str(pfile)})
                            while not (recs and (recs[-1]["valid"] or len(recs) >= C3_ATTEMPTS)):
                                reply = await asyncio.wait_for(
                                    client.read_inputs(inputs, MODEL, INSTRUCTIONS_C3),
                                    CALL_TIMEOUT_S,
                                )
                                raw = reply["text"]
                                try:
                                    window.parse_answer(raw, list(pages))
                                    valid = True
                                except (ValueError, TypeError, KeyError, AttributeError):
                                    valid = False
                                recs.append({
                                    "raw": raw,
                                    "valid": valid,
                                    "wall_s": round(float(reply["seconds"]), 2),
                                    "usage": reply.get("usage") or {},
                                    "date": dt.date.today().isoformat(),
                                    "box": box,
                                    "pages": list(pages),
                                })
                                atomic_write_json(path, recs)
                        done += 1
                        if done % 15 == 0 or done == len(pending):
                            print(f"[{tag}] {done}/{len(pending)} done", flush=True)
                            await client.check_usage(included_only=True)
                    except Exception:
                        stopped = True
                        raise

            results = await asyncio.gather(*(worker(c) for c in clients), return_exceptions=True)
            for res in results:
                if isinstance(res, BaseException):
                    raise res


async def _collect_seg_kit_c3(workers: int, limit: int | None) -> None:
    import seg_kit_c3_chatgpt as sk

    _jobs, reqs = sk.panel(sk.teacher.PACK)
    c3_jobs = [
        (req.key(MODEL), req.box, req.pages, req.prompt, list(req.images))
        for req in reqs
    ]
    await _collect_c3_requests("seg-kit-c3", WORK_CACHE / "seg-kit-c3", c3_jobs, workers, limit)


async def _collect_seg_mag_c3(workers: int, limit: int | None) -> None:
    import data
    import seg_magazine_c3_chatgpt as sm

    test_jobs = sm.jobs(sm.TEST)
    c3_jobs = []
    for col, a, b in test_jobs:
        prompt, thumbs, nums = sm.request(col, a, b)
        img_bytes = [Path(t).read_bytes() for t in thumbs]
        key = data.response_cache_key(
            f"{MODEL}/{EFFORT}", "c3", prompt, [sha256_bytes(b_) for b_ in img_bytes]
        )
        c3_jobs.append((key, col.name, tuple(nums), prompt, img_bytes))
    await _collect_c3_requests("seg-mag-c3", WORK_CACHE / "seg-mag-c3", c3_jobs, workers, limit)


# ---------------------------------------------------------------------------
# Status & Offline Scoring
# ---------------------------------------------------------------------------

def cmd_status(_args) -> None:
    import gpt_app_gaps as gaps
    import model_sweep_chatgpt as msc
    import note_link_vlm_chatgpt as nl
    import seg_kit_c3_chatgpt as sk
    import seg_magazine_c3_chatgpt as sm
    import data

    # 1. Box/folder & public rotation
    bf_n = sum(1 for _ in (GAPS_CACHE / "box-folder" / MODEL).glob("*.json")) if (GAPS_CACHE / "box-folder" / MODEL).is_dir() else 0
    rot_pub_n = sum(1 for _ in (GAPS_CACHE / "rotation-public" / MODEL).glob("*.json")) if (GAPS_CACHE / "rotation-public" / MODEL).is_dir() else 0
    print(f"box-folder (gpt_app_gaps): {bf_n}/478")
    print(f"rotation-public (gpt_app_gaps): {rot_pub_n}/480")

    # 2. Owner rotation (61 requests)
    rows = _build_owner_rotation_rows()
    sw_root = WORK_CACHE / "owner-sweep"
    rot_own = sum(1 for r in rows if msc.cached(sw_root, r, MODEL) is not None)
    print(f"owner-rotation: {rot_own}/{len(rows)}")

    # 3. Note-link VLM
    pages = nl.frozen_pages(nl.pilot.BASE_CACHE / "truth-freeze.json", nl.pilot.PILOT_CACHE / "pages")
    nl_root = WORK_CACHE / "note-link"
    nl_n = sum(1 for p in pages if nl.cached(nl_root, p, MODEL) is not None)
    print(f"note-link-vlm: {nl_n}/{len(pages)}")

    # 4. Unified metadata
    for media in ("text", "image"):
        d = WORK_CACHE / "unified-metadata" / f"lead-{MODEL}-{media}"
        n = sum(1 for _ in d.glob("*.json")) if d.is_dir() else 0
        print(f"unified-metadata-{media}: {n}/150")

    # 5. Seg kit c3 (3 locked boxes)
    _kj, kreqs = sk.panel(sk.teacher.PACK)
    sk_root = WORK_CACHE / "seg-kit-c3" / MODEL
    sk_n = sum(1 for req in kreqs if sk.complete(sk.read(sk_root / f"{req.key(MODEL)}.json")))
    print(f"seg-kit-c3 (3 locked boxes): {sk_n}/{len(kreqs)}")

    # 6. Seg mag c3 (5 owner test boxes)
    tjobs = sm.jobs(sm.TEST)
    sm_root = WORK_CACHE / "seg-mag-c3" / MODEL
    sm_n = 0
    for col, a, b in tjobs:
        prompt, thumbs, _nums = sm.request(col, a, b)
        key = data.response_cache_key(f"{MODEL}/{EFFORT}", "c3", prompt, [data.file_hash(t) for t in thumbs])
        if sk.complete(sk.read(sm_root / f"{key}.json")):
            sm_n += 1
    print(f"seg-mag-c3 (5 owner test boxes): {sm_n}/{len(tjobs)}")


def score_all() -> dict:
    import data
    import gpt_app_gaps as gaps
    import method_local as local
    import method_window as window
    import model_sweep_chatgpt as msc
    import model_sweep_chatgpt_score as msc_score
    import note_link_vlm_chatgpt as nl
    import note_link_vlm_chatgpt_score as nl_score
    import seg_kit_c3_chatgpt as sk
    import seg_kit_c3_teacher as teacher
    import seg_magazine_c3_chatgpt as sm
    import item_fields_retruth as IR
    import metadata_unified as M
    import metadata_unified_score as MS

    out: dict = {
        "item": "W46.gpt-6-luna-app-workflows",
        "date": dt.date.today().isoformat(),
        "model": MODEL,
        "effort": EFFORT,
        "route": "ChatGPT/Codex subscription (codex app-server, included usage, $0 API charge)",
        "workflows": {},
        "uncovered_arms": [
            {
                "workflow": "Container label fields (14 fields, W47.ct-read)",
                "blocker": "Missing frozen inputs ~/Library/Caches/ArchiveSuiteRehearsal/ct-truth/pool-jpeg (195 upright owner-adjudicated marker photos + final/truth.jsonl) on local disk and /Volumes/Archive Test (restore from owner backup already requested in Daemon Report by W46.gpt-app-benchmark-gaps).",
            },
            {
                "workflow": "Document boundaries (c3) — 2 public boxes (CREST + Lincoln, 132 windows)",
                "blocker": "Missing frozen JPEG directory ~/Library/Caches/ArchiveSuiteRehearsal/W46.gpt-seg-crest-lincoln-c3/boxes/{CREST,Lincoln}/ (cleaned after W46.gpt-seg-crest-lincoln-c3 shipped; only receipts remain).",
            },
            {
                "workflow": "Dating image pass (Stage 08 fallback, 179 frozen owner requests)",
                "blocker": "Missing frozen input index ~/Library/Caches/ArchiveSuiteRehearsal/date-route-pipeline/targets.jsonl (cleaned after earlier dating-route runs; only saved replies remain in model-sweep-gemini-ultra-20261202/dating/).",
            },
            {
                "workflow": "Other non-OCR stages (CollectionSegmenter §3–4, OCRPrompt.buildClassificationOnly §2, Stages 03/05/06/10)",
                "blocker": "No frozen independent truth set exists for §2–4; Stages 03 (layout), 05 (placement), 06 (marks), and 10 (page kinds) do not deploy GPT.",
            },
        ],
    }

    # 1. Public-strata rotation (480 turns)
    rot_pub = gaps.score_rotation_public([MODEL])
    out["workflows"]["rotation_public"] = rot_pub

    # 2. Box/folder photo recognition (478 held-out test photos)
    bf = gaps.score_boxfolder([MODEL])
    out["workflows"]["box_folder"] = bf

    # 3. Owner held-out rotation (61 requests / 119 pages / 476 turns)
    rows = _build_owner_rotation_rows()
    sw_root = WORK_CACHE / "owner-sweep"
    _dating_luna, rot_luna, sw_usage = msc_score.load_replies(sw_root, rows, [MODEL])
    rot_all = dict(rot_luna)
    for base_model in ("gpt-6.2-astra", "gpt-6.1-terra"):
        base_dir = msc.ROOT / base_model / "rotation"
        if base_dir.is_dir():
            rot_all[base_model] = {}
            for row in rows:
                rec = json.loads((base_dir / f"{row['identity']}.json").read_text())
                page, turn, _ = row["job"]
                rot_all[base_model][page, turn] = {
                    "found": msc.frozen.rotation_found(row, rec["text"]),
                    "seconds": rec["seconds"],
                    "cost": 0,
                }
    rot_arms_res = msc_score.rotation_arms(rot_all)
    out["workflows"]["owner_rotation"] = {
        **rot_arms_res,
        "usage": sw_usage.get(MODEL, {}),
    }

    # 4. Printed note-link VLM detection (81 dev pages, 144 markers)
    nl_pages = nl.frozen_pages(nl.pilot.BASE_CACHE / "truth-freeze.json", nl.pilot.PILOT_CACHE / "pages")
    nl_truth = nl_score.load_truth(nl_pages)
    nl_root = WORK_CACHE / "note-link"
    nl_arms = nl_score.load_arms(nl_root, nl_pages, [MODEL])
    if (nl.ROOT / "gpt-6.1-terra").is_dir():
        nl_arms.update(nl_score.load_arms(nl.ROOT, nl_pages, ["gpt-6.2-astra", "gpt-6.1-terra"]))
    nl_links = nl_score.replay(nl_root, nl_pages, nl_arms)
    nl_score.NAMES[MODEL] = "GPT-6 Luna"
    nl_summary = nl_score.summarize(nl_pages, nl_truth, nl_arms, nl_links)
    out["workflows"]["note_link_vlm"] = nl_summary

    # 5. Unified cloud metadata (150 frozen docs, text + image)
    lead_docs = _load_unified_lead_docs()
    panel_ids = {d["id"] for d in lead_docs}
    EO = MS.EO
    ET = MS.ET
    IFS = MS.IFS

    ifs_rows, ifs_docs, ifs_key, ifs_answers, ifs_fixes = IFS.load()
    frows_all, _chk = IFS.fold(ifs_rows, ifs_key, ifs_answers, ifs_fixes)
    frows = [t for t in frows_all if t["id"] in panel_ids]
    skip = {x["doc"] for x in json.load(open(IFS.RETRUTH_JSON, encoding="utf-8"))["counts"]["sideways"]}
    tags = IFS.owner_tags(ifs_docs)
    ent_truth = {r["id"]: r for r in ET.load_truth() if r["id"] in panel_ids}
    p_all_base = IFS.predictions(ifs_rows, ifs_docs)

    unified_arms_out: dict = {}
    for arm_name, arm_dir in (
        (f"lead-{MODEL}-text", WORK_CACHE / "unified-metadata" / f"lead-{MODEL}-text"),
        (f"lead-{MODEL}-image", WORK_CACHE / "unified-metadata" / f"lead-{MODEL}-image"),
        ("lead-gpt-6.1-terra-text", M.CACHE / "replies" / "lead-gpt-6.1-terra-text"),
        ("lead-gpt-6.1-terra-image", M.CACHE / "replies" / "lead-gpt-6.1-terra-image"),
        ("lead-gpt-6.2-astra-text", M.CACHE / "replies" / "lead-gpt-6.2-astra-text"),
        ("lead-gpt-6.2-astra-image", M.CACHE / "replies" / "lead-gpt-6.2-astra-image"),
    ):
        if not arm_dir.is_dir():
            continue
        preds = {}
        walls = []
        parse_ok = 0
        toks_in = toks_cached = toks_out = 0
        for d in lead_docs:
            rec = json.loads((arm_dir / f"{d['id']}.json").read_text())
            parsed = rec.get("parsed")
            if parsed is not None:
                parse_ok += 1
            preds[d["id"]] = parsed
            meta = rec.get("meta") or {}
            if meta.get("wall_s") is not None:
                walls.append(float(meta["wall_s"]))
            u = meta.get("usage") or {}
            toks_in += int(u.get("input_tokens") or 0)
            toks_cached += int(u.get("cached_input_tokens") or 0)
            toks_out += int(u.get("output_tokens") or 0)

        date_pr = {i: MS.date_pred(p)[:3] for i, p in preds.items() if p is not None}
        d_sc = MS.date_scores(date_pr, tags, lead_docs)

        item_pr = {
            t["id"]: (
                {f: IFS.norm(f, v) for f, v in MS.item_pred(preds[t["id"]]).items()}
                if preds.get(t["id"]) is not None
                else None
            )
            for t in frows
        }
        i_scores, i_verdicts, _i_strat, _i_part, _i_cov = MS.item_scores(
            {**p_all_base, arm_name: item_pr}, frows, skip, {**MS.ITEM_ROUTE_FAMILIES, arm_name: "gpt"}, 0.05
        )
        ent_pr = {i: MS.ent_pred(preds[i]) for i in ent_truth if preds.get(i) is not None}
        ent_sc = EO.scores(ent_pr, ent_truth)
        unified_arms_out[arm_name] = {
            "n_docs": len(lead_docs),
            "parsed": parse_ok,
            "unparsed": len(lead_docs) - parse_ok,
            "dates": d_sc,
            "item_fields": {k.split("|", 1)[1]: v for k, v in i_scores.items() if k.startswith(f"{arm_name}|")},
            "item_verdicts": {k.split("|", 1)[1]: v for k, v in i_verdicts.items() if k.startswith(f"{arm_name}|")},
            "entities": ent_sc,
            "latency_s": latency_summary(walls),
            "tokens": {"input": toks_in, "cached_input": toks_cached, "output": toks_out},
            "api_charge_usd": 0.0,
        }
    out["workflows"]["unified_metadata"] = {
        "n_docs": len(lead_docs),
        "arms": unified_arms_out,
    }

    # 6. Document boundaries c3 — 3 locked boxes (179 windows)
    kit_jobs, kit_reqs = sk.panel(sk.teacher.PACK)
    sk_root = WORK_CACHE / "seg-kit-c3"
    kit_recs = [sk.read(sk_root / MODEL / f"{req.key(MODEL)}.json") for req in kit_reqs]
    kit_by_box = {(req.box, req.pages): recs for req, recs in zip(kit_reqs, kit_recs)}

    def kit_judge(col, a, b, allow_call=False):
        pages = tuple(p.n for p in col.pages[a:b])
        return sk.answer(kit_by_box[col.name, pages], pages)

    kit_boxes_out = {}
    kit_tot_gaps = 0
    kit_tot_ok = 0
    for col in sorted({c.name: c for c, _, _ in kit_jobs}.values(), key=lambda c: teacher.BOXES.index(c.name)):
        rows_b, _docs_b = teacher.score_box(col, {MODEL: kit_judge})
        r = rows_b[0]
        kit_boxes_out[col.name] = r
        kit_tot_gaps += r["known gaps"]
        kit_tot_ok += r["right"]
    kit_attempts = [a for recs in kit_recs for a in recs]
    kit_invalid_attempts = sum(1 for a in kit_attempts if not a["valid"])
    kit_final_invalid = sum(1 for recs in kit_recs if not recs[-1]["valid"])
    out["workflows"]["seg_kit_c3_locked"] = {
        "windows": len(kit_reqs),
        "attempts": len(kit_attempts),
        "invalid_attempts": kit_invalid_attempts,
        "final_invalid_windows": kit_final_invalid,
        "pooled_gap_ok": kit_tot_ok,
        "pooled_gaps": kit_tot_gaps,
        "pooled_gap_acc": round(kit_tot_ok / kit_tot_gaps, 4) if kit_tot_gaps else 0.0,
        "boxes": kit_boxes_out,
        "latency_s": latency_summary([float(a["wall_s"]) for a in kit_attempts]),
        "tokens": token_totals(kit_attempts),
        "api_charge_usd": 0.0,
    }

    # 7. Document boundaries c3 — 5 owner test boxes (123 windows)
    mag_test_jobs = sm.jobs(sm.TEST)
    sm_root = WORK_CACHE / "seg-mag-c3" / MODEL
    mag_by_key = {}
    mag_recs_all = []
    for col, a, b in mag_test_jobs:
        prompt, thumbs, nums = sm.request(col, a, b)
        key = data.response_cache_key(f"{MODEL}/{EFFORT}", "c3", prompt, [data.file_hash(t) for t in thumbs])
        recs = sk.read(sm_root / f"{key}.json")
        mag_by_key[(col.name, tuple(nums))] = recs
        mag_recs_all.append(recs)

    def mag_judge(col, a, b, allow_call=False):
        nums = tuple(p.n for p in col.pages[a:b])
        return sk.answer(mag_by_key[(col.name, nums)], nums)

    mag_boxes_out = {}
    mag_tot_gaps = 0
    mag_tot_ok = 0
    mag_tot_docs_exact = 0
    mag_tot_docs_truth = 0
    for col in sorted({c.name: c for c, _, _ in mag_test_jobs}.values(), key=lambda c: sm.TEST.index(c.name)):
        rows_b, _docs_b = teacher.score_box(col, {MODEL: mag_judge})
        r = rows_b[0]
        mag_boxes_out[col.name] = r
        mag_tot_gaps += r["known gaps"]
        mag_tot_ok += r["right"]
    mag_attempts = [a for recs in mag_recs_all for a in recs]
    out["workflows"]["seg_mag_c3_test"] = {
        "windows": len(mag_test_jobs),
        "attempts": len(mag_attempts),
        "invalid_attempts": sum(1 for a in mag_attempts if not a["valid"]),
        "final_invalid_windows": sum(1 for recs in mag_recs_all if not recs[-1]["valid"]),
        "pooled_gap_ok": mag_tot_ok,
        "pooled_gaps": mag_tot_gaps,
        "pooled_gap_acc": round(mag_tot_ok / mag_tot_gaps, 4) if mag_tot_gaps else 0.0,
        "boxes": mag_boxes_out,
        "latency_s": latency_summary([float(a["wall_s"]) for a in mag_attempts]),
        "tokens": token_totals(mag_attempts),
        "api_charge_usd": 0.0,
    }

    return out


def cmd_score(_args) -> None:
    out = score_all()
    out_path = RESULTS_DIR / "gpt-6-luna-app-workflows.json"
    atomic_write_json(out_path, out)
    print(f"Wrote {out_path}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("score")

    for name in ("collect-owner-sweep", "collect-note-link", "collect-seg-kit-c3", "collect-seg-mag-c3"):
        sp = sub.add_parser(name)
        sp.add_argument("--workers", type=int, default=6)
        sp.add_argument("--limit", type=int, default=None)

    sp_u = sub.add_parser("collect-unified-metadata")
    sp_u.add_argument("--media", nargs="+", choices=("text", "image"), default=["text", "image"])
    sp_u.add_argument("--workers", type=int, default=6)
    sp_u.add_argument("--limit", type=int, default=None)

    args = ap.parse_args()
    if args.cmd == "status":
        cmd_status(args)
    elif args.cmd == "score":
        cmd_score(args)
    elif args.cmd == "collect-owner-sweep":
        asyncio.run(_collect_owner_sweep(args.workers, args.limit))
    elif args.cmd == "collect-note-link":
        asyncio.run(_collect_note_link(args.workers, args.limit))
    elif args.cmd == "collect-unified-metadata":
        asyncio.run(_collect_unified_metadata(args.media, args.workers, args.limit))
    elif args.cmd == "collect-seg-kit-c3":
        asyncio.run(_collect_seg_kit_c3(args.workers, args.limit))
    elif args.cmd == "collect-seg-mag-c3":
        asyncio.run(_collect_seg_mag_c3(args.workers, args.limit))


if __name__ == "__main__":
    main()
