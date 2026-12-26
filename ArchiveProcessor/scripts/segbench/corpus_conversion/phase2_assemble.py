"""Stage 4 Phase 2 corpus assembly: fast persistent Release workers + batched veraPDF + carry-forward.

Reads Stage 1 (phase2-manifest.json), Stage 2 (ocr.sqlite, sherlock-kit/pages-*.jsonl),
and Stage 3 (metadata.sqlite, copied-pages.json, transcripts/) read-only, and writes the
derived Archive Suite corpus onto the 2 TB external HD using ArchiveProcessor's native
CataloguePairFiler / PDFGenerator / PreservationFiler pipeline.

Usage:
  phase2_assemble.py plan      [--state DIR] [--output DIR]
  phase2_assemble.py run       [--state DIR] [--output DIR] [--tool BIN] [--workers 4]
                               [--limit N] [--max-seconds S] [--pdf-image-mb 1.5]
                               [--verify-every 500] [--scratch]
  phase2_assemble.py verify-pdfs [--state DIR] [--output DIR] [--batch-size 500] [--limit N]
  phase2_assemble.py finalize  [--state DIR] [--output DIR] [--tool BIN] [--scratch]
"""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import queue
import random
import select
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import uuid
import xml.etree.ElementTree as ET

import pymupdf as fitz

_PYMUPDF_LOCK = threading.Lock()

from inventory import FINDER_INFO, FINDER_TAGS, atomic_json, fingerprint, get_xattr, private_destination
import metadata as M

DEFAULT_STATE = Path("/Volumes/Archive Test/W49.colab-corpus-convert-full")
DEFAULT_OUTPUT = Path("/Volumes/Archive Test/Phase 2 Archival Photos")
DEFAULT_PHASE1_ROOT = Path("/Volumes/Archive Test/Phase 1 Archival Photos")
DEFAULT_PHASE1_BASELINE = Path("/Volumes/Archive Test/W49.colab-corpus-convert/stage1/test-corpus-baseline.json")
EXTERNAL = Path("/Volumes/Archive Test")

DIRECT_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".jp2", ".cr2", ".bmp"}
PHOTOGRAPHED_EXTS = {".jpg", ".jpeg", ".heic", ".heif", ".cr2"}
PRIMARY_MODEL = "Qwen/Qwen3.6-35B-A3B-FP8"
CHECKER_MODEL = "Qwen/Qwen3.5-9B"
CLUSTER_NAME = "sherlock"

DB_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    document_uuid TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    derived_path TEXT,
    status TEXT NOT NULL,
    file_id TEXT,
    root_guid TEXT,
    pdf_sha256 TEXT,
    companion_sha256 TEXT,
    physical_pages INTEGER,
    verapdf_ok INTEGER NOT NULL DEFAULT 0,
    label_json TEXT,
    error TEXT,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_status ON items(status, verapdf_ok);
"""


def _open_db(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=60.0)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(DB_SCHEMA)
    return conn


def _unsigned_bytes(hex_digest: str) -> str:
    return base64.b64encode(bytes.fromhex(hex_digest)).decode("ascii")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _copy_raw_verified(src: Path, dst: Path, expected_sha256: str) -> None:
    """Copy raw bytes without Finder xattrs, atomically, and verify SHA-256."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.tmp-{uuid.uuid4().hex[:8]}")
    h = hashlib.sha256()
    try:
        with src.open("rb") as fin, tmp.open("wb") as fout:
            while chunk := fin.read(1 << 20):
                h.update(chunk)
                fout.write(chunk)
            fout.flush()
            os.fsync(fout.fileno())
        if h.hexdigest() != expected_sha256:
            raise ValueError(f"SHA-256 mismatch copying {src}: expected {expected_sha256}, got {h.hexdigest()}")
        os.replace(tmp, dst)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def _check_external_space(output: Path, min_free_gib: float, *, scratch: bool) -> float:
    if scratch:
        if not output.is_relative_to(Path("/private/tmp")) and not output.is_relative_to(Path("/tmp")):
            raise ValueError(f"scratch output must be under /tmp or /private/tmp: {output}")
        return shutil.disk_usage(output if output.exists() else output.parent).free / (1024 ** 3)
    if not output.is_relative_to(EXTERNAL) or output == EXTERNAL or not EXTERNAL.is_mount():
        raise ValueError(f"Phase 2 output must be below mounted {EXTERNAL}: {output}")
    mounts = subprocess.run(["/sbin/mount"], check=True, capture_output=True, text=True).stdout.splitlines()
    if not any(f" on {EXTERNAL} ({kind}," in line for line in mounts for kind in ("apfs", "hfs")):
        raise ValueError("Archive Test is neither APFS nor HFS+")
    free_gib = shutil.disk_usage(EXTERNAL).free / (1024 ** 3)
    if free_gib < min_free_gib:
        raise RuntimeError(f"Archive Test free space {free_gib:.1f} GiB is below guardrail {min_free_gib:.1f} GiB")
    return free_gib


def _ensure_root_marker(output: Path, root_guid: str, *, created_at: str | None = None) -> str:
    """Pre-seed .archive-suite-root.json with Phase 1's exact Reader root GUID."""
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker_path = output / ".archive-suite-root.json"
    expected_guid = str(uuid.UUID(root_guid)).lower()
    if marker_path.exists():
        existing = json.loads(marker_path.read_bytes())
        if str(uuid.UUID(existing["guid"])).lower() != expected_guid:
            raise ValueError(
                f"Existing root marker GUID {existing['guid']} disagrees with Phase 1 rootGUID {expected_guid}"
            )
        return expected_guid
    payload = {
        "createdAt": created_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "guid": expected_guid,
        "kind": "reader",
        "name": output.name,
    }
    atomic_json(marker_path, payload)
    return expected_guid


def _resolve_source_path(manifest: dict, entry: dict) -> Path:
    root = Path(manifest["sourceRootByTree"][entry["sourceTree"]])
    return root / entry["manifestPath"]


def _resolve_jpeg_path(manifest: dict, entry: dict) -> Path | None:
    if "jpeg" not in entry or not entry["jpeg"]:
        return None
    return Path(manifest["backupRoot"]) / entry["jpeg"]["manifestPath"]


def _merge_phase2_metadata(
    entry: dict,
    seg_meta: dict | None,
    *,
    revision_seed: uuid.UUID,
) -> dict:
    """Merge Finder tags + Stage 3 metadata, adding AI subject tags ONLY for untagged new material."""
    fields = (seg_meta or {}).get("fields") or {}
    route = (seg_meta or {}).get("route")
    subject_tagging = bool((seg_meta or {}).get("subject_tagging"))
    merged = M.merge(
        entry.get("tags") or [],
        entry.get("colour"),
        fields,
        model_route=route,
        revision_seed=revision_seed,
    )
    if subject_tagging:
        raw_tags = fields.get("subjectTags")
        if isinstance(raw_tags, list):
            cleaned = []
            seen = set()
            for t in raw_tags:
                if isinstance(t, str):
                    s = t.strip()
                    if s and s.casefold() not in seen:
                        seen.add(s.casefold())
                        cleaned.append(s)
            if cleaned and "subjects" not in merged["documentFields"]:
                merged["documentFields"]["subjects"] = M._field(
                    revision_seed,
                    "subjects",
                    cleaned,
                    "model",
                    [M._evidence("metadata-reading", cleaned, route=route)],
                )
    return merged


def _carry_forward_phase1_edits(
    record: dict,
    entry: dict,
    phase1_root: Path | None,
) -> bool:
    """If the owner edited this file in Phase 1 Archive Reader, preserve 100% of user edits.

    Fails closed if a Phase 1 entry's root or companion file is missing so owner edits can never
    be silently dropped.
    """
    p1 = entry.get("phase1")
    if not p1:
        return False
    if phase1_root is None or not phase1_root.is_dir():
        raise FileNotFoundError(f"Phase 1 root required for carry-forward of {entry.get('documentUUID')}: {phase1_root}")
    comp_path = phase1_root / (p1["baselineRelativePath"] + ".archivesuite.json")
    if not comp_path.is_file():
        raise FileNotFoundError(f"Phase 1 companion missing for {entry.get('documentUUID')}: {comp_path}")
    live_sha = _sha256_file(comp_path)
    if live_sha == p1["companionSHA256"]:
        return False
    live = json.loads(comp_path.read_bytes())
    applied = False
    for section in ("fileFields",):
        live_fields = live.get(section) or {}
        for key, envelope in live_fields.items():
            if isinstance(envelope, dict) and (envelope.get("origin") == "user" or bool(envelope.get("checkedRevision"))):
                record[section][key] = envelope
                applied = True
    live_docs = live.get("documents") or []
    if live_docs and record.get("documents"):
        live_df = live_docs[0].get("fields") or {}
        for key, envelope in live_df.items():
            if isinstance(envelope, dict) and (envelope.get("origin") == "user" or bool(envelope.get("checkedRevision"))):
                record["documents"][0]["fields"][key] = envelope
                applied = True
    return applied


def _make_record(entry: dict, merged: dict, *, file_id: str, document_id: str, namespace: uuid.UUID) -> dict:
    def identity(name: str) -> str:
        return str(uuid.uuid5(namespace, f"{document_id}/{name}"))

    document = {"id": document_id, "ownerFileID": file_id, "fields": merged["documentFields"]}
    pages = []
    for index in range(entry["pageCount"]):
        for role in ("image", "text"):
            pages.append(
                {
                    "id": identity(f"{index}/{role}"),
                    "physicalIndex": len(pages),
                    "documentID": document_id,
                    "sourcePageID": identity(f"page/{index}"),
                    "role": role,
                }
            )
    record: dict = {
        "schema": 1,
        "fileID": file_id,
        "contentRevision": identity("content"),
        "revision": identity("revision"),
        "parents": [],
        "pages": pages,
        "documents": [document],
        "fileFields": merged["fileFields"],
        "legacyFinderTags": entry.get("tags") or [],
    }
    for field in ("conflicts", "enclosureCue"):
        if field in merged:
            record[field] = merged[field]
    return record


def _render_pdf_page(pdf_path: Path, page_index: int, clockwise: int, out_jpg: Path) -> None:
    """Render one PDF page to a temporary JPEG (serialized because PyMuPDF is not thread-safe)."""
    with _PYMUPDF_LOCK:
        doc = fitz.open(str(pdf_path))
        try:
            page = doc.load_page(page_index)
            pix = page.get_pixmap(dpi=200, alpha=False)
            from PIL import Image

            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            if clockwise % 360:
                img = img.rotate(-clockwise, expand=True)
            img.save(out_jpg, format="JPEG", quality=90)
        finally:
            doc.close()


class SwiftStreamWorker:
    """Persistent ArchiveProcessor --corpus-conversion assemble-stream subprocess."""

    def __init__(self, tool: Path, stderr_log: Path, *, nice: int = 10, timeout_s: float = 300.0):
        self.tool = tool
        self.stderr_log = stderr_log
        self.nice = nice
        self.timeout_s = timeout_s
        self.proc: subprocess.Popen[str] | None = None
        self.err_file = None
        self.lock = threading.Lock()

    @staticmethod
    def _dir_progress(watch_dir: Path) -> tuple[int, int, int]:
        count = 0
        max_mtime_ns = 0
        total_bytes = 0
        try:
            with os.scandir(watch_dir) as it:
                for entry in it:
                    try:
                        st = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    count += 1
                    if st.st_mtime_ns > max_mtime_ns:
                        max_mtime_ns = st.st_mtime_ns
                    total_bytes += st.st_size
        except OSError:
            pass
        return (count, max_mtime_ns, total_bytes)

    def _readline_timeout(
        self,
        timeout_s: float,
        *,
        watch_dir: Path | None = None,
        stall_timeout_s: float | None = None,
        poll_interval_s: float = 10.0,
    ) -> str:
        assert self.proc is not None and self.proc.stdout is not None
        now = time.monotonic()
        hard_deadline = now + timeout_s
        last_activity = now
        last_sig = self._dir_progress(watch_dir) if (watch_dir is not None and stall_timeout_s is not None) else None
        while True:
            now = time.monotonic()
            remaining = hard_deadline - now
            if remaining <= 0:
                self.close(force=True)
                raise TimeoutError(f"Swift worker timed out after {timeout_s:.0f}s (see {self.stderr_log})")
            wait_s = remaining
            if watch_dir is not None and stall_timeout_s is not None:
                stall_remaining = stall_timeout_s - (now - last_activity)
                if stall_remaining <= 0:
                    self.close(force=True)
                    raise TimeoutError(
                        f"Swift worker stalled (no work-dir progress for {stall_timeout_s:.0f}s; see {self.stderr_log})"
                    )
                wait_s = min(wait_s, stall_remaining, poll_interval_s)
            ready, _, _ = select.select([self.proc.stdout], [], [], max(0.0, wait_s))
            if ready:
                return self.proc.stdout.readline()
            if watch_dir is not None and stall_timeout_s is not None:
                sig = self._dir_progress(watch_dir)
                if sig != last_sig:
                    last_sig = sig
                    last_activity = time.monotonic()

    def _start(self) -> None:
        self.stderr_log.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.err_file = self.stderr_log.open("ab")
        cmd = ["/usr/bin/nice", "-n", str(self.nice), str(self.tool), "--corpus-conversion", "assemble-stream"]
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.err_file,
            text=True,
            bufsize=1,
            env={**os.environ, "ARCHIVEPROC_HEADLESS": "1"},
        )
        handshake = self._readline_timeout(15.0)
        try:
            parsed = json.loads(handshake)
        except Exception as exc:
            self.close()
            raise RuntimeError(f"Swift worker failed startup handshake: {handshake!r} ({exc})") from exc
        if not parsed.get("ready"):
            self.close()
            raise RuntimeError(f"Swift worker unexpected handshake: {parsed!r}")

    def send(
        self,
        payload: dict,
        *,
        timeout_s: float | None = None,
        watch_dir: Path | None = None,
        stall_timeout_s: float | None = None,
        poll_interval_s: float = 10.0,
    ) -> dict:
        expected_op = str(uuid.UUID(payload["operationID"])).lower()
        deadline = timeout_s if timeout_s is not None else self.timeout_s
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
            assert self.proc is not None and self.proc.stdin is not None and self.proc.stdout is not None
            line = json.dumps(payload, separators=(",", ":")) + "\n"
            self.proc.stdin.write(line)
            self.proc.stdin.flush()
            reply = self._readline_timeout(
                deadline,
                watch_dir=watch_dir,
                stall_timeout_s=stall_timeout_s,
                poll_interval_s=poll_interval_s,
            )
            if not reply:
                self.close()
                raise RuntimeError(f"Swift worker exited unexpectedly (see {self.stderr_log})")
            try:
                parsed = json.loads(reply)
            except Exception as exc:
                self.close()
                raise RuntimeError(f"Swift worker sent non-JSON stdout (desync prevented): {reply[:200]!r}") from exc
            got_op = parsed.get("operationID")
            if not got_op or str(uuid.UUID(got_op)).lower() != expected_op:
                self.close()
                raise RuntimeError(f"Swift worker operationID mismatch: expected {expected_op}, got {got_op!r}")
            if not parsed.get("ok"):
                raise RuntimeError(f"Swift assemble error: {parsed.get('error')}")
            return parsed["receipt"]

    def close(self, *, force: bool = False) -> None:
        if self.proc is not None:
            try:
                if force:
                    self.proc.kill()
                if self.proc.stdin:
                    self.proc.stdin.close()
                if self.proc.stdout:
                    self.proc.stdout.close()
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()
                try:
                    self.proc.wait(timeout=5)
                except Exception:
                    pass
            self.proc = None
        if self.err_file is not None:
            try:
                self.err_file.close()
            except Exception:
                pass
            self.err_file = None


def _run_swift_oneshot(tool: Path, work_dir: Path, command: str, payload: dict) -> object:
    work_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    req = work_dir / f"{command}-{uuid.uuid4().hex[:8]}.json"
    try:
        req.write_text(json.dumps(payload), encoding="utf-8")
        res = subprocess.run(
            [str(tool), "--corpus-conversion", command, str(req)],
            check=True,
            capture_output=True,
            text=True,
            env={**os.environ, "ARCHIVEPROC_HEADLESS": "1"},
        )
        return json.loads(res.stdout)
    finally:
        req.unlink(missing_ok=True)


def _norm_path_key(p: str) -> str:
    return unicodedata.normalize("NFC", os.path.realpath(p))


def validate_pdf_batch(paths: list[Path], timeout: int = 600) -> dict[str, tuple[bool, str | None]]:
    """Run one veraPDF JVM over a batch of PDFs; return {str(path): (is_compliant, error)}."""
    if not paths:
        return {}
    res = subprocess.run(
        ["verapdf", "--format", "xml", "--flavour", "2b", *[str(p) for p in paths]],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if not res.stdout.strip():
        raise RuntimeError(f"verapdf returned empty output (rc={res.returncode}): {res.stderr.strip()}")
    root = ET.fromstring(res.stdout)
    by_norm: dict[str, str] = {_norm_path_key(str(p)): str(p) for p in paths}
    results: dict[str, tuple[bool, str | None]] = {}
    unmatched = []
    for job in root.iter():
        if job.tag.rsplit("}", 1)[-1] != "job":
            continue
        name = next((el.text for el in job.iter() if el.tag.rsplit("}", 1)[-1] == "name"), None)
        if not name:
            continue
        orig = by_norm.get(_norm_path_key(name))
        if orig is None:
            unmatched.append(name)
            continue
        rep = next((el for el in job.iter() if el.tag.rsplit("}", 1)[-1] == "validationReport"), None)
        exc = next((el for el in job.iter() if el.tag.rsplit("}", 1)[-1] == "taskException"), None)
        if rep is not None and rep.get("isCompliant") == "true":
            results[orig] = (True, None)
        else:
            msg = exc.text.strip() if (exc is not None and exc.text) else "non-compliant PDF/A-2b"
            results[orig] = (False, msg)
    if unmatched:
        raise RuntimeError(f"veraPDF reported {len(unmatched)} unmatched path(s), e.g. {unmatched[0]!r}")
    for p in paths:
        if str(p) not in results:
            results[str(p)] = (False, "missing from veraPDF report")
    return results


def _load_stage_inputs(state: Path) -> tuple[dict, dict, dict, dict, dict]:
    """Load manifest, copied-pages, kit doc pages, OCR lookup, and Stage 3 metadata."""
    manifest = json.loads((state / "stage1/phase2-manifest.json").read_bytes())
    copied_path = state / "stage3/copied-pages.json"
    copied = json.loads(copied_path.read_bytes()) if copied_path.exists() else {"skipped": [], "largerImages": [], "convertBoth": []}

    kit_pages: dict[str, list[tuple[int, str, int]]] = {}
    for p in sorted((state / "sherlock-kit").glob("pages-*.jsonl")):
        with p.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                packed = row.get("packedSHA256")
                if not packed:
                    continue
                page_idx = int(row.get("page", 0))
                cw = int(row.get("clockwise", 0))
                for doc in row.get("documents", []):
                    kit_pages.setdefault(doc["documentUUID"], []).append((page_idx, packed, cw))
    for u in kit_pages:
        kit_pages[u].sort(key=lambda x: x[0])

    meta_by_doc: dict[str, dict] = {}
    mcon = sqlite3.connect(f"file:{state / 'stage3/metadata.sqlite'}?mode=ro", uri=True)
    try:
        for seg_id, scope, subj, uuids_json, route, model, status, norm_json in mcon.execute(
            "SELECT s.segment_id, s.scope, s.subject_tagging, s.document_uuids_json, "
            "r.route, r.model, r.status, r.normalized_json "
            "FROM segments s JOIN results r ON s.segment_id = r.segment_id"
        ):
            fields = json.loads(norm_json) if norm_json else {}
            rec = {
                "segment_id": seg_id,
                "scope": scope,
                "subject_tagging": bool(subj),
                "route": route,
                "model": model,
                "status": status,
                "fields": fields,
            }
            for u in json.loads(uuids_json):
                meta_by_doc[u] = rec
    finally:
        mcon.close()

    ocr_by_packed: dict[str, tuple[str, str, str, bool]] = {}
    ocon = sqlite3.connect(f"file:{state / 'stage2/ocr.sqlite'}?mode=ro", uri=True)
    try:
        for packed, p_text, p_reason, c_text, c_reason, kind in ocon.execute(
            "SELECT packed_sha256, primary_text, primary_reason, checker_text, checker_reason, kind FROM pages"
        ):
            if p_text and not p_reason:
                ocr_by_packed[packed] = (p_text, PRIMARY_MODEL, kind or "unknown", False)
            elif c_text and not c_reason:
                ocr_by_packed[packed] = (c_text, CHECKER_MODEL, kind or "unknown", False)
            else:
                # Rejected/looped/failed readings are NEVER filed as normal transcriptions.
                ocr_by_packed[packed] = ("", PRIMARY_MODEL, kind or "unknown", True)
    finally:
        ocon.close()

    return manifest, copied, kit_pages, meta_by_doc, ocr_by_packed


def _drain_requested() -> bool:
    agent_state = os.environ.get("AGENT_STATE")
    if not agent_state:
        return False
    return (Path(agent_state) / "drain-request.json").exists()


def _touch_heartbeat() -> None:
    worker_state = os.environ.get("AGENT_WORKER_STATE")
    if worker_state:
        hb = Path(worker_state) / "heartbeat"
        try:
            hb.touch()
        except OSError:
            pass


def _copy_audio_item(
    entry: dict,
    manifest: dict,
    state: Path,
    output: Path,
    seg_meta: dict | None,
    wav_by_target_uuid: dict[str, dict],
) -> None:
    src = _resolve_source_path(manifest, entry)
    rel = entry["derivedRelativePath"]
    dst = output / rel
    _copy_raw_verified(src, dst, entry["sha256"])

    doc_uuid = entry["documentUUID"]
    tdir = state / "stage3/transcripts"
    copied_transcripts = []
    for suffix in (".whisper-large-v3.txt", ".whisper-large-v3.json", ".gemini-audio.txt", ".gemini-audio.json"):
        tsrc = tdir / f"{doc_uuid}{suffix}"
        if tsrc.is_file():
            tdst = dst.with_name(dst.name + suffix)
            _copy_raw_verified(tsrc, tdst, _sha256_file(tsrc))
            copied_transcripts.append(tdst.name)
    if not copied_transcripts:
        raise FileNotFoundError(f"No transcripts found in {tdir} for audio {doc_uuid} ({rel})")

    seed = uuid.UUID(doc_uuid)
    merged = _merge_phase2_metadata(entry, seg_meta, revision_seed=seed)
    sidecar = {
        "schema": 1,
        "documentUUID": doc_uuid,
        "derivedRelativePath": rel,
        "sourceManifestPath": entry["manifestPath"],
        "sourceSHA256": entry["sha256"],
        "transcripts": copied_transcripts,
        "metadata": merged,
    }
    if doc_uuid in wav_by_target_uuid:
        w = wav_by_target_uuid[doc_uuid]
        sidecar["wavMaster"] = {
            "manifestPath": w["manifestPath"],
            "sha256": w["sha256"],
            "bytes": w["bytes"],
        }
    atomic_json(dst.with_name(dst.name + ".metadata.json"), sidecar)


def _copy_misc_item(entry: dict, manifest: dict, output: Path) -> None:
    src = _resolve_source_path(manifest, entry)
    rel = entry["derivedRelativePath"]
    dst = output / rel
    _copy_raw_verified(src, dst, entry["sha256"])
    if entry.get("tags") or entry.get("colour"):
        sidecar = {
            "schema": 1,
            "documentUUID": entry["documentUUID"],
            "derivedRelativePath": rel,
            "sourceManifestPath": entry["manifestPath"],
            "sourceSHA256": entry["sha256"],
            "legacyFinderTags": entry.get("tags") or [],
            "colour": entry.get("colour"),
        }
        atomic_json(dst.with_name(dst.name + ".metadata.json"), sidecar)


def _process_convert_item(
    entry: dict,
    manifest: dict,
    entries_by_uuid: dict[str, dict],
    larger_map: dict[str, dict],
    kit_pages: dict[str, list[tuple[int, str, int]]],
    meta_by_doc: dict[str, dict],
    ocr_by_packed: dict[str, tuple[str, str, str]],
    output: Path,
    scratch_root: Path,
    worker: SwiftStreamWorker,
    namespace: uuid.UUID,
    phase1_root: Path | None,
    pdf_image_mb: float,
) -> dict:
    doc_uuid = entry["documentUUID"]
    rel = entry["derivedRelativePath"]
    p1 = entry.get("phase1")
    file_id = p1["fileID"] if p1 else str(uuid.uuid5(namespace, f"file:{doc_uuid}"))
    document_id = p1["documentID"] if p1 else doc_uuid
    op_id = str(uuid.uuid5(namespace, f"op:{doc_uuid}"))
    rev_seed = uuid.UUID(op_id)

    seg_meta = meta_by_doc.get(doc_uuid)
    merged = _merge_phase2_metadata(entry, seg_meta, revision_seed=rev_seed)
    record = _make_record(entry, merged, file_id=file_id, document_id=document_id, namespace=namespace)
    _carry_forward_phase1_edits(record, entry, phase1_root)

    src_path = _resolve_source_path(manifest, entry)
    src_sha = entry["sha256"]

    # Determine image source (largerImages override, matched JPEG, or self)
    image_entry = entry
    orig_jpeg_path: Path | None = None
    orig_jpeg_sha: str | None = None
    if doc_uuid in larger_map:
        from_uuid = larger_map[doc_uuid]["documentUUID"]
        image_entry = entries_by_uuid[from_uuid]
        img_src_jpeg = _resolve_jpeg_path(manifest, image_entry) if image_entry["pageCount"] == 1 else None
        if img_src_jpeg is not None:
            orig_jpeg_path = img_src_jpeg
            orig_jpeg_sha = image_entry["jpeg"]["sha256"]
        else:
            orig_jpeg_path = _resolve_source_path(manifest, image_entry)
            orig_jpeg_sha = image_entry["sha256"]
    elif entry["pageCount"] == 1 and "jpeg" in entry and entry["jpeg"]:
        orig_jpeg_path = _resolve_jpeg_path(manifest, entry)
        orig_jpeg_sha = entry["jpeg"]["sha256"]

    img_doc_uuid = image_entry["documentUUID"]
    page_rows = kit_pages.get(img_doc_uuid) or kit_pages.get(doc_uuid)
    if not page_rows or len(page_rows) != entry["pageCount"]:
        raise ValueError(f"Kit page mismatch for {doc_uuid}: expected {entry['pageCount']}, got {len(page_rows or [])}")

    work_dir = scratch_root / doc_uuid
    work_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    pages_payload = []
    render_source = orig_jpeg_path or src_path
    render_ext = render_source.suffix.lower()
    direct_ok = (entry["pageCount"] == 1) and (render_ext in DIRECT_IMAGE_EXTS)
    photographed = render_ext in PHOTOGRAPHED_EXTS
    any_ocr_rejected = False

    for page_idx, packed_sha, cw in page_rows:
        if packed_sha not in ocr_by_packed:
            raise KeyError(f"Missing OCR row in stage2/ocr.sqlite for packedSHA256={packed_sha} ({doc_uuid})")
        text, model_name, kind, rejected = ocr_by_packed[packed_sha]
        if rejected:
            any_ocr_rejected = True
        if direct_ok:
            pages_payload.append(
                {
                    "image": str(render_source),
                    "text": text,
                    "kind": kind,
                    "model": model_name,
                    "cluster": CLUSTER_NAME,
                    "photographed": photographed,
                    "rotationDegrees": cw,
                    "pdfImageMB": pdf_image_mb,
                }
            )
        else:
            tmp_jpg = work_dir / f"page-{page_idx}.jpg"
            _render_pdf_page(render_source, page_idx, cw, tmp_jpg)
            pages_payload.append(
                {
                    "image": str(tmp_jpg),
                    "text": text,
                    "kind": kind,
                    "model": model_name,
                    "cluster": CLUSTER_NAME,
                    "photographed": False,
                    "rotationDegrees": 0,
                    "pdfImageMB": pdf_image_mb,
                }
            )

    filing = {
        "root": str(output),
        "work": str(work_dir),
        "relativePath": rel,
        "source": str(src_path),
        "sourceSHA256": _unsigned_bytes(src_sha),
        "originalJPEG": str(orig_jpeg_path) if orig_jpeg_path else None,
        "originalJPEGSHA256": _unsigned_bytes(orig_jpeg_sha) if orig_jpeg_sha else None,
        "operationID": op_id,
        "record": base64.b64encode(json.dumps(record, separators=(",", ":")).encode("utf-8")).decode("ascii"),
        "pages": pages_payload,
    }
    item_timeout = max(90.0, 45.0 * max(1, int(entry["pageCount"])))
    receipt = None
    for attempt in range(6):
        try:
            receipt = worker.send(filing, timeout_s=item_timeout, watch_dir=work_dir, stall_timeout_s=240.0)
            break
        except TimeoutError:
            if attempt >= 1:
                raise
            # Transient Apple Vision/ANE stalls clear immediately on a fresh worker process.
            continue
        except RuntimeError as exc:
            # Concurrent workers filing into the same folder can briefly contend on CataloguePairFiler's lock.
            if "busy" in str(exc).lower() and attempt < 5:
                time.sleep(0.3 * (2 ** attempt) + random.uniform(0.0, 0.25))
                continue
            raise
    assert receipt is not None
    dst_pdf = output / rel
    dst_comp = dst_pdf.with_name(dst_pdf.name + ".archivesuite.json")
    if get_xattr(dst_pdf, FINDER_TAGS) is not None or ((get_xattr(dst_pdf, FINDER_INFO) or bytes(32))[9] & 14):
        raise ValueError(f"Derived PDF unexpectedly carries Finder tags/label: {rel}")

    label_info = None
    if entry.get("itemType") in ("box", "folder"):
        cl = merged.get("containerLabel") or {}
        label_info = {
            "relativePath": rel,
            "kind": entry["itemType"],
            "text": cl.get("text"),
            "reader": (seg_meta or {}).get("route"),
        }
    return {
        "document_uuid": doc_uuid,
        "action": entry["action"],
        "derived_path": rel,
        "status": "filed",
        "file_id": file_id,
        "root_guid": str(receipt["rootGUID"]).lower(),
        "pdf_sha256": _sha256_file(dst_pdf),
        "companion_sha256": _sha256_file(dst_comp),
        "physical_pages": int(receipt["physicalPages"]),
        "label_json": json.dumps(label_info) if label_info else None,
        "ocr_rejected": any_ocr_rejected,
        "work_dir": str(work_dir),
    }


def cmd_plan(args: argparse.Namespace) -> dict:
    state = Path(args.state)
    output = Path(args.output)
    manifest = json.loads((state / "stage1/phase2-manifest.json").read_bytes())
    copied_path = state / "stage3/copied-pages.json"
    copied = json.loads(copied_path.read_bytes()) if copied_path.exists() else {"skipped": [], "largerImages": []}
    skipped_uuids = {r["documentUUID"] for r in copied.get("skipped", [])}

    db_path = state / "stage4/assembly.sqlite"
    done_counts: dict[str, int] = {}
    verapdf_ok = 0
    verapdf_pending = 0
    if db_path.exists():
        conn = _open_db(db_path)
        try:
            for st, cnt in conn.execute("SELECT status, count(*) FROM items GROUP BY status"):
                done_counts[st] = cnt
            verapdf_ok = conn.execute("SELECT count(*) FROM items WHERE status='filed' AND verapdf_ok=1").fetchone()[0]
            verapdf_pending = conn.execute("SELECT count(*) FROM items WHERE status='filed' AND verapdf_ok=0").fetchone()[0]
        finally:
            conn.close()

    total_convert = sum(
        1 for e in manifest["entries"]
        if e["action"] in ("convert-pdf", "convert-image") and e["documentUUID"] not in skipped_uuids and e["bytes"] > 0
    )
    free_gib = shutil.disk_usage(EXTERNAL).free / (1024 ** 3) if EXTERNAL.exists() else 0.0
    return {
        "output": str(output),
        "totalEntries": len(manifest["entries"]),
        "skippedCopiedPages": len(skipped_uuids),
        "targetConvertPDFs": total_convert,
        "doneByStatus": done_counts,
        "remainingConvertPDFs": max(0, total_convert - done_counts.get("filed", 0)),
        "verapdfOK": verapdf_ok,
        "verapdfPending": verapdf_pending,
        "archiveTestFreeGiB": round(free_gib, 1),
    }


def cmd_verify_pdfs(args: argparse.Namespace) -> dict:
    state = Path(args.state)
    output = Path(args.output)
    conn = _open_db(state / "stage4/assembly.sqlite")
    checked = 0
    failed = 0
    t0 = time.monotonic()
    try:
        while True:
            if _drain_requested():
                break
            limit = args.batch_size
            if args.limit is not None:
                rem = args.limit - checked
                if rem <= 0:
                    break
                limit = min(limit, rem)
            rows = conn.execute(
                "SELECT document_uuid, derived_path FROM items WHERE status='filed' AND verapdf_ok=0 LIMIT ?",
                (limit,),
            ).fetchall()
            if not rows:
                break
            paths = [output / rel for _, rel in rows]
            by_path = {str(output / rel): u for u, rel in rows}
            results = validate_pdf_batch(paths)
            now = time.time()
            for p_str, (ok, err) in results.items():
                u = by_path[p_str]
                if ok:
                    conn.execute("UPDATE items SET verapdf_ok=1, updated_at=? WHERE document_uuid=?", (now, u))
                    shutil.rmtree(state / "stage4/work" / u, ignore_errors=True)
                else:
                    failed += 1
                    conn.execute("UPDATE items SET status='error', error=?, updated_at=? WHERE document_uuid=?", (f"verapdf: {err}", now, u))
            conn.commit()
            checked += len(rows)
            _touch_heartbeat()
    finally:
        conn.close()
    elapsed = round(time.monotonic() - t0, 1)
    return {"checked": checked, "failed": failed, "elapsedSeconds": elapsed}


def cmd_run(args: argparse.Namespace) -> dict:
    state = Path(args.state)
    output = Path(args.output)
    tool = Path(args.tool)
    if not tool.is_file():
        raise FileNotFoundError(f"ArchiveProcessor binary not found: {tool}")

    manifest, copied, kit_pages, meta_by_doc, ocr_by_packed = _load_stage_inputs(state)
    # Refuse writing inside any source tree, state dir, or Phase 1 root
    phase1_root = Path(args.phase1_root) if args.phase1_root else None
    protected = [Path(manifest["backupRoot"]), state]
    if manifest.get("coldRoot"):
        protected.append(Path(manifest["coldRoot"]))
    if phase1_root is not None:
        protected.append(phase1_root)
    output = private_destination(output, *protected)
    free_gib = _check_external_space(output, args.min_free_gib, scratch=args.scratch)

    p1_created = None
    if phase1_root and (phase1_root / ".archive-suite-root.json").is_file():
        p1_created = json.loads((phase1_root / ".archive-suite-root.json").read_bytes()).get("createdAt")
    expected_root_guid = _ensure_root_marker(output, manifest["phase1RootGUID"], created_at=p1_created)

    stage4 = state / "stage4"
    stage4.mkdir(mode=0o700, parents=True, exist_ok=True)
    conn = _open_db(stage4 / "assembly.sqlite")

    ns_row = conn.execute("SELECT value FROM meta WHERE key='namespace'").fetchone()
    if ns_row:
        namespace = uuid.UUID(ns_row[0])
    else:
        namespace = uuid.uuid5(uuid.NAMESPACE_URL, f"archivesuite:phase2:{expected_root_guid}")
        conn.execute("INSERT INTO meta(key, value) VALUES('namespace', ?)", (str(namespace),))
        conn.commit()

    done_uuids = {
        row[0] for row in conn.execute("SELECT document_uuid FROM items WHERE status != 'error'")
    }
    skipped_uuids = {r["documentUUID"] for r in copied.get("skipped", [])}
    larger_map = {r["documentUUID"]: r["imageFrom"] for r in copied.get("largerImages", [])}
    entries_by_uuid = {e["documentUUID"]: e for e in manifest["entries"]}
    wav_by_target_uuid = {
        e["transcriptTarget"]["documentUUID"]: e
        for e in manifest["entries"]
        if e["action"] == "transcribe-audio-master" and e.get("transcriptTarget")
    }

    # Record non-PDF items (skipped copies, wav masters, zero-byte, audio, misc, unreadable) first
    non_convert_done = 0
    pending_converts = []
    for e in manifest["entries"]:
        u = e["documentUUID"]
        if u in done_uuids:
            continue
        act = e["action"]
        now = time.time()
        if u in skipped_uuids:
            conn.execute(
                "INSERT OR REPLACE INTO items(document_uuid, action, derived_path, status, updated_at) VALUES(?,?,?,?,?)",
                (u, act, e.get("derivedRelativePath"), "skipped-copy", now),
            )
            non_convert_done += 1
        elif act == "transcribe-audio-master":
            conn.execute(
                "INSERT OR REPLACE INTO items(document_uuid, action, derived_path, status, updated_at) VALUES(?,?,?,?,?)",
                (u, act, None, "wav-master", now),
            )
            non_convert_done += 1
        elif act in ("convert-pdf", "convert-image"):
            if e["bytes"] == 0:
                conn.execute(
                    "INSERT OR REPLACE INTO items(document_uuid, action, derived_path, status, error, updated_at) VALUES(?,?,?,?,?,?)",
                    (u, act, e.get("derivedRelativePath"), "review", "zero-byte-source", now),
                )
                non_convert_done += 1
            else:
                pending_converts.append(e)
        elif act == "copy-and-transcribe-audio":
            _copy_audio_item(e, manifest, state, output, meta_by_doc.get(u), wav_by_target_uuid)
            conn.execute(
                "INSERT OR REPLACE INTO items(document_uuid, action, derived_path, status, updated_at) VALUES(?,?,?,?,?)",
                (u, act, e.get("derivedRelativePath"), "copied", now),
            )
            non_convert_done += 1
        elif act in ("copy-misc", "review-unreadable-pdf"):
            _copy_misc_item(e, manifest, output)
            st = "review" if act == "review-unreadable-pdf" else "copied"
            err = "review-unreadable-pdf" if act == "review-unreadable-pdf" else None
            conn.execute(
                "INSERT OR REPLACE INTO items(document_uuid, action, derived_path, status, error, updated_at) VALUES(?,?,?,?,?,?)",
                (u, act, e.get("derivedRelativePath"), st, err, now),
            )
            non_convert_done += 1
    conn.commit()

    if args.limit is not None:
        pending_converts = pending_converts[: args.limit]

    # Stable per-item work root so an interrupted item resumes from bound.json + reading.pdf.
    scratch_root = stage4 / "work"
    scratch_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    log_root = stage4 / "logs"
    log_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    workers_q: queue.Queue[SwiftStreamWorker] = queue.Queue()
    workers_list = [SwiftStreamWorker(tool, log_root / f"worker-{i}.stderr.log", nice=10) for i in range(args.workers)]
    for w in workers_list:
        workers_q.put(w)

    filed_count = 0
    error_count = 0
    verapdf_checked = 0
    verapdf_failed = 0
    t0 = time.monotonic()
    last_hb = t0
    stopped_reason = None

    def _run_one(entry: dict) -> tuple[dict | None, str | None, dict]:
        w = workers_q.get()
        try:
            rec = _process_convert_item(
                entry,
                manifest,
                entries_by_uuid,
                larger_map,
                kit_pages,
                meta_by_doc,
                ocr_by_packed,
                output,
                scratch_root,
                w,
                namespace,
                phase1_root,
                args.pdf_image_mb,
            )
            return rec, None, entry
        except Exception as exc:
            return None, str(exc), entry
        finally:
            workers_q.put(w)

    try:
        max_batch_items = max(50, args.verify_every) if args.verify_every > 0 else 500
        max_batch_pages = max(1, int(args.verify_max_pages))
        max_in_flight = max(1, int(args.workers))
        idx = 0
        pending_commit = 0
        committed_work_dirs: list[Path] = []
        batch_pdfs: list[tuple[str, Path, Path]] = []
        batch_pages = 0
        completed_since_check = 0
        last_progress = t0

        def _commit_pending() -> None:
            nonlocal pending_commit
            if pending_commit > 0:
                conn.commit()
                for wd in committed_work_dirs:
                    shutil.rmtree(wd, ignore_errors=True)
                committed_work_dirs.clear()
                pending_commit = 0

        def _flush_verapdf() -> None:
            nonlocal verapdf_checked, verapdf_failed, batch_pages, completed_since_check, last_hb
            _commit_pending()
            if args.verify_every > 0 and batch_pdfs:
                results = validate_pdf_batch([p for _, p, _ in batch_pdfs])
                by_path = {str(p): (u, wd) for u, p, wd in batch_pdfs}
                now = time.time()
                verified_wds: list[Path] = []
                for p_str, (ok, verr) in results.items():
                    u, wd = by_path[p_str]
                    if ok:
                        conn.execute("UPDATE items SET verapdf_ok=1, updated_at=? WHERE document_uuid=?", (now, u))
                        verified_wds.append(wd)
                        verapdf_checked += 1
                    else:
                        conn.execute("UPDATE items SET status='error', error=?, updated_at=? WHERE document_uuid=?", (f"verapdf: {verr}", now, u))
                        verapdf_failed += 1
                conn.commit()
                for wd in verified_wds:
                    shutil.rmtree(wd, ignore_errors=True)
                batch_pdfs.clear()
            elif batch_pdfs:
                batch_pdfs.clear()
            batch_pages = 0
            completed_since_check = 0
            _touch_heartbeat()
            last_hb = time.monotonic()

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            in_flight: set = set()
            in_flight_pages: dict = {}
            while idx < len(pending_converts) or in_flight:
                # Stop submitting new work on drain request or max-seconds; let active items finish cleanly.
                if stopped_reason is None:
                    if _drain_requested():
                        stopped_reason = "drain-request"
                    elif args.max_seconds and (time.monotonic() - t0) >= args.max_seconds:
                        stopped_reason = "max-seconds"

                need_flush = (
                    completed_since_check >= max_batch_items
                    or (args.verify_every > 0 and (len(batch_pdfs) >= max_batch_items or batch_pages >= max_batch_pages))
                    or (args.verify_every <= 0 and len(batch_pdfs) >= max_batch_items)
                )

                if stopped_reason is None and not need_flush:
                    while idx < len(pending_converts) and len(in_flight) < max_in_flight:
                        if _drain_requested():
                            stopped_reason = "drain-request"
                            break
                        if args.max_seconds and (time.monotonic() - t0) >= args.max_seconds:
                            stopped_reason = "max-seconds"
                            break
                        next_entry = pending_converts[idx]
                        fut = pool.submit(_run_one, next_entry)
                        in_flight.add(fut)
                        in_flight_pages[fut] = max(1, int(next_entry.get("pageCount", 1)))
                        idx += 1

                if not in_flight:
                    if need_flush:
                        _flush_verapdf()
                        if stopped_reason is None and idx < len(pending_converts):
                            _check_external_space(output, args.min_free_gib, scratch=args.scratch)
                    if stopped_reason is not None or idx >= len(pending_converts):
                        break
                    continue

                done_futs, in_flight = wait(in_flight, timeout=30.0, return_when=FIRST_COMPLETED)
                if not done_futs:
                    max_pages = max(in_flight_pages.values(), default=1)
                    idle_limit = 2.0 * max(90.0, 45.0 * max_pages) + 300.0
                    now_mono = time.monotonic()
                    if (now_mono - last_progress) < idle_limit and (now_mono - last_hb) >= 30:
                        _touch_heartbeat()
                        last_hb = now_mono
                    continue

                last_progress = time.monotonic()
                for fut in done_futs:
                    in_flight_pages.pop(fut, None)
                    rec, err, entry = fut.result()
                    now = time.time()
                    completed_since_check += 1
                    if rec is not None:
                        if rec["root_guid"] != expected_root_guid:
                            raise RuntimeError(f"Root GUID drift: {rec['root_guid']} != {expected_root_guid}")
                        ocr_note = "ocr-rejected-empty-text" if rec.get("ocr_rejected") else None
                        conn.execute(
                            "INSERT OR REPLACE INTO items("
                            "document_uuid, action, derived_path, status, file_id, root_guid, "
                            "pdf_sha256, companion_sha256, physical_pages, verapdf_ok, label_json, error, updated_at"
                            ") VALUES(?,?,?,?,?,?,?,?,?,0,?,?,?)",
                            (
                                rec["document_uuid"],
                                rec["action"],
                                rec["derived_path"],
                                rec["status"],
                                rec["file_id"],
                                rec["root_guid"],
                                rec["pdf_sha256"],
                                rec["companion_sha256"],
                                rec["physical_pages"],
                                rec["label_json"],
                                ocr_note,
                                now,
                            ),
                        )
                        batch_pdfs.append((rec["document_uuid"], output / rec["derived_path"], Path(rec["work_dir"])))
                        batch_pages += max(1, int(rec["physical_pages"]))
                        if args.verify_every <= 0:
                            committed_work_dirs.append(Path(rec["work_dir"]))
                        filed_count += 1
                    else:
                        conn.execute(
                            "INSERT OR REPLACE INTO items(document_uuid, action, derived_path, status, error, updated_at) "
                            "VALUES(?,?,?,?,?,?)",
                            (entry["documentUUID"], entry["action"], entry.get("derivedRelativePath"), "error", err, now),
                        )
                        error_count += 1
                    pending_commit += 1
                    if pending_commit >= 10:
                        _commit_pending()
                if time.monotonic() - last_hb >= 30:
                    _touch_heartbeat()
                    last_hb = time.monotonic()

            _flush_verapdf()
    finally:
        for w in workers_list:
            w.close()
        conn.close()

    elapsed = round(time.monotonic() - t0, 1)
    rate = round(filed_count / (elapsed / 60.0), 1) if elapsed > 0 else 0.0
    return {
        "nonConvertRecorded": non_convert_done,
        "filed": filed_count,
        "errors": error_count,
        "verapdfOK": verapdf_checked,
        "verapdfFailed": verapdf_failed,
        "elapsedSeconds": elapsed,
        "filesPerMin": rate,
        "stoppedReason": stopped_reason,
        "freeGiBStart": round(free_gib, 1),
    }


def cmd_finalize(args: argparse.Namespace) -> dict:
    state = Path(args.state)
    output = Path(args.output)
    tool = Path(args.tool)
    stage4 = state / "stage4"
    conn = _open_db(stage4 / "assembly.sqlite")
    manifest = json.loads((state / "stage1/phase2-manifest.json").read_bytes())
    copied_path = state / "stage3/copied-pages.json"
    copied = json.loads(copied_path.read_bytes()) if copied_path.exists() else {"skipped": []}

    try:
        err_cnt = conn.execute("SELECT count(*) FROM items WHERE status='error'").fetchone()[0]
        unverified_cnt = conn.execute("SELECT count(*) FROM items WHERE status='filed' AND verapdf_ok=0").fetchone()[0]
        if err_cnt > 0 or unverified_cnt > 0:
            raise RuntimeError(f"Cannot finalize: errors={err_cnt}, unverified_verapdf={unverified_cnt}")

        expected_uuids = {e["documentUUID"] for e in manifest["entries"]}
        accepted = {"filed", "copied", "skipped-copy", "review", "wav-master"}
        present_uuids = {
            r[0] for r in conn.execute("SELECT document_uuid, status FROM items") if r[1] in accepted
        }
        missing = expected_uuids - present_uuids
        if missing:
            raise RuntimeError(f"Cannot finalize: {len(missing)} manifest entries not yet processed")

        rows = conn.execute(
            "SELECT document_uuid, derived_path, file_id, root_guid, pdf_sha256, companion_sha256, "
            "physical_pages, label_json FROM items WHERE status='filed' ORDER BY derived_path"
        ).fetchall()
        if not rows:
            raise RuntimeError("No filed PDFs to finalize")

        root_guids = {r[3] for r in rows}
        if len(root_guids) != 1:
            raise RuntimeError(f"Multiple rootGUIDs in assembly DB: {root_guids}")
        root_guid = next(iter(root_guids))

        labels = [json.loads(r[7]) for r in rows if r[7]]
        scratch_dir = Path(tempfile.mkdtemp(prefix="w49-stage4-fin-"))
        try:
            containers_written = 0
            if labels:
                containers_written = _run_swift_oneshot(
                    tool, scratch_dir, "containers", {"root": str(output), "labels": labels}
                )
            # Verify all filed PDFs through CatalogueReader in chunks of 5000
            all_paths = [r[1] for r in rows]
            verified_total = 0
            for start in range(0, len(all_paths), 5000):
                chunk = all_paths[start : start + 5000]
                cnt = _run_swift_oneshot(tool, scratch_dir, "verify", {"root": str(output), "paths": chunk})
                if cnt != len(chunk):
                    raise RuntimeError(f"CatalogueReader verify mismatch: got {cnt}, expected {len(chunk)}")
                verified_total += int(cnt)
        finally:
            shutil.rmtree(scratch_dir, ignore_errors=True)

        # Emit durable Phase 2 closeout artifacts
        baseline_items = [
            {
                "documentID": r[0],
                "relativePath": r[1],
                "fileID": r[2],
                "rootGUID": r[3],
                "pdfSHA256": r[4],
                "companionSHA256": r[5],
                "physicalPages": r[6],
            }
            for r in rows
        ]
        atomic_json(stage4 / "phase2-baseline.json", {
            "schema": 1,
            "rootGUID": root_guid,
            "output": str(output),
            "filedCount": len(baseline_items),
            "items": baseline_items,
        })
        atomic_json(stage4 / "skipped-copied-pages.json", copied.get("skipped", []))
        review_rows = conn.execute(
            "SELECT document_uuid, action, derived_path, error FROM items WHERE status='review' ORDER BY derived_path"
        ).fetchall()
        atomic_json(stage4 / "review-items.json", [
            {"documentUUID": r[0], "action": r[1], "derivedRelativePath": r[2], "reason": r[3]} for r in review_rows
        ])
        for name in ("path-renames.json", "pdf-folders-review.json"):
            src = state / "stage1" / name
            if src.is_file():
                shutil.copy2(src, stage4 / name)

        summary = {
            "rootGUID": root_guid,
            "output": str(output),
            "filedPDFs": len(rows),
            "catalogueVerified": verified_total,
            "containersFolders": containers_written,
            "skippedCopiedPages": len(copied.get("skipped", [])),
            "reviewItems": len(review_rows),
        }
        atomic_json(stage4 / "stage4-summary.json", summary)
        return summary
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description="Phase 2 Stage 4 native PDF/A-2b corpus assembly")
    sub = cli.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser("plan")
    p_plan.add_argument("--state", default=str(DEFAULT_STATE))
    p_plan.add_argument("--output", default=str(DEFAULT_OUTPUT))

    p_run = sub.add_parser("run")
    p_run.add_argument("--state", default=str(DEFAULT_STATE))
    p_run.add_argument("--output", default=str(DEFAULT_OUTPUT))
    p_run.add_argument("--tool", required=True)
    p_run.add_argument("--phase1-root", default=str(DEFAULT_PHASE1_ROOT))
    p_run.add_argument("--workers", type=int, default=4)
    p_run.add_argument("--limit", type=int, default=None)
    p_run.add_argument("--max-seconds", type=int, default=0)
    p_run.add_argument("--pdf-image-mb", type=float, default=1.5)
    p_run.add_argument("--verify-every", type=int, default=500)
    p_run.add_argument("--verify-max-pages", type=int, default=4000)
    p_run.add_argument("--min-free-gib", type=float, default=20.0)
    p_run.add_argument("--scratch", action="store_true")

    p_vp = sub.add_parser("verify-pdfs")
    p_vp.add_argument("--state", default=str(DEFAULT_STATE))
    p_vp.add_argument("--output", default=str(DEFAULT_OUTPUT))
    p_vp.add_argument("--batch-size", type=int, default=500)
    p_vp.add_argument("--limit", type=int, default=None)

    p_fin = sub.add_parser("finalize")
    p_fin.add_argument("--state", default=str(DEFAULT_STATE))
    p_fin.add_argument("--output", default=str(DEFAULT_OUTPUT))
    p_fin.add_argument("--tool", required=True)
    p_fin.add_argument("--scratch", action="store_true")

    args = cli.parse_args(argv)
    if args.cmd == "plan":
        out = cmd_plan(args)
    elif args.cmd == "run":
        out = cmd_run(args)
    elif args.cmd == "verify-pdfs":
        out = cmd_verify_pdfs(args)
    elif args.cmd == "finalize":
        out = cmd_finalize(args)
    else:
        raise ValueError(args.cmd)
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
