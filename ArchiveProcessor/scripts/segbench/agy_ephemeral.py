"""Helpers to keep throwaway batch/benchmark `agy` CLI invocations ephemeral.

Antigravity CLI (`agy`) ignores `ANTIGRAVITY_APP_DATA_DIR`, so every uncleaned
headless `-p` call leaves behind a `cli-*.log` file, a conversation `.db`, a
`brain/<id>/` directory, and a row in `conversation_summaries.db`.

This module provides Layer 1 (Source Prevention) for batch/benchmark scripts:
  1. `log_null_flags()` / `extra_flags()` / `with_log_null()` -> injects
     `--log-file /dev/null` unless already specified by the caller.
  2. `extract_conversation_id()` -> extracts `conversation_id` from parsed JSON,
     `--output-format json`, or `--output-format stream-json` output (including
     partial/failed/timed-out/truncated JSON output).
  3. `clean_conversations()` -> runs `agy --log-file /dev/null conversations
     clean --yes <ids...>` in chunks, validating IDs strictly and failing open
     on errors/timeouts so a cleanup glitch never aborts a benchmark run.
  4. `ConversationCleaner` -> thread-safe batcher and context manager that
     amortizes cleanup overhead across parallel worker pools and flushes on
     every `flush_every` IDs plus on `__exit__` (waiting for any detached
     in-flight flushes to finish).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
import re
import subprocess
import threading
from typing import Any, Callable, Iterable, Mapping, Sequence

LOG = logging.getLogger(__name__)

LOG_NULL_FLAGS: tuple[str, str] = ("--log-file", "/dev/null")
_CID_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z", re.ASCII)
_TRUNCATED_CID_RE = re.compile(
    r'"conversation_id"\s*:\s*"([A-Za-z0-9][A-Za-z0-9._-]{7,127})"',
    re.ASCII,
)
_NOT_FOUND_RE = re.compile(r'conversation\s+"([^"]+)"\s+not\s+found', re.IGNORECASE)
_MAX_WALK_DEPTH = 16
_MAX_WALK_NODES = 2048


def _has_log_file_flag(cmd: Sequence[str] | None) -> bool:
    if not cmd:
        return False
    for arg in cmd:
        s = str(arg)
        if s == "--log-file" or s.startswith("--log-file="):
            return True
    return False


def log_null_flags() -> list[str]:
    """Return the `--log-file /dev/null` CLI flags to suppress `cli-*.log` churn."""
    return list(LOG_NULL_FLAGS)


def extra_flags(cmd: Sequence[str] | None = None) -> list[str]:
    """Return ephemeral CLI flags not already present in `cmd`."""
    if _has_log_file_flag(cmd):
        return []
    return list(LOG_NULL_FLAGS)


def with_log_null(cmd: Sequence[str | Path]) -> list[str]:
    """Return `cmd` with `--log-file /dev/null` inserted right after the binary, unless already overridden."""
    items = [str(x) for x in cmd]
    if not items or _has_log_file_flag(items):
        return items
    return [items[0], *LOG_NULL_FLAGS, *items[1:]]


def is_valid_conversation_id(value: Any) -> bool:
    """Return True iff `value` is a strict ASCII conversation ID safe for CLI argv."""
    return isinstance(value, str) and bool(_CID_RE.fullmatch(value))


def _clean_cid(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cid = value.strip()
    if not _CID_RE.fullmatch(cid):
        return None
    return cid


def _extract_from_object(root: Any) -> str | None:
    """Bounded iterative walk over parsed JSON containers to find `conversation_id`."""
    stack: list[tuple[Any, int]] = [(root, 0)]
    visited = 0
    while stack and visited < _MAX_WALK_NODES:
        node, depth = stack.pop()
        visited += 1
        if isinstance(node, Mapping):
            cid = _clean_cid(node.get("conversation_id"))
            if cid:
                return cid
            if depth < _MAX_WALK_DEPTH:
                # Push in reverse priority order so init -> result -> data are popped first.
                for key in ("data", "result", "init"):
                    nested = node.get(key)
                    if isinstance(nested, (Mapping, list, tuple)):
                        stack.append((nested, depth + 1))
        elif isinstance(node, (list, tuple)) and depth < _MAX_WALK_DEPTH:
            for item in reversed(node):
                if isinstance(item, (Mapping, list, tuple)):
                    stack.append((item, depth + 1))
    return None


def extract_conversation_id(text_or_obj: Any) -> str | None:
    """Extract `conversation_id` from a dict, list of events, or json/stream-json stdout.

    Safe on empty, malformed, binary, deeply nested, or truncated output; never raises.
    """
    if text_or_obj is None:
        return None
    if isinstance(text_or_obj, (Mapping, list, tuple)):
        return _extract_from_object(text_or_obj)
    if isinstance(text_or_obj, (bytes, bytearray)):
        text = bytes(text_or_obj).decode("utf-8", errors="replace")
    elif isinstance(text_or_obj, str):
        text = text_or_obj
    else:
        return None

    stripped = text.strip()
    if not stripped:
        return None

    # Fast path: single JSON object (`--output-format json`).
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            parsed = json.loads(stripped)
            cid = _extract_from_object(parsed)
            if cid:
                return cid
        except (ValueError, RecursionError):
            pass

    # Line-by-line scan (`--output-format stream-json`, noisy stdout, or partial/timed-out output).
    for line in stripped.splitlines():
        candidate = line.strip()
        if not candidate or not candidate.startswith("{"):
            continue
        try:
            parsed = json.loads(candidate)
        except (ValueError, RecursionError):
            continue
        cid = _extract_from_object(parsed)
        if cid:
            return cid

    # Conservative regex fallback for truncated JSON stdout (e.g. timeout mid-JSON object).
    match = _TRUNCATED_CID_RE.search(stripped)
    if match:
        return _clean_cid(match.group(1))
    return None


def extract_timeout_stdout(exc: subprocess.TimeoutExpired) -> str:
    """Safely extract any partial stdout captured on `subprocess.TimeoutExpired`."""
    raw = getattr(exc, "stdout", None)
    if raw is None:
        raw = getattr(exc, "output", None)
    if raw is None:
        return ""
    if isinstance(raw, (bytes, bytearray)):
        return bytes(raw).decode("utf-8", errors="replace")
    return str(raw)


def _normalize_ids(ids: Iterable[str | None]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in ids:
        cid = _clean_cid(raw)
        if cid and cid not in seen:
            seen.add(cid)
            out.append(cid)
    return out


def clean_conversations(
    ids: Iterable[str | None],
    agy_bin: str | Path = "agy",
    chunk_size: int = 50,
    timeout: float = 60,
    *,
    env: Mapping[str, str] | None = None,
    runner: Callable[..., Any] | None = None,
) -> int:
    """Delete throwaway `agy` conversations in chunks using `agy conversations clean --yes`.

    Validates all IDs strictly before chunking and fails open: warnings are logged
    on error/timeout and exceptions never propagate.
    Returns the number of IDs in chunks that cleaned successfully.
    """
    valid = _normalize_ids(ids)
    if not valid:
        return 0

    step = max(1, int(chunk_size))
    run_fn = runner or subprocess.run
    bin_str = str(agy_bin)
    run_env = dict(env) if env is not None else None
    cleaned = 0

    for offset in range(0, len(valid), step):
        remaining = valid[offset : offset + step]
        # Bounded retries only when agy reports a specific ID in the chunk was already missing.
        max_attempts = len(remaining) + 1
        for _ in range(max_attempts):
            if not remaining:
                break
            cmd = [bin_str, *LOG_NULL_FLAGS, "conversations", "clean", "--yes", *remaining]
            try:
                proc = run_fn(
                    cmd,
                    env=run_env,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                LOG.warning(
                    "agy_ephemeral: timed out after %ss cleaning %d conversation(s)",
                    timeout,
                    len(remaining),
                )
                break
            except Exception as exc:  # noqa: BLE001 - fail-open cleanup must never abort benchmarks
                LOG.warning(
                    "agy_ephemeral: failed to clean %d conversation(s) via %s: %s",
                    len(remaining),
                    bin_str,
                    exc,
                )
                break

            rc = getattr(proc, "returncode", 1)
            if rc == 0:
                cleaned += len(remaining)
                break

            detail = ((getattr(proc, "stderr", None) or "") + "\n" + (getattr(proc, "stdout", None) or "")).strip()
            match = _NOT_FOUND_RE.search(detail)
            if match and len(remaining) > 1 and match.group(1) in remaining:
                missing_id = match.group(1)
                LOG.warning("agy_ephemeral: skipping missing conversation %s during batch clean", missing_id)
                remaining = [cid for cid in remaining if cid != missing_id]
                continue

            LOG.warning(
                "agy_ephemeral: `conversations clean` exited %s for %d conversation(s): %s",
                rc,
                len(remaining),
                detail[-200:],
            )
            break

    return cleaned


class ConversationCleaner:
    """Thread-safe batcher and context manager for ephemeral `agy` conversations."""

    def __init__(
        self,
        agy_bin: str | Path = "agy",
        *,
        flush_every: int = 25,
        chunk_size: int = 50,
        timeout: float = 60,
        env: Mapping[str, str] | None = None,
        enabled: bool = True,
        runner: Callable[..., Any] | None = None,
    ) -> None:
        self.agy_bin = str(agy_bin)
        self.flush_every = max(1, int(flush_every))
        self.chunk_size = max(1, int(chunk_size))
        self.timeout = timeout
        self.env = dict(env) if env is not None else None
        self.enabled = bool(enabled)
        self._runner = runner

        self._pending_lock = threading.Lock()
        self._state_cond = threading.Condition(self._pending_lock)
        self._clean_lock = threading.Lock()
        self._pending: list[str] = []
        self._pending_set: set[str] = set()
        self._in_flight = 0
        self._cleaned_count = 0

    @property
    def pending_count(self) -> int:
        with self._state_cond:
            return len(self._pending)

    @property
    def cleaned_count(self) -> int:
        with self._clean_lock:
            return self._cleaned_count

    def _run_clean(self, batch: list[str]) -> int:
        if not batch or not self.enabled:
            return 0
        with self._clean_lock:
            n = clean_conversations(
                batch,
                agy_bin=self.agy_bin,
                chunk_size=self.chunk_size,
                timeout=self.timeout,
                env=self.env,
                runner=self._runner,
            )
            self._cleaned_count += n
            return n

    def add(self, conversation_id: str | None) -> bool:
        """Queue a `conversation_id` for cleanup, flushing automatically at `flush_every`."""
        if not self.enabled:
            return False
        cid = _clean_cid(conversation_id)
        if not cid:
            return False
        batch_to_flush: list[str] | None = None
        with self._state_cond:
            if cid in self._pending_set:
                return False
            self._pending.append(cid)
            self._pending_set.add(cid)
            if len(self._pending) >= self.flush_every:
                batch_to_flush = self._pending
                self._pending = []
                self._pending_set = set()
                self._in_flight += 1
        if batch_to_flush:
            try:
                self._run_clean(batch_to_flush)
            finally:
                with self._state_cond:
                    self._in_flight -= 1
                    if self._in_flight == 0:
                        self._state_cond.notify_all()
        return True

    def add_from_output(self, text_or_obj: Any) -> str | None:
        """Extract `conversation_id` from output and queue it for cleanup if found."""
        cid = extract_conversation_id(text_or_obj)
        if cid:
            self.add(cid)
        return cid

    def flush(self) -> int:
        """Drain all queued IDs and wait until every in-flight cleanup has finished. Always fail-open."""
        total = 0
        while True:
            with self._state_cond:
                if self._pending:
                    batch = self._pending
                    self._pending = []
                    self._pending_set = set()
                    self._in_flight += 1
                elif self._in_flight > 0:
                    self._state_cond.wait()
                    continue
                else:
                    return total
            try:
                total += self._run_clean(batch)
            finally:
                with self._state_cond:
                    self._in_flight -= 1
                    if self._in_flight == 0:
                        self._state_cond.notify_all()

    def __enter__(self) -> ConversationCleaner:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        self.flush()
        return False


def record_or_clean(
    text_or_obj: Any,
    *,
    cleaner: ConversationCleaner | None = None,
    agy_bin: str | Path = "agy",
    env: Mapping[str, str] | None = None,
    timeout: float = 60,
) -> str | None:
    """Extract `conversation_id` from `agy` output and queue it on `cleaner` (or clean immediately).

    Always fails open so calling from a `finally:` block can never mask a caller exception.
    """
    try:
        cid = extract_conversation_id(text_or_obj)
        if not cid:
            return None
        if cleaner is not None:
            cleaner.add(cid)
        else:
            clean_conversations([cid], agy_bin=agy_bin, timeout=timeout, env=env)
        return cid
    except Exception as exc:  # noqa: BLE001 - cleanup must never mask caller exceptions
        LOG.warning("agy_ephemeral: record_or_clean failed open: %s", exc)
        return None
