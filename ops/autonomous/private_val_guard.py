#!/usr/bin/env python3
"""Fail-closed denylist guard for the out-of-repo private validation set.

W52.bench-index-private-val-guard (I08 of execution-plans/archiveocr-index-v1-plan.md).

The private validation set (opaque IDs PV-01..PV-12) lives exclusively outside git at:
  ~/Models/archive-suite/bench-corpus/private-val-v1/

Denylist schema (`<private-dir>/denylist.json`):
  {
    "schema_version": 1,
    "titles": ["..."],
    "urls": ["..."],
    "shelfmarks": ["..."],
    "page_ids": ["..."],
    "hashes": ["..."]
  }

Rules:
  - If `<private-dir>` does not exist (and is not a broken symlink), the denylist check
    passes with status "absent" (before I09 creates the private folder). Static path
    blocking for `private-val-v1` path segments still applies unconditionally.
  - If `<private-dir>` exists (or is a symlink) without a readable, valid `denylist.json`,
    or if `<private-dir>` contains other files while `denylist.json` has zero entries,
    the guard FAILS CLOSED (blocks with a redacted diagnostic).
  - Diagnostics are ALWAYS redacted: they report only the surface, category names, and
    match counts — NEVER the matched denylist entry, text snippet, or matching path.

Modes:
  private_val_guard.py --pre-commit [--private-dir DIR]
      Check staged git paths (ACMRT) and staged blob contents against the denylist.
      Respects git's own environment (GIT_INDEX_FILE, etc.) for partial / -a commits
      and checks unconditionally (no merge/rebase/revert exemption).
  private_val_guard.py --commit-msg FILE [--private-dir DIR]
      Check commit message text (ignoring `#` comment lines).
  private_val_guard.py --check-text [--surface NAME] [--private-dir DIR]
      Check text read from stdin.
  private_val_guard.py --check-paths PATH... [--private-dir DIR]
      Check one or more file paths.
  private_val_guard.py --status [--private-dir DIR]
      Print whether the private dir and denylist exist and entry counts per category
      (never prints any entry value).

Exit codes:
  0 = clean / allowed
  1 = blocked (match found, or fail-closed error such as missing/invalid denylist)
  2 = bad CLI arguments
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

DEFAULT_PRIVATE_DIR = Path.home() / "Models" / "archive-suite" / "bench-corpus" / "private-val-v1"
DENYLIST_FILENAME = "denylist.json"
PRIVATE_PATH_SEGMENT = "private-val-v1"
CATEGORIES: Tuple[str, ...] = ("titles", "urls", "shelfmarks", "page_ids", "hashes")
MIN_HASH_PREFIX_LEN = 12
MIN_HASH_FOR_PREFIX = 16
MIN_SHELFMARK_ALNUM_LEN = 4
MIN_URL_CORE_LEN = 6
HEX_RE = re.compile(r"^[0-9a-f]+$")
WS_RE = re.compile(r"\s+")
NON_ALNUM_RE = re.compile(r"[^0-9a-z]+")
URL_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)
URL_WWW_RE = re.compile(r"^www\.", re.I)


class GuardError(RuntimeError):
    """Raised when the guard blocks an operation (redacted message only)."""


def _norm_ws(text: str) -> str:
    return WS_RE.sub(" ", text.lower()).strip()


def _norm_url(raw: str) -> str:
    val = raw.strip().lower()
    val = URL_SCHEME_RE.sub("", val)
    val = URL_WWW_RE.sub("", val)
    return val.rstrip("/")


def _norm_alnum(raw: str) -> str:
    return NON_ALNUM_RE.sub("", raw.lower())


def _compile_denylist(raw: Dict[str, object]) -> Dict[str, List[Tuple[str, ...]]]:
    """Build normalized match-pattern groups per category (one tuple per denylist entry)."""
    compiled: Dict[str, List[Tuple[str, ...]]] = {}
    for cat in CATEGORIES:
        entries = raw[cat]
        assert isinstance(entries, list)
        groups: List[Tuple[str, ...]] = []
        seen_groups = set()
        for item in entries:
            stripped = item.strip()
            if not stripped:
                continue
            low = stripped.lower()
            ws = _norm_ws(stripped)
            variants: List[str] = []

            def _add_var(pat: str) -> None:
                if pat and pat not in variants:
                    variants.append(pat)

            if cat == "titles":
                _add_var(ws)
            elif cat == "urls":
                _add_var(low)
                core = _norm_url(stripped)
                if len(core) >= MIN_URL_CORE_LEN:
                    _add_var(core)
            elif cat == "shelfmarks":
                _add_var(ws)
                alnum = _norm_alnum(stripped)
                if len(alnum) >= MIN_SHELFMARK_ALNUM_LEN:
                    _add_var(alnum)
            elif cat == "page_ids":
                _add_var(low)
            elif cat == "hashes":
                _add_var(low)
                if len(low) >= MIN_HASH_FOR_PREFIX and HEX_RE.fullmatch(low):
                    _add_var(low[:MIN_HASH_PREFIX_LEN])
            group = tuple(variants)
            if group and group not in seen_groups:
                seen_groups.add(group)
                groups.append(group)
        compiled[cat] = groups
    return compiled


def load_denylist(private_dir: Optional[Path] = None) -> Tuple[str, Dict[str, List[Tuple[str, ...]]]]:
    """Load and validate the denylist.

    Returns ("absent", empty_map) when private_dir does not exist (and is not a symlink).
    Returns ("loaded", compiled_patterns) when valid.
    Raises GuardError (fail-closed) in all other cases.
    """
    pdir = Path(private_dir) if private_dir is not None else DEFAULT_PRIVATE_DIR
    pdir = pdir.expanduser()

    is_link = pdir.is_symlink()
    exists = pdir.exists()
    if not is_link and not exists:
        return "absent", {cat: [] for cat in CATEGORIES}

    if is_link and not exists:
        raise GuardError(
            "private-val-guard: BLOCKED — private validation directory is a dangling symlink "
            "(fail-closed; path redacted)"
        )
    if not pdir.is_dir():
        raise GuardError(
            "private-val-guard: BLOCKED — private validation path exists but is not a directory "
            "(fail-closed)"
        )

    deny_path = pdir / DENYLIST_FILENAME
    if not deny_path.exists():
        raise GuardError(
            "private-val-guard: BLOCKED — private validation folder exists without "
            f"{DENYLIST_FILENAME} (fail-closed; populate denylist before committing or editing plan)"
        )
    if not deny_path.is_file():
        raise GuardError(
            f"private-val-guard: BLOCKED — {DENYLIST_FILENAME} is not a regular file (fail-closed)"
        )

    try:
        raw_text = deny_path.read_text(encoding="utf-8")
    except OSError:
        raise GuardError(
            f"private-val-guard: BLOCKED — {DENYLIST_FILENAME} is unreadable (fail-closed)"
        )

    try:
        data = json.loads(raw_text)
    except (json.JSONDecodeError, ValueError):
        raise GuardError(
            f"private-val-guard: BLOCKED — {DENYLIST_FILENAME} is not valid JSON (fail-closed)"
        )

    if not isinstance(data, dict):
        raise GuardError(
            f"private-val-guard: BLOCKED — {DENYLIST_FILENAME} root must be a JSON object (fail-closed)"
        )

    if "schema_version" in data and data["schema_version"] != 1:
        raise GuardError(
            f"private-val-guard: BLOCKED — unsupported {DENYLIST_FILENAME} schema_version (fail-closed)"
        )

    total_entries = 0
    for cat in CATEGORIES:
        if cat not in data:
            raise GuardError(
                f"private-val-guard: BLOCKED — {DENYLIST_FILENAME} missing required key '{cat}' (fail-closed)"
            )
        val = data[cat]
        if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
            raise GuardError(
                f"private-val-guard: BLOCKED — {DENYLIST_FILENAME} key '{cat}' must be a list of strings (fail-closed)"
            )
        total_entries += sum(1 for x in val if x.strip())

    # Fail closed if the private folder already holds other files while denylist is empty.
    if total_entries == 0:
        try:
            other_items = [p for p in pdir.iterdir() if p.name != DENYLIST_FILENAME]
        except OSError:
            raise GuardError(
                "private-val-guard: BLOCKED — could not inspect private validation folder (fail-closed)"
            )
        if other_items:
            raise GuardError(
                f"private-val-guard: BLOCKED — private validation folder contains files but "
                f"{DENYLIST_FILENAME} has 0 entries (fail-closed)"
            )

    return "loaded", _compile_denylist(data)


def match_text(text: str, compiled: Dict[str, List[Tuple[str, ...]]]) -> Dict[str, int]:
    """Return {category: matched_entry_count} for text. Never returns matched values."""
    if not text:
        return {}
    low = text.lower()
    ws = _norm_ws(text)
    alnum = _norm_alnum(text)
    hits: Dict[str, int] = {}
    for cat in CATEGORIES:
        groups = compiled.get(cat)
        if not groups:
            continue
        count = 0
        if cat == "titles":
            count = sum(1 for group in groups if any(pat in ws for pat in group))
        elif cat == "urls":
            count = sum(1 for group in groups if any(pat in low for pat in group))
        elif cat == "shelfmarks":
            count = sum(
                1 for group in groups
                if any(
                    pat in ws or (len(pat) >= MIN_SHELFMARK_ALNUM_LEN and pat.isalnum() and pat in alnum)
                    for pat in group
                )
            )
        elif cat == "page_ids":
            count = sum(1 for group in groups if any(pat in low for pat in group))
        elif cat == "hashes":
            count = sum(1 for group in groups if any(pat in low for pat in group))
        if count:
            hits[cat] = count
    return hits


def _has_private_path_segment(path_str: str) -> bool:
    norm = path_str.replace("\\", "/").lower()
    parts = [p for p in norm.split("/") if p]
    return PRIVATE_PATH_SEGMENT in parts


def _format_hits(hits: Dict[str, int]) -> str:
    return ", ".join(f"{cat}={hits[cat]}" for cat in sorted(hits))


def _format_blocked(surface: str, hits: Dict[str, int], extra: str = "") -> str:
    suffix = f"; {extra}" if extra else ""
    return (
        f"private-val-guard: BLOCKED ({surface}) — "
        f"matched denylist categories: {_format_hits(hits)} (values redacted{suffix})"
    )


def _merge_hits(total: Dict[str, int], new: Dict[str, int]) -> None:
    for cat, count in new.items():
        total[cat] = total.get(cat, 0) + count


def check_text(
    text: str,
    *,
    surface: str = "text",
    private_dir: Optional[Path] = None,
    compiled: Optional[Dict[str, List[Tuple[str, ...]]]] = None,
) -> None:
    """Check text against the denylist; raise GuardError with redacted message on match or failure."""
    if compiled is None:
        _, compiled = load_denylist(private_dir)
    hits = match_text(text, compiled)
    if hits:
        raise GuardError(_format_blocked(surface, hits))


def check_paths(
    paths: Iterable[str],
    *,
    private_dir: Optional[Path] = None,
    compiled: Optional[Dict[str, List[Tuple[str, ...]]]] = None,
) -> None:
    """Check file paths against static private-val-v1 segment rule and denylist."""
    if compiled is None:
        _, compiled = load_denylist(private_dir)
    total: Dict[str, int] = {}
    matched_count = 0
    for raw_path in paths:
        norm_path = raw_path.replace("\\", "/")
        phits: Dict[str, int] = {}
        if _has_private_path_segment(norm_path):
            phits["private_path"] = 1
        _merge_hits(phits, match_text(norm_path, compiled))
        if phits:
            matched_count += 1
            _merge_hits(total, phits)
    if total:
        raise GuardError(
            _format_blocked("staged path", total, extra=f"{matched_count} path(s) redacted")
        )


def _amending() -> bool:
    try:
        args = subprocess.run(
            ["ps", "-o", "args=", "-p", str(os.getppid())],
            capture_output=True, text=True, check=False,
        ).stdout
    except OSError:
        return False
    return "--amend" in args.split()


def _staged_entries(cwd: Optional[Path] = None, env: Optional[Dict[str, str]] = None) -> List[str]:
    run_env = dict(os.environ) if env is None else env

    def _g(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["/usr/bin/git", *args],
            cwd=cwd, env=run_env, capture_output=True, text=True, check=False,
        )

    base = "HEAD^" if _amending() else "HEAD"
    if _g("rev-parse", "--verify", "-q", base).returncode != 0:
        empty = _g("hash-object", "-t", "tree", "/dev/null")
        if empty.returncode != 0:
            raise GuardError("private-val-guard: BLOCKED — cannot determine git diff base (fail-closed)")
        base = empty.stdout.strip()

    res = _g("diff", "--cached", "--no-renames", "--diff-filter=ACMRT", "--name-only", "-z", base)
    if res.returncode != 0:
        raise GuardError("private-val-guard: BLOCKED — cannot list staged git files (fail-closed)")
    return [p for p in res.stdout.split("\0") if p]


def check_staged(
    *,
    cwd: Optional[Path] = None,
    env: Optional[Dict[str, str]] = None,
    private_dir: Optional[Path] = None,
) -> None:
    """Check staged git paths and blob contents (handles partial commits & --amend)."""
    _, compiled = load_denylist(private_dir)
    run_env = dict(os.environ) if env is None else env
    paths = _staged_entries(cwd=cwd, env=run_env)
    if not paths:
        return

    # 1. Check all staged paths (redacting any matching path).
    check_paths(paths, compiled=compiled)

    # 2. Check staged blob contents (skip reading if denylist has zero patterns).
    if not any(compiled.get(cat) for cat in CATEGORIES):
        return

    content_hits: Dict[str, int] = {}
    flagged_files = 0
    for path in paths:
        blob_res = subprocess.run(
            ["/usr/bin/git", "show", f":{path}"],
            cwd=cwd, env=run_env, capture_output=True, check=False,
        )
        if blob_res.returncode != 0:
            raise GuardError(
                "private-val-guard: BLOCKED — failed to read staged blob (fail-closed)"
            )
        text = blob_res.stdout.decode("utf-8", errors="replace")
        fhits = match_text(text, compiled)
        if fhits:
            flagged_files += 1
            _merge_hits(content_hits, fhits)

    if content_hits:
        raise GuardError(
            _format_blocked("staged content", content_hits, extra=f"{flagged_files} file(s) flagged")
        )


def check_commit_msg_file(msg_path: Path, *, private_dir: Optional[Path] = None) -> None:
    """Check a git commit message file, stripping `#` comment lines."""
    _, compiled = load_denylist(private_dir)
    try:
        raw = Path(msg_path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise GuardError("private-val-guard: BLOCKED — cannot read commit message file (fail-closed)")
    visible = "\n".join(line for line in raw.splitlines() if not line.startswith("#"))
    check_text(visible, surface="commit message", compiled=compiled)


def status_report(private_dir: Optional[Path] = None) -> str:
    """Return non-sensitive status string with counts only (never any entry value)."""
    pdir = Path(private_dir) if private_dir is not None else DEFAULT_PRIVATE_DIR
    status, compiled = load_denylist(pdir)
    if status == "absent":
        return "private-val-guard: private folder absent (static path guard active)"
    counts = ", ".join(f"{cat}={len(compiled[cat])}" for cat in CATEGORIES)
    return f"private-val-guard: denylist loaded ({counts})"


def _parse_private_dir(args: Sequence[str]) -> Tuple[Optional[Path], List[str]]:
    private_dir: Optional[Path] = None
    rest: List[str] = []
    i = 0
    while i < len(args):
        if args[i] == "--private-dir":
            if i + 1 >= len(args):
                raise ValueError("--private-dir requires a path")
            private_dir = Path(args[i + 1])
            i += 2
        else:
            rest.append(args[i])
            i += 1
    return private_dir, rest


def main(argv: Sequence[str]) -> int:
    try:
        private_dir, rest = _parse_private_dir(argv)
    except ValueError as exc:
        print(f"private-val-guard: {exc}", file=sys.stderr)
        return 2

    if not rest:
        sys.stderr.write(__doc__ or "")
        return 2

    mode = rest[0]
    try:
        if mode == "--pre-commit" and len(rest) == 1:
            check_staged(private_dir=private_dir)
            return 0
        if mode == "--commit-msg" and len(rest) == 2:
            check_commit_msg_file(Path(rest[1]), private_dir=private_dir)
            return 0
        if mode == "--check-text":
            surface = "text"
            if len(rest) == 3 and rest[1] == "--surface":
                surface = rest[2]
            elif len(rest) != 1:
                print("private-val-guard: invalid --check-text args", file=sys.stderr)
                return 2
            check_text(sys.stdin.read(), surface=surface, private_dir=private_dir)
            return 0
        if mode == "--check-paths" and len(rest) >= 2:
            check_paths(rest[1:], private_dir=private_dir)
            return 0
        if mode == "--status" and len(rest) == 1:
            print(status_report(private_dir=private_dir))
            return 0
    except GuardError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"private-val-guard: unknown arguments: {' '.join(rest)}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
