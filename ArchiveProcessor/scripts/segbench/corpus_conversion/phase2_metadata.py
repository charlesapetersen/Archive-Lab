"""W49.colab-corpus-convert-full Stage 3: resumable 4-bucket frontier metadata over Stage 2 OCR & transcripts.

Reads Stage 1's `phase2-manifest.json`, Stage 2's `ocr.sqlite` (and kit `pages-*.jsonl` mapping), and Stage 3's
audio transcripts, groups the main corpus into logical segments per §9.14 (box/folder labels, 1–20 page
consecutive Finder-tag runs, 530 single long runs, plus any segmented split runs or new-material folders from
`segmentation.sqlite`), and runs `metadata.unified_prompt` / `metadata.normalize_unified_reply` via the $0
subscription route (`agy -p --model gemini-helium-low`, fallback `gemini-4-hydrogen-low`).

Prioritizes §9.4 order:
  0: audio transcripts (45 entries)
  1: box / folder container labels (Bucket 2)
  2: main corpus segments with missing dates (Bucket 1a)
  3: main corpus segments with partial dates (Bucket 1b)
  4: remaining main corpus segments (Buckets 3–4)
  5: new material under New Conversions To Review/ (Buckets 1–4 + unchecked model subject tags)

All state is stored in `/Volumes/Archive Test/W49.colab-corpus-convert-full/stage3/metadata.sqlite` (0700).

    python3 phase2_metadata.py build   [--state STAGE1] [--stage2 STAGE2] [--kit KIT] [--out STAGE3]
    python3 phase2_metadata.py run     [--out STAGE3] [--stage2 STAGE2] [--limit N] [--concurrency 4]
    python3 phase2_metadata.py summary [--out STAGE3]
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import agy_ephemeral  # noqa: E402
from inventory import atomic_json, private_destination  # noqa: E402
import metadata as M  # noqa: E402

DEFAULT_STAGE1 = Path("/Volumes/Archive Test/W49.colab-corpus-convert-full/stage1")
DEFAULT_STAGE2 = Path("/Volumes/Archive Test/W49.colab-corpus-convert-full/stage2")
DEFAULT_STAGE3 = Path("/Volumes/Archive Test/W49.colab-corpus-convert-full/stage3")
DEFAULT_KIT = Path("/Volumes/Archive Test/W49.colab-corpus-convert-full/sherlock-kit")

PRIMARY_MODEL = "gemini-helium-low"
FALLBACK_MODEL = "gemini-4-hydrogen-low"
TEXT_CAP = 16000
HEAD_PAGES = 8
TAIL_PAGES = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS segments (
    segment_id TEXT PRIMARY KEY,
    scope TEXT NOT NULL,
    bucket_priority INTEGER NOT NULL,
    folder TEXT NOT NULL,
    folder_order INTEGER NOT NULL,
    item_type TEXT,
    subject_tagging INTEGER NOT NULL DEFAULT 0,
    document_uuids_json TEXT NOT NULL,
    page_keys_json TEXT NOT NULL,
    page_count INTEGER NOT NULL,
    first_derived_path TEXT NOT NULL,
    day_first INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS results (
    segment_id TEXT PRIMARY KEY,
    request_sha256 TEXT NOT NULL,
    route TEXT NOT NULL,
    model TEXT NOT NULL,
    status TEXT NOT NULL,
    raw_reply TEXT,
    normalized_json TEXT,
    error TEXT,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_segments_order ON segments(bucket_priority, folder, folder_order);
CREATE INDEX IF NOT EXISTS idx_segments_folder ON segments(folder, folder_order);
"""


def _segment_id(scope: str, doc_uuids: list[str]) -> str:
    payload = json.dumps([scope, doc_uuids], separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def load_kit_doc_pages(kit: Path) -> dict[str, list[tuple[int, str]]]:
    """Map documentUUID -> sorted list of (page_index, packedSHA256)."""
    by_doc: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for rows in sorted(kit.glob("pages-*.jsonl")):
        with rows.open("r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                row = json.loads(line)
                packed = row.get("packedSHA256")
                if not packed:
                    continue
                page = int(row.get("page", 0))
                for doc in row.get("documents", []):
                    by_doc[doc["documentUUID"]].append((page, packed))
    for doc_id in by_doc:
        by_doc[doc_id].sort(key=lambda item: item[0])
    return by_doc


def _date_priority(entries: list[dict]) -> int:
    """Return 2 if any member lacks a complete date, 3 if partial (<YYYY-MM-DD), else 4."""
    has_missing = False
    has_partial = False
    for e in entries:
        facets, _, _, _, _ = M._observations(e.get("tags") or [], e.get("colour"))
        wire, _, incomplete = M._legacy_document_date(facets)
        if wire is None or incomplete:
            has_missing = True
        elif len(wire) < 10:
            has_partial = True
    if has_missing:
        return 2
    if has_partial:
        return 3
    return 4


def extract_tag_vocabulary(manifest: dict) -> list[str]:
    """Extract sorted corpus subject-tag vocabulary from main tagged entries."""
    counts: Counter[str] = Counter()
    for e in manifest["entries"]:
        if e.get("newMaterial"):
            continue
        _, _, _, _, subjects = M._observations(e.get("tags") or [], e.get("colour"))
        for _, tok in subjects:
            counts[tok] += 1
    return [tag for tag, _ in counts.most_common()]


def _load_segmentation_splits(stage3: Path) -> tuple[dict[str, list[list[str]]], dict[str, list[list[str]]]]:
    """Optional segmentation.sqlite: returns (split_long_runs_by_run_id, new_material_by_folder)."""
    seg_db = stage3 / "segmentation.sqlite"
    if not seg_db.is_file():
        return {}, {}
    split_runs: dict[str, list[list[str]]] = {}
    new_folders: dict[str, list[list[str]]] = {}
    with closing(sqlite3.connect(seg_db)) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "splits" not in tables:
            return {}, {}
        for kind, key, groups_json in conn.execute(
            "SELECT kind, target_key, groups_json FROM splits WHERE status = 'ok'"
        ):
            groups = json.loads(groups_json)
            if kind == "split-long-run":
                split_runs[key] = groups
            elif kind == "new-material-folder":
                new_folders[key] = groups
    return split_runs, new_folders


def _page_keys_for(entries: list[dict], doc_pages: dict[str, list[tuple[int, str]]]) -> list[str]:
    keys: list[str] = []
    for e in entries:
        for _, packed in doc_pages.get(e["documentUUID"], ()):
            keys.append(packed)
    return keys


def build_segments(
    manifest_file: Path,
    kit: Path,
    stage3: Path,
) -> dict:
    manifest = json.loads(manifest_file.read_bytes())
    doc_pages = load_kit_doc_pages(kit)
    split_runs_map, new_folders_map = _load_segmentation_splits(stage3)
    vocab = extract_tag_vocabulary(manifest)

    stage3.mkdir(mode=0o700, parents=True, exist_ok=True)
    atomic_json(stage3 / "tag-vocabulary.json", {"count": len(vocab), "tags": vocab})

    entries = manifest["entries"]
    main_convert = [e for e in entries if not e.get("newMaterial") and e["action"] in ("convert-pdf", "convert-image")]
    new_convert = [e for e in entries if e.get("newMaterial") and e["action"] in ("convert-pdf", "convert-image")]
    audio_entries = [e for e in entries if e["action"] == "copy-and-transcribe-audio"]

    rows: list[tuple] = []
    pending_split_runs: set[str] = set()
    pending_new_folders: set[str] = set()

    # 0. Audio transcripts (45 entries)
    for idx, e in enumerate(sorted(audio_entries, key=lambda x: x["derivedRelativePath"])):
        folder = str(Path(e["derivedRelativePath"]).parent)
        uuids = [e["documentUUID"]]
        rows.append((
            _segment_id("audio", uuids),
            "audio",
            0,
            folder,
            idx,
            None,
            0,
            json.dumps(uuids),
            json.dumps([f"transcript:{e['documentUUID']}"]),
            1,
            e["derivedRelativePath"],
            0,
        ))

    # 1. Main corpus logical segments grouped by folder
    by_folder: dict[str, list[dict]] = defaultdict(list)
    for e in main_convert:
        by_folder[str(Path(e["derivedRelativePath"]).parent)].append(e)

    for folder, items in sorted(by_folder.items()):
        items.sort(key=lambda x: x["derivedRelativePath"])
        folder_order = 0
        i = 0
        n = len(items)
        while i < n:
            e = items[i]
            it = e.get("itemType")
            if it in ("box", "folder", "ambiguous-label"):
                uuids = [e["documentUUID"]]
                pkeys = _page_keys_for([e], doc_pages)
                rows.append((
                    _segment_id("main-label", uuids),
                    "main-label",
                    1,
                    folder,
                    folder_order,
                    it if it in ("box", "folder") else None,
                    0,
                    json.dumps(uuids),
                    json.dumps(pkeys),
                    len(pkeys),
                    e["derivedRelativePath"],
                    0,
                ))
                folder_order += 1
                i += 1
                continue

            lr = e.get("logicalRun")
            if lr:
                run_id = lr["id"]
                run_items = []
                while i < n and (items[i].get("logicalRun") or {}).get("id") == run_id:
                    run_items.append(items[i])
                    i += 1
                if lr.get("decision") == "single":
                    uuids = [x["documentUUID"] for x in run_items]
                    pkeys = _page_keys_for(run_items, doc_pages)
                    rows.append((
                        _segment_id("main-single-long", uuids),
                        "main-single-long",
                        _date_priority(run_items),
                        folder,
                        folder_order,
                        None,
                        0,
                        json.dumps(uuids),
                        json.dumps(pkeys),
                        len(pkeys),
                        run_items[0]["derivedRelativePath"],
                        0,
                    ))
                    folder_order += 1
                else:
                    if run_id in split_runs_map:
                        by_uuid = {x["documentUUID"]: x for x in run_items}
                        for group_uuids in split_runs_map[run_id]:
                            group = [by_uuid[u] for u in group_uuids if u in by_uuid]
                            if not group:
                                continue
                            pkeys = _page_keys_for(group, doc_pages)
                            rows.append((
                                _segment_id("main-split-long", [x["documentUUID"] for x in group]),
                                "main-split-long",
                                _date_priority(group),
                                folder,
                                folder_order,
                                None,
                                0,
                                json.dumps([x["documentUUID"] for x in group]),
                                json.dumps(pkeys),
                                len(pkeys),
                                group[0]["derivedRelativePath"],
                                0,
                            ))
                            folder_order += 1
                    else:
                        pending_split_runs.add(run_id)
                continue

            # Short tag run (1-20 items with identical tags+colour, broken at box/folder or logicalRun)
            sig = (tuple(sorted(e.get("tags") or [])), e.get("colour"))
            run_items = [e]
            i += 1
            while i < n and len(run_items) < 20:
                nxt = items[i]
                if nxt.get("itemType") in ("box", "folder", "ambiguous-label") or nxt.get("logicalRun"):
                    break
                nxt_sig = (tuple(sorted(nxt.get("tags") or [])), nxt.get("colour"))
                if nxt_sig != sig:
                    break
                run_items.append(nxt)
                i += 1
            uuids = [x["documentUUID"] for x in run_items]
            pkeys = _page_keys_for(run_items, doc_pages)
            rows.append((
                _segment_id("main-short", uuids),
                "main-short",
                _date_priority(run_items),
                folder,
                folder_order,
                None,
                0,
                json.dumps(uuids),
                json.dumps(pkeys),
                len(pkeys),
                run_items[0]["derivedRelativePath"],
                0,
            ))
            folder_order += 1

    # 2. New material folders (once segmented in segmentation.sqlite)
    new_by_folder: dict[str, list[dict]] = defaultdict(list)
    for e in new_convert:
        new_by_folder[str(Path(e["derivedRelativePath"]).parent)].append(e)
    for folder, items in sorted(new_by_folder.items()):
        if folder not in new_folders_map:
            pending_new_folders.add(folder)
            continue
        by_uuid = {x["documentUUID"]: x for x in items}
        for folder_order, group_uuids in enumerate(new_folders_map[folder]):
            group = [by_uuid[u] for u in group_uuids if u in by_uuid]
            if not group:
                continue
            pkeys = _page_keys_for(group, doc_pages)
            rows.append((
                _segment_id("new-material", [x["documentUUID"] for x in group]),
                "new-material",
                5,
                folder,
                folder_order,
                None,
                1,
                json.dumps([x["documentUUID"] for x in group]),
                json.dumps(pkeys),
                len(pkeys),
                group[0]["derivedRelativePath"],
                0,
            ))

    db_path = stage3 / "metadata.sqlite"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(SCHEMA)
        conn.execute("DELETE FROM segments")
        conn.executemany(
            "INSERT INTO segments VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            rows,
        )
        build_info = {
            "segments": len(rows),
            "byScope": dict(Counter(r[1] for r in rows)),
            "byPriority": dict(sorted(Counter(r[2] for r in rows).items())),
            "pendingSplitRuns": len(pending_split_runs),
            "pendingNewMaterialFolders": len(pending_new_folders),
            "vocabularySize": len(vocab),
            "builtAt": time.time(),
        }
        conn.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", ("build", json.dumps(build_info, sort_keys=True)))
        conn.commit()
    return build_info


def _read_page_text(ocr_conn: sqlite3.Connection, stage3: Path, page_key: str) -> str:
    if page_key.startswith("transcript:"):
        doc_uuid = page_key.removeprefix("transcript:")
        tdir = stage3 / "transcripts"
        for suffix in (".gemini-audio.txt", ".whisper-large-v3.txt"):
            p = tdir / f"{doc_uuid}{suffix}"
            if p.is_file():
                return p.read_text(encoding="utf-8", errors="replace").strip()
        return ""
    row = ocr_conn.execute(
        "SELECT primary_text, checker_text FROM pages WHERE packed_sha256 = ?",
        (page_key,),
    ).fetchone()
    if not row:
        return ""
    return (row[0] if row[0] is not None else (row[1] or "")).strip()


def assemble_segment_text(ocr_conn: sqlite3.Connection, stage3: Path, page_keys: list[str]) -> str:
    """Assemble first 8 + last 2 pages with [page i of n] marks (matching metadata_unified.py)."""
    n = len(page_keys)
    if n == 0:
        return ""
    if n == 1:
        return _read_page_text(ocr_conn, stage3, page_keys[0])[:TEXT_CAP]
    indices = list(range(min(HEAD_PAGES, n)))
    if n > HEAD_PAGES:
        tail_start = max(HEAD_PAGES, n - TAIL_PAGES)
        indices.extend(range(tail_start, n))
    parts = []
    for idx in indices:
        body = _read_page_text(ocr_conn, stage3, page_keys[idx])
        if body:
            parts.append(f"[page {idx + 1} of {n}]\n{body}")
    return "\n\n".join(parts)[:TEXT_CAP]


def build_prompt(
    text: str,
    neighbours: list[tuple[str, str]],
    *,
    day_first: bool = False,
    item_type: str | None = None,
    subject_vocab: list[str] | None = None,
) -> str:
    prompt = M.unified_prompt(text, tuple(neighbours), day_first=day_first, item_type=item_type)
    if subject_vocab:
        vocab_preview = ", ".join(subject_vocab[:250])
        prompt += (
            "\nAlso include \"subject_tags\": [\"...\"] in the JSON object, choosing 0 to 6 relevant subject tags "
            "ONLY from the existing archive vocabulary below (exact spelling; omit if none clearly apply):\n"
            f"{vocab_preview}\n"
        )
    return prompt


QUOTA_RE = re.compile(r"RESOURCE_EXHAUSTED|Individual quota reached|rate.?limit", re.I)
RESET_RE = re.compile(r"Resets in (?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", re.I)


def _is_quota_error(err: str | None) -> bool:
    return bool(err and QUOTA_RE.search(err))


def _parse_reset_seconds(err: str | None) -> int | None:
    if not err:
        return None
    m = RESET_RE.search(err)
    if not m or not any(m.groups()):
        return None
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def _agy_call(
    prompt: str,
    model: str,
    scratch: Path,
    *,
    cleaner: agy_ephemeral.ConversationCleaner | None = None,
) -> tuple[str | None, str | None]:
    cmd = agy_ephemeral.with_log_null(["agy", "-p", prompt, "--model", model, "--output-format", "json"])
    stdout = ""
    try:
        res = subprocess.run(cmd, cwd=scratch, capture_output=True, text=True, timeout=240)
        stdout = res.stdout or ""
    except subprocess.TimeoutExpired as exc:
        stdout = agy_ephemeral.extract_timeout_stdout(exc)
        return None, "timeout"
    finally:
        agy_ephemeral.record_or_clean(stdout, cleaner=cleaner)
    if res.returncode != 0:
        err = (res.stderr or stdout or f"rc={res.returncode}").strip()[:300]
        return None, err
    try:
        reply = json.loads(stdout)
    except json.JSONDecodeError:
        return None, "invalid-agy-json"
    if reply.get("status") != "SUCCESS":
        err = reply.get("error") or f"agy-status:{reply.get('status')}"
        return None, str(err)[:300]
    return reply.get("response"), None


def _extract_subject_tags(raw: str, vocab_set: set[str]) -> list[str]:
    try:
        trimmed = raw.strip()
        if trimmed.startswith("```"):
            lines = trimmed.splitlines()
            if len(lines) >= 3 and lines[-1] == "```":
                trimmed = "\n".join(lines[1:-1])
        obj = json.loads(trimmed)
        tags = obj.get("subject_tags")
        if not isinstance(tags, list):
            return []
        out = []
        seen = set()
        for t in tags:
            if isinstance(t, str) and t in vocab_set and t not in seen:
                seen.add(t)
                out.append(t)
        return out
    except Exception:
        return []


def _touch_heartbeat() -> None:
    ws = os.environ.get("AGENT_WORKER_STATE")
    if ws:
        try:
            Path(ws, "heartbeat").touch()
        except OSError:
            pass


def _drain_requested() -> bool:
    st = os.environ.get("AGENT_STATE")
    return bool(st and Path(st, "drain-request.json").exists())


def run_metadata(
    stage3: Path,
    stage2: Path,
    *,
    limit: int | None = None,
    scope: str | None = None,
    max_priority: int | None = None,
    concurrency: int = 4,
    model: str = PRIMARY_MODEL,
    fallback_model: str | None = FALLBACK_MODEL,
    retry_errors: bool = False,
    runner=None,
) -> dict:
    db_path = stage3 / "metadata.sqlite"
    ocr_path = stage2 / "ocr.sqlite"
    vocab_file = stage3 / "tag-vocabulary.json"
    vocab = json.loads(vocab_file.read_text(encoding="utf-8"))["tags"] if vocab_file.is_file() else []
    vocab_set = set(vocab)

    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(SCHEMA)
        all_segs = conn.execute(
            "SELECT segment_id, scope, bucket_priority, folder, folder_order, item_type, "
            "subject_tagging, page_keys_json, day_first FROM segments "
            "ORDER BY bucket_priority, folder, folder_order"
        ).fetchall()
        done_rows = dict(conn.execute("SELECT segment_id, status FROM results").fetchall())

    # Index segments by folder for neighbour lookup
    by_folder: dict[str, list[tuple]] = defaultdict(list)
    for row in all_segs:
        by_folder[row[3]].append(row)
    for f in by_folder:
        by_folder[f].sort(key=lambda r: r[4])
    pos_in_folder: dict[str, tuple[str, int]] = {}
    for f, flist in by_folder.items():
        for idx, row in enumerate(flist):
            pos_in_folder[row[0]] = (f, idx)

    todo = []
    for row in all_segs:
        seg_id, seg_scope, prio = row[0], row[1], row[2]
        if scope and seg_scope != scope:
            continue
        if max_priority is not None and prio > max_priority:
            continue
        prev = done_rows.get(seg_id)
        if prev == "ok" or prev == "empty-text":
            continue
        if prev is not None and not retry_errors:
            continue
        todo.append(row)
    if limit is not None:
        todo = todo[:limit]

    scratch = stage3 / "metadata-scratch_NoBackup"
    scratch.mkdir(mode=0o700, exist_ok=True)

    # Pre-assemble prompts on the main thread (fast indexed SQLite reads) so worker threads only call agy
    tasks: list[dict] = []
    empty_records: list[tuple] = []
    with closing(sqlite3.connect(f"file:{ocr_path}?mode=ro", uri=True)) as ocr_conn:
        first_page_cache: dict[str, str] = {}

        def first_text(seg_row: tuple) -> str:
            sid = seg_row[0]
            if sid not in first_page_cache:
                pkeys = json.loads(seg_row[7])
                first_page_cache[sid] = _read_page_text(ocr_conn, stage3, pkeys[0]) if pkeys else ""
            return first_page_cache[sid]

        for row in todo:
            seg_id, seg_scope, _prio, folder, _forder, item_type, subj_flag, pkeys_json, day_first = row
            pkeys = json.loads(pkeys_json)
            text = assemble_segment_text(ocr_conn, stage3, pkeys)
            if not text.strip():
                empty_records.append((
                    seg_id, "", "none", "none", "empty-text", None, "{}", None, time.time(),
                ))
                continue
            f_list = by_folder[folder]
            _, idx = pos_in_folder[seg_id]
            neighbours: list[tuple[str, str]] = []
            if seg_scope != "audio":
                for offset, label in ((-3, "P3"), (-2, "P2"), (-1, "P1"), (1, "N1"), (2, "N2"), (3, "N3")):
                    j = idx + offset
                    if 0 <= j < len(f_list):
                        ntxt = first_text(f_list[j])
                        if ntxt:
                            neighbours.append((label, ntxt))
            prompt = build_prompt(
                text,
                neighbours,
                day_first=bool(day_first),
                item_type=item_type,
                subject_vocab=vocab if subj_flag else None,
            )
            req_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
            tasks.append({
                "segment_id": seg_id,
                "prompt": prompt,
                "request_sha256": req_sha,
                "text": text,
                "neighbours": neighbours,
                "subject_tagging": bool(subj_flag),
            })

    counts = Counter({"empty-text": len(empty_records), "ok": 0, "parse-error": 0, "call-error": 0})
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("PRAGMA synchronous=NORMAL")
        if empty_records:
            conn.executemany("INSERT OR REPLACE INTO results VALUES (?,?,?,?,?,?,?,?,?)", empty_records)
            conn.commit()

        if not tasks:
            return {"processed": len(empty_records), "counts": dict(counts), "drained": False}

        with agy_ephemeral.ConversationCleaner() as cleaner:
            call_fn = runner or (lambda p, m, d: _agy_call(p, m, d, cleaner=cleaner))
            quota_hit = threading.Event()
            quota_info: dict[str, object] = {"error": None, "resetSeconds": None}

            def worker(task: dict) -> tuple | None:
                if quota_hit.is_set():
                    return None
                with tempfile.TemporaryDirectory(dir=scratch) as tmp:
                    tmp_path = Path(tmp)
                    used_model = model
                    raw, err = call_fn(task["prompt"], used_model, tmp_path)
                    if raw is None and fallback_model and fallback_model != used_model:
                        primary_err = err
                        used_model = fallback_model
                        raw, fb_err = call_fn(task["prompt"], used_model, tmp_path)
                        if raw is None:
                            err = f"primary({model}): {primary_err} | fallback({used_model}): {fb_err}"
                    if raw is None:
                        if _is_quota_error(err):
                            quota_info["error"] = err
                            quota_info["resetSeconds"] = _parse_reset_seconds(err)
                            quota_hit.set()
                        return (task["segment_id"], task["request_sha256"], f"agy:{used_model}", used_model,
                                "call-error", None, None, err, time.time())
                    for attempt in range(2):
                        try:
                            norm = M.normalize_unified_reply(raw, task["text"], task["neighbours"], has_image=False)
                            if task["subject_tagging"]:
                                stags = _extract_subject_tags(raw, vocab_set)
                                if stags:
                                    norm["subjectTags"] = stags
                            return (task["segment_id"], task["request_sha256"], f"agy:{used_model}", used_model,
                                    "ok", raw, json.dumps(norm, sort_keys=True, ensure_ascii=False), None, time.time())
                        except Exception as parse_exc:
                            if attempt == 0:
                                retry_prompt = (
                                    task["prompt"]
                                    + "\nIMPORTANT: Reply with ONE valid JSON object only, no markdown prose."
                                )
                                raw2, err2 = call_fn(retry_prompt, used_model, tmp_path)
                                if raw2 is not None:
                                    raw = raw2
                                    continue
                                if _is_quota_error(err2):
                                    quota_info["error"] = err2
                                    quota_info["resetSeconds"] = _parse_reset_seconds(err2)
                                    quota_hit.set()
                            return (task["segment_id"], task["request_sha256"], f"agy:{used_model}", used_model,
                                    "parse-error", raw, None, f"{type(parse_exc).__name__}: {parse_exc}", time.time())
                raise RuntimeError("unreachable")

            drained = False
            processed = len(empty_records)
            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                batch_size = max(concurrency * 4, 16)
                for start in range(0, len(tasks), batch_size):
                    if _drain_requested() or quota_hit.is_set():
                        drained = _drain_requested()
                        break
                    chunk = tasks[start:start + batch_size]
                    futs = [pool.submit(worker, t) for t in chunk]
                    for fut in as_completed(futs):
                        rec = fut.result()
                        if rec is None:
                            continue
                        conn.execute("INSERT OR REPLACE INTO results VALUES (?,?,?,?,?,?,?,?,?)", rec)
                        counts[rec[4]] += 1
                        processed += 1
                    conn.commit()
                    _touch_heartbeat()

    out = {"processed": processed, "counts": dict(counts), "drained": drained}
    if quota_hit.is_set():
        out["quotaExhausted"] = True
        out["quotaError"] = quota_info["error"]
        out["quotaResetSeconds"] = quota_info["resetSeconds"]
    return out


def export_colab_pack(
    stage3: Path,
    stage2: Path,
    pack_dir: Path,
    *,
    limit: int | None = None,
    scope: str | None = None,
    max_priority: int | None = None,
    shard_size: int = 5000,
) -> dict:
    """Export pending Stage 3 metadata prompts as sharded JSONL for Colab CPU `google.colab.ai` (§9.4)."""
    db_path = stage3 / "metadata.sqlite"
    ocr_path = stage2 / "ocr.sqlite"
    vocab_file = stage3 / "tag-vocabulary.json"
    vocab = json.loads(vocab_file.read_text(encoding="utf-8"))["tags"] if vocab_file.is_file() else []

    with closing(sqlite3.connect(db_path)) as conn:
        all_segs = conn.execute(
            "SELECT segment_id, scope, bucket_priority, folder, folder_order, item_type, "
            "subject_tagging, page_keys_json, day_first FROM segments "
            "ORDER BY bucket_priority, folder, folder_order"
        ).fetchall()
        done_rows = dict(conn.execute("SELECT segment_id, status FROM results").fetchall())

    by_folder: dict[str, list[tuple]] = defaultdict(list)
    for row in all_segs:
        by_folder[row[3]].append(row)
    for f in by_folder:
        by_folder[f].sort(key=lambda r: r[4])
    pos_in_folder = {row[0]: (f, idx) for f, flist in by_folder.items() for idx, row in enumerate(flist)}

    todo = []
    for row in all_segs:
        seg_id, seg_scope, prio = row[0], row[1], row[2]
        if scope and seg_scope != scope:
            continue
        if max_priority is not None and prio > max_priority:
            continue
        if done_rows.get(seg_id) in ("ok", "empty-text"):
            continue
        todo.append(row)
    if limit is not None:
        todo = todo[:limit]

    pack_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    shards: list[dict] = []
    total_exported = 0
    empty_skipped = 0
    with closing(sqlite3.connect(f"file:{ocr_path}?mode=ro", uri=True)) as ocr_conn:
        first_page_cache: dict[str, str] = {}

        def first_text(seg_row: tuple) -> str:
            sid = seg_row[0]
            if sid not in first_page_cache:
                pkeys = json.loads(seg_row[7])
                first_page_cache[sid] = _read_page_text(ocr_conn, stage3, pkeys[0]) if pkeys else ""
            return first_page_cache[sid]

        buf: list[str] = []

        def flush_shard() -> None:
            if not buf:
                return
            idx = len(shards)
            name = f"requests-{idx:03d}.jsonl"
            data = "".join(buf).encode("utf-8")
            (pack_dir / name).write_bytes(data)
            shards.append({
                "file": name,
                "count": len(buf),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })
            buf.clear()

        for row in todo:
            seg_id, seg_scope, prio, folder, _forder, item_type, subj_flag, pkeys_json, day_first = row
            pkeys = json.loads(pkeys_json)
            text = assemble_segment_text(ocr_conn, stage3, pkeys)
            if not text.strip():
                empty_skipped += 1
                continue
            f_list = by_folder[folder]
            _, idx = pos_in_folder[seg_id]
            neighbours: list[tuple[str, str]] = []
            if seg_scope != "audio":
                for offset, label in ((-3, "P3"), (-2, "P2"), (-1, "P1"), (1, "N1"), (2, "N2"), (3, "N3")):
                    j = idx + offset
                    if 0 <= j < len(f_list):
                        ntxt = first_text(f_list[j])
                        if ntxt:
                            neighbours.append((label, ntxt))
            prompt = build_prompt(
                text,
                neighbours,
                day_first=bool(day_first),
                item_type=item_type,
                subject_vocab=vocab if subj_flag else None,
            )
            req_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
            buf.append(json.dumps({
                "segment_id": seg_id,
                "scope": seg_scope,
                "bucket_priority": prio,
                "request_sha256": req_sha,
                "prompt": prompt,
            }, ensure_ascii=False) + "\n")
            total_exported += 1
            if len(buf) >= shard_size:
                flush_shard()
        flush_shard()

    manifest = {
        "schema": 1,
        "item": "W49.colab-corpus-convert-full",
        "routePreference": ["google/gemini-4-helium", "google/gemini-4-hydrogen", "google/gemini-3.8-flash"],
        "exported": total_exported,
        "emptySkipped": empty_skipped,
        "shards": shards,
        "createdAt": time.time(),
    }
    atomic_json(pack_dir / "manifest.json", manifest)
    return manifest


def import_colab_pack(stage3: Path, stage2: Path, results_dir: Path) -> dict:
    """Validate and import JSONL replies from Colab CPU `google.colab.ai` into stage3/metadata.sqlite."""
    db_path = stage3 / "metadata.sqlite"
    ocr_path = stage2 / "ocr.sqlite"
    vocab_file = stage3 / "tag-vocabulary.json"
    vocab_set = set(json.loads(vocab_file.read_text(encoding="utf-8"))["tags"]) if vocab_file.is_file() else set()

    with closing(sqlite3.connect(db_path)) as conn:
        all_segs = conn.execute(
            "SELECT segment_id, scope, bucket_priority, folder, folder_order, item_type, "
            "subject_tagging, page_keys_json, day_first FROM segments"
        ).fetchall()
    seg_by_id = {r[0]: r for r in all_segs}
    by_folder: dict[str, list[tuple]] = defaultdict(list)
    for row in all_segs:
        by_folder[row[3]].append(row)
    for f in by_folder:
        by_folder[f].sort(key=lambda r: r[4])
    pos_in_folder = {row[0]: (f, idx) for f, flist in by_folder.items() for idx, row in enumerate(flist)}

    counts = Counter({"imported": 0, "parse-error": 0, "skipped-unknown": 0, "call-error": 0})
    with (
        closing(sqlite3.connect(db_path)) as conn,
        closing(sqlite3.connect(f"file:{ocr_path}?mode=ro", uri=True)) as ocr_conn,
    ):
        first_page_cache: dict[str, str] = {}

        def first_text(seg_row: tuple) -> str:
            sid = seg_row[0]
            if sid not in first_page_cache:
                pkeys = json.loads(seg_row[7])
                first_page_cache[sid] = _read_page_text(ocr_conn, stage3, pkeys[0]) if pkeys else ""
            return first_page_cache[sid]

        for path in sorted(results_dir.glob("*.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                seg_id = rec.get("segment_id")
                seg = seg_by_id.get(seg_id)
                if not seg:
                    counts["skipped-unknown"] += 1
                    continue
                raw = rec.get("text")
                model = str(rec.get("model") or "google.colab.ai")
                route = str(rec.get("route") or f"google.colab.ai:{model}")
                req_sha = str(rec.get("request_sha256") or "")
                if not isinstance(raw, str) or not raw.strip():
                    counts["call-error"] += 1
                    continue
                pkeys = json.loads(seg[7])
                text = assemble_segment_text(ocr_conn, stage3, pkeys)
                neighbours: list[tuple[str, str]] = []
                if seg[1] != "audio":
                    f_list = by_folder[seg[3]]
                    _, idx = pos_in_folder[seg_id]
                    for offset, label in ((-3, "P3"), (-2, "P2"), (-1, "P1"), (1, "N1"), (2, "N2"), (3, "N3")):
                        j = idx + offset
                        if 0 <= j < len(f_list):
                            ntxt = first_text(f_list[j])
                            if ntxt:
                                neighbours.append((label, ntxt))
                try:
                    norm = M.normalize_unified_reply(raw, text, neighbours, has_image=False)
                    if seg[6]:
                        stags = _extract_subject_tags(raw, vocab_set)
                        if stags:
                            norm["subjectTags"] = stags
                except Exception as exc:
                    conn.execute(
                        "INSERT OR REPLACE INTO results VALUES (?,?,?,?,?,?,?,?,?)",
                        (seg_id, req_sha, route, model, "parse-error", raw, None, f"{type(exc).__name__}: {exc}", time.time()),
                    )
                    counts["parse-error"] += 1
                    continue
                conn.execute(
                    "INSERT OR REPLACE INTO results VALUES (?,?,?,?,?,?,?,?,?)",
                    (seg_id, req_sha, route, model, "ok", raw, json.dumps(norm, sort_keys=True, ensure_ascii=False), None, time.time()),
                )
                counts["imported"] += 1
        conn.commit()
    return dict(counts)


def summarize(stage3: Path) -> dict:
    db_path = stage3 / "metadata.sqlite"
    if not db_path.is_file():
        return {"exists": False}
    with closing(sqlite3.connect(db_path)) as conn:
        total = conn.execute("SELECT COUNT(*) FROM segments").fetchone()[0]
        by_scope = dict(conn.execute("SELECT scope, COUNT(*) FROM segments GROUP BY scope").fetchall())
        by_status = dict(conn.execute("SELECT status, COUNT(*) FROM results GROUP BY status").fetchall())
        by_scope_done = {}
        for sc, st, cnt in conn.execute(
            "SELECT s.scope, COALESCE(r.status, 'pending'), COUNT(*) "
            "FROM segments s LEFT JOIN results r ON r.segment_id = s.segment_id "
            "GROUP BY s.scope, COALESCE(r.status, 'pending')"
        ):
            by_scope_done.setdefault(sc, {})[st] = cnt
        meta_rows = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    return {
        "totalSegments": total,
        "byScope": by_scope,
        "byStatus": by_status,
        "byScopeStatus": by_scope_done,
        "build": json.loads(meta_rows["build"]) if "build" in meta_rows else None,
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = cli.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="Build/refresh Stage 3 segment queue in metadata.sqlite")
    p_build.add_argument("--state", type=Path, default=DEFAULT_STAGE1)
    p_build.add_argument("--kit", type=Path, default=DEFAULT_KIT)
    p_build.add_argument("--out", type=Path, default=DEFAULT_STAGE3)

    p_run = sub.add_parser("run", help="Run pending Stage 3 metadata segments via agy subscription")
    p_run.add_argument("--out", type=Path, default=DEFAULT_STAGE3)
    p_run.add_argument("--stage2", type=Path, default=DEFAULT_STAGE2)
    p_run.add_argument("--limit", type=int, default=None)
    p_run.add_argument("--scope", type=str, default=None)
    p_run.add_argument("--max-priority", type=int, default=None)
    p_run.add_argument("--concurrency", type=int, default=4)
    p_run.add_argument("--model", type=str, default=PRIMARY_MODEL)
    p_run.add_argument("--fallback-model", type=str, default=FALLBACK_MODEL)
    p_run.add_argument("--retry-errors", action="store_true")

    p_sum = sub.add_parser("summary", help="Print Stage 3 metadata progress summary")
    p_sum.add_argument("--out", type=Path, default=DEFAULT_STAGE3)

    p_exp = sub.add_parser("export-colab-pack", help="Export pending prompts as sharded JSONL for Colab google.colab.ai")
    p_exp.add_argument("--out", type=Path, default=DEFAULT_STAGE3)
    p_exp.add_argument("--stage2", type=Path, default=DEFAULT_STAGE2)
    p_exp.add_argument("--pack-dir", type=Path, required=True)
    p_exp.add_argument("--limit", type=int, default=None)
    p_exp.add_argument("--scope", type=str, default=None)
    p_exp.add_argument("--max-priority", type=int, default=None)
    p_exp.add_argument("--shard-size", type=int, default=5000)

    p_imp = sub.add_parser("import-colab-pack", help="Import JSONL replies from Colab google.colab.ai into metadata.sqlite")
    p_imp.add_argument("--out", type=Path, default=DEFAULT_STAGE3)
    p_imp.add_argument("--stage2", type=Path, default=DEFAULT_STAGE2)
    p_imp.add_argument("--results-dir", type=Path, required=True)

    args = cli.parse_args()
    os.umask(0o077)
    if args.cmd == "build":
        manifest_file = args.state / "phase2-manifest.json"
        roots = json.loads(manifest_file.read_bytes())["sourceRootByTree"].values()
        out = private_destination(args.out, *roots)
        print(json.dumps(build_segments(manifest_file, args.kit, out), indent=2))
    elif args.cmd == "run":
        print(json.dumps(run_metadata(
            args.out, args.stage2,
            limit=args.limit,
            scope=args.scope,
            max_priority=args.max_priority,
            concurrency=args.concurrency,
            model=args.model,
            fallback_model=args.fallback_model or None,
            retry_errors=args.retry_errors,
        ), indent=2))
    elif args.cmd == "summary":
        print(json.dumps(summarize(args.out), indent=2))
    elif args.cmd == "export-colab-pack":
        print(json.dumps(export_colab_pack(
            args.out, args.stage2, args.pack_dir,
            limit=args.limit, scope=args.scope, max_priority=args.max_priority, shard_size=args.shard_size,
        ), indent=2))
    elif args.cmd == "import-colab-pack":
        print(json.dumps(import_colab_pack(args.out, args.stage2, args.results_dir), indent=2))


if __name__ == "__main__":
    main()
