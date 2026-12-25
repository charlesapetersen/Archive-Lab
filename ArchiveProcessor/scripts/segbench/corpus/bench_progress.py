#!/usr/bin/env python3
"""Live coverage, scoring, rollover, and audit tracker for ArchiveOCRBench.

Reads:
  - ArchiveOCRBench/data/bench_coverage_plan.json
  - ArchiveProcessor/segbench-results/bench-corpus/manifest.jsonl
  - ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl
  - ArchiveProcessor/segbench-results/bench-corpus/ext-*.json

CLI flags:
  --summary                    Print concise scorecard across Tier 1/2/3.
  --language <id-or-name>      Show full per-language fill plan and live scores.
  --next tier1|tier2|tier3|tier4|auto
                               Pick the open gap with the fewest tries; ties go 1.a -> 1.b -> 2, spilling over to 4.
                               `auto` previews the dynamic 70/5/5/20 effort controller without writing a lease.
  --claim WORKER_TAG           Claim the next gap via the dynamic effort controller and write a lease.
  --release-lease WORKER_TAG   Release any active gap lease held by WORKER_TAG.
  --effort-status              Show effective tier weights, rolling wall-clock effort, deficits, and leases.
  --record-try GAP --reason R --reopen C
                               Log one failed search for a gap (a slot id, tier2:<language id>, tier3:<region>, or tier4:<track>).
  --substitute-gap OLD_SLOT_ID Replace a tried-out Tier 1 slot 1-for-1 with a new in-language slot.
  --next-cloud-eow claude|codex
                               Prioritize unscored strata for EOW sweep
                               (weak-Gemini strata first, then Tier 1 gaps).
  --finds                      List open off-list finds, those blocked by an owner rule included.
  --record-find JSON           Record a good find that fits no open gap (fields: FIND_FIELDS, FIND_TESTS).
  --close-find ID --status frozen --stratum S | --status rejected --reason R
                               Close a find once it is frozen or has failed a check.
  --audit                      Check plan vs. live manifests for drift; exit 1 on errors.
  --json                       Emit structured JSON for hooks.py / ArchiveOCRBench.

A slot or Tier 2 language may carry `tries: [{date, reason, reopen}, ...]`, one per session that searched
for it and found no usable source. Every gap gets one try before any gets a second, so the easy ones fill
first. At `policy.max_tries` a gap is no longer offered and is listed for retirement; it still counts as open.
A gap may carry `known_source: {date, url, evidence}`: it is then offered as if untried, before the other
gaps of the same subtier. It never moves a 1.b slot ahead of an untried 1.a slot.
`retired_gaps` records gaps replaced by others: {id, title, date, reason, tries, replaced_by}.
A slot or Tier 2 language may carry `handed_off: ["<click-through lead id>", ...]` when a likely source
needs a person. A ready `"downloaded"` lead always holds the gap until frozen. A `"pending"` or `"requested"`
lead (e.g. an ordered scan/ILL or click-through) ONLY holds the gap — suppressing further searches — when
BOTH (a) we are highly confident it will fill the stratum (`pre_vet.confirmed_plates_ge_10` and
`pre_vet.confirmed_original_script` are both true, or `high_confidence_hold: true`) AND (b) the gap has
already been tried via other methods at least `policy.max_tries` (3) times (owner, 2026-12-24). Otherwise the
gap stays open and searchable while the scan is in flight. It is never counted as covered while held.

An off-list find is a good source that fills no open gap. "Good" (owner, 2026-12-24) means a kind of writing
not already covered, not saturated, and wanted if the language had two or three times as many strata; an open
find answers each in FIND_TESTS. It is kept, one JSON line
each, in W52.bench-expand-slices/off-list-finds.jsonl: status open, frozen or rejected. `blocked_by` names an
owner rule that bars freezing it for now; only the owner lifts that. Finds never change the order of gaps.
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import copy
import datetime
import fcntl
import hashlib
import json
import os
import pathlib
import re
import statistics
import sys
import tempfile
import time
import uuid
from typing import Any, Iterator

REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
DEFAULT_PLAN = REPO_ROOT / "ArchiveOCRBench" / "data" / "bench_coverage_plan.json"
DEFAULT_AI_TARGETS = REPO_ROOT / "ArchiveOCRBench" / "data" / "ai_index_targets.json"
DEFAULT_AI_META = REPO_ROOT / "ArchiveOCRBench" / "data" / "strata_index_meta.json"
DEFAULT_BENCH_DIR = REPO_ROOT / "ArchiveProcessor" / "segbench-results" / "bench-corpus"
DEFAULT_CLICKTHROUGHS_DIR = REPO_ROOT / "execution-plans" / "items" / "W52.bench-expand-clickthroughs"
DEFAULT_FINDS = REPO_ROOT / "execution-plans" / "items" / "W52.bench-expand-slices" / "off-list-finds.jsonl"
FIND_FIELDS = ("url", "language", "script", "modality", "period", "what", "scans", "human_text", "unchecked")
FIND_TESTS = ("nearest_covered", "how_it_differs", "saturation_evidence", "why_wanted")
DEFAULT_CLICKTHROUGHS_CACHE = pathlib.Path.home() / "Library" / "Caches" / "ArchiveSuiteRehearsal" / "clickthroughs"
REQUEST_OVERDUE_DAYS = 30

EFFORT_TIERS: tuple[str, ...] = ("tier1", "tier2", "tier3", "tier4")
DEFAULT_EFFORT_SPLIT: dict[str, float] = {"tier1": 0.70, "tier2": 0.05, "tier3": 0.05, "tier4": 0.20}
DEFAULT_TIER4_TRACKS: list[dict[str, str]] = [
    {
        "id": "tables-ledgers",
        "title": "Tables, Ledgers & Financial/Census Registers (Index Cat 3)",
        "lead": (
            "Acquire a >=10p printed or handwritten historical table, accounting ledger, census/tax/parish register, "
            "or tabular schedule with human-verified cell/row truth for ArchiveOCR-Index Cat 3 (<=2 clusters per script family)."
        ),
    },
    {
        "id": "forms-mixed-ephemera",
        "title": "Structured Forms, Receipts, Carbon/Typewritten & Mixed Print+Handwriting (Index Cat 7)",
        "lead": (
            "Acquire a >=10p corpus of pre-printed forms filled in by hand, certificates, receipts, dossiers, "
            "telegrams, carbon copies, stencil mimeographs, or mixed print+handwriting archival ephemera for ArchiveOCR-Index Cat 7."
        ),
    },
    {
        "id": "degraded-microfilm",
        "title": "Degraded, Microfilm, Stencil & Low-Contrast Sources (Index Cat 2)",
        "lead": (
            "Acquire a >=10p genuinely degraded, microfilm/microfiche, bleed-through, faded-ink, stained, "
            "or photocopy/mimeograph archival corpus with diplomatic human text for ArchiveOCR-Index Cat 2."
        ),
    },
    {
        "id": "complex-layout-marginalia",
        "title": "Complex Layouts, Marginalia, Scholia, Multi-Column & Vertical Scripts (Index Cat 7 / Cat 1)",
        "lead": (
            "Acquire a >=10p marginalia/scholia/interlinear-gloss/commentary/apparatus criticus corpus for ArchiveOCR-Index Cat 7 "
            "(or dense multi-column newspapers/periodicals, bilingual parallel columns, and vertical East Asian layouts)."
        ),
    },
    {
        "id": "t1-t2-handwriting-3x",
        "title": "Tier 1 & Tier 2 Expanded Handwriting (3x depth + Index Cat 4/5)",
        "lead": (
            "Acquire a >=10p handwriting stratum that would belong in Tier 1 or Tier 2 if strata counts were expanded 3x: "
            "new hands, regional scripts, documentary genres, or periods (prioritizing non-Latin Cat 4 shortfalls and off-list finds)."
        ),
    },
    {
        "id": "t1-t2-print-3x",
        "title": "Tier 1 & Tier 2 Expanded Print, Woodblock & Type (3x depth)",
        "lead": (
            "Acquire a >=10p print/woodblock/lithograph/newspaper/typescript stratum that would belong in Tier 1 or Tier 2 "
            "if strata counts were expanded 3x: distinct typography, genres, scripts, or periods not yet covered."
        ),
    },
]
DEFAULT_EFFORT_WINDOW_HOURS = 48.0
DEFAULT_LEASE_TTL_SECONDS = 10800
DEFAULT_MEDIAN_SESSION_SECONDS = 900.0
CLAIM_PRESTART_GRACE_SECONDS = 15.0
UNIFIED_POOL_PREFIX = "W52.bench-expand-acquire-"
LEGACY_BENCH_EXPAND_TIER: dict[str, str] = {
    "W52.bench-expand-depth": "tier1",
    "W52.bench-expand-strata-ancient": "tier2",
    "W52.bench-expand-strata-asia-mena": "tier2",
    "W52.bench-expand-strata-europe-diaspora": "tier2",
    "W52.bench-expand-strata-africa": "tier3",
    "W52.bench-expand-strata-africa-north-sahel": "tier3",
    "W52.bench-expand-strata-americas-oceania": "tier3",
    "W52.bench-expand-strata-oceania-pacific": "tier3",
}
SLOT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def default_state_dir() -> pathlib.Path:
    env = os.environ.get("AGENT_STATE", "").strip()
    return pathlib.Path(env) if env else (pathlib.Path.home() / ".local" / "state" / "archive-autonomous")


def _atomic_write_bytes(path: pathlib.Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _atomic_write_text(path: pathlib.Path, content: str) -> None:
    _atomic_write_bytes(path, content.encode("utf-8"))


@contextlib.contextmanager
def _plan_lock(plan_path: pathlib.Path) -> Iterator[None]:
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = plan_path.parent / f".{plan_path.name}.lock"
    with lock_path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _authoritative_paths(
    plan_path: pathlib.Path,
    bench_dir: pathlib.Path,
    clickthroughs_dir: pathlib.Path,
    *,
    explicit_plan: bool = False,
    explicit_bench: bool = False,
    explicit_clickthroughs: bool = False,
) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    """Resolve authoritative main-repo plan/bench/clickthroughs paths from AGENT_REPO when not explicitly overridden."""
    env_repo = os.environ.get("AGENT_REPO", "").strip()
    if not env_repo:
        return plan_path, bench_dir, clickthroughs_dir
    repo = pathlib.Path(env_repo)
    auth_plan = repo / "ArchiveOCRBench" / "data" / "bench_coverage_plan.json"
    if not repo.is_dir() or not auth_plan.is_file():
        return plan_path, bench_dir, clickthroughs_dir
    return (
        plan_path if explicit_plan else auth_plan,
        bench_dir if explicit_bench else (repo / "ArchiveProcessor" / "segbench-results" / "bench-corpus"),
        clickthroughs_dir if explicit_clickthroughs else (repo / "execution-plans" / "items" / "W52.bench-expand-clickthroughs"),
    )


def _append_jsonl_safely(path: pathlib.Path, row: dict[str, Any]) -> None:
    """Append one JSONL record with leading-newline recovery and fsync."""
    path.parent.mkdir(parents=True, exist_ok=True)
    line_bytes = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
    fd = os.open(str(path), os.O_RDWR | os.O_CREAT, 0o644)
    try:
        size = os.lseek(fd, 0, os.SEEK_END)
        need_leading_nl = False
        if size > 0:
            os.lseek(fd, size - 1, os.SEEK_SET)
            if os.read(fd, 1) != b"\n":
                need_leading_nl = True
            os.lseek(fd, 0, os.SEEK_END)
        payload = (b"\n" + line_bytes) if need_leading_nl else line_bytes
        view = memoryview(payload)
        written = 0
        while written < len(payload):
            n = os.write(fd, view[written:])
            if n <= 0:
                raise OSError(f"Short write appending to {path}")
            written += n
        os.fsync(fd)
    finally:
        os.close(fd)

# Scripts already covered by Tier 1/2 languages (for Tier 3 "outside T1/T2" metric)
TIER12_CORE_SCRIPTS = {
    "Latn", "Arab", "Aran", "Cyrl", "Cyrs", "Grek", "Hebr", "Hans", "Hant",
    "Hani", "Jpan", "Beng", "Deva", "Guru", "Armn", "Syrc", "Tibt", "Taml",
    "Kore", "Hang", "Geor", "Ethi", "Copt", "Thai", "Telu", "Gujr", "Knda",
    "Mlym", "Orya", "Mymr", "Java", "Sinh", "Laoo", "Khmr", "Thaa", "Mong",
}


def canonical_reader(raw: str) -> str:
    r = (raw or "").lower()
    if "helium" in r:
        return "gemini_helium"
    if "hydrogen" in r:
        return "gemini_hydrogen"
    if "gpt-6.2 sol" in r or ("sol" in r and "gpt" in r):
        return "codex_sol"
    if "claude" in r or "sonnet" in r or "haiku" in r or "opus" in r:
        return "claude"
    if "apple vision" in r:
        return "apple_vision"
    if "paddleocr-vl" in r and "mac" in r:
        return "paddle_mac"
    if "paddleocr-vl" in r:
        return "paddle_colab"
    if "lightonocr" in r:
        return "lighton"
    if "ovisocr" in r:
        return "ovis"
    if "churro" in r:
        return "churro"
    if "xiaomi" in r:
        return "xiaomi"
    return r.strip() or "unknown"


def load_manifests(bench_dir: pathlib.Path) -> dict[str, dict[str, Any]]:
    strata: dict[str, dict[str, Any]] = {}
    for filename, origin in (("manifest.jsonl", "base"), ("manifest-ext-v1.jsonl", "ext")):
        path = bench_dir / filename
        if not path.exists():
            continue
        by_s: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            st = row.get("stratum")
            if st:
                by_s[st].append(row)
        for st, rows in by_s.items():
            r0 = rows[0]
            strata[st] = {
                "stratum": st,
                "origin": origin,
                "pages": len(rows),
                "language": r0.get("language") or "",
                "script": r0.get("script") or "",
                "kind": r0.get("kind") or "",
                "era": r0.get("era") or "",
                "source": r0.get("source") or "",
            }
    return strata


def load_scores(bench_dir: pathlib.Path) -> dict[str, dict[str, dict[str, Any]]]:
    scores: dict[str, dict[str, dict[str, Any]]] = collections.defaultdict(dict)
    for path in sorted(bench_dir.glob("ext-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        for row in data.get("rows", []):
            if not isinstance(row, dict):
                continue
            if row.get("eligibility") == "recall-diagnostic":
                continue
            st = row.get("stratum")
            nes = row.get("nes")
            if not st or not isinstance(nes, (int, float)):
                continue
            pages = int(row.get("pages") or 0)
            counts = row.get("status_counts") or {}
            answered = counts.get("ok", row.get("with_text"))
            if pages > 0 and isinstance(answered, (int, float)) and (answered / pages) < 0.90:
                continue
            reader = canonical_reader(str(row.get("reader", "")))
            prev = scores[st].get(reader)
            if prev is None or pages >= prev["pages"]:
                scores[st][reader] = {
                    "nes": round(float(nes), 4),
                    "pages": pages,
                    "file": path.name,
                }
    return dict(scores)


def best_gemini_score(st_scores: dict[str, dict[str, Any]]) -> float | None:
    if "gemini_helium" in st_scores:
        return st_scores["gemini_helium"]["nes"]
    if "gemini_hydrogen" in st_scores:
        return st_scores["gemini_hydrogen"]["nes"]
    return None


def local_reader_count(st_scores: dict[str, dict[str, Any]]) -> int:
    cloud = {"gemini_helium", "gemini_hydrogen", "codex_sol", "claude"}
    return sum(1 for k in st_scores if k not in cloud)


def load_lead(clickthroughs_dir: pathlib.Path, lead_id: str) -> dict[str, Any] | None:
    try:
        doc = json.loads((clickthroughs_dir / f"{lead_id}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return doc if isinstance(doc, dict) else None


def lead_in_hand(lead: dict[str, Any] | None) -> str | None:
    """The lead's status while a person still has it, or its download is ready to freeze; otherwise None."""
    status = str((lead or {}).get("status") or "").strip().lower()
    if status in ("pending", "requested"):
        return status
    triage = (lead or {}).get("triage")
    bucket = str((triage if isinstance(triage, dict) else {}).get("bucket") or "").strip().lower()
    if status == "downloaded" and bucket not in ("drop", "needs_pair", "already_frozen"):
        return status
    return None


def lead_high_confidence(lead: dict[str, Any] | None) -> bool:
    """True when pre_vet confirms >=10 plates and original-script transcription (or explicit high_confidence_hold)."""
    if not isinstance(lead, dict):
        return False
    if lead.get("high_confidence_hold") is True:
        return True
    pv = lead.get("pre_vet")
    if not isinstance(pv, dict):
        return False
    return pv.get("confirmed_plates_ge_10") is True and pv.get("confirmed_original_script") is True


def current_hold(
    entry: dict[str, Any],
    clickthroughs_dir: pathlib.Path,
    *,
    min_tries: int = 3,
) -> dict[str, str]:
    """Lead id -> status for each handed-off lead that actively holds this gap; empty means the gap is searchable.

    Owner rule (2026-12-24):
      - A ready 'downloaded' lead (on disk waiting to freeze) always holds the gap.
      - A 'pending' or 'requested' lead (e.g. scan/ILL on order) only holds the gap if BOTH:
          (a) we are highly confident it will fill the stratum (lead_high_confidence), AND
          (b) the gap has already been tried via other methods at least `min_tries` (3) times.
    """
    tries_n = len(tries_of(entry))
    out: dict[str, str] = {}
    for lead_id in entry.get("handed_off") or []:
        doc = load_lead(clickthroughs_dir, lead_id)
        status = lead_in_hand(doc)
        if not status:
            continue
        if status == "downloaded":
            out[lead_id] = status
        elif tries_n >= min_tries and lead_high_confidence(doc):
            out[lead_id] = status
    return out


def tries_of(entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Failed searches. A `set_aside` note from before the try count is one of them."""
    return [*(entry.get("tries") or []), *([entry["set_aside"]] if entry.get("set_aside") else [])]


def build_state(
    plan_path: pathlib.Path = DEFAULT_PLAN,
    bench_dir: pathlib.Path = DEFAULT_BENCH_DIR,
    clickthroughs_dir: pathlib.Path = DEFAULT_CLICKTHROUGHS_DIR,
) -> dict[str, Any]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    live_strata = load_manifests(bench_dir)
    scores = load_scores(bench_dir)
    policy = plan.get("policy", {})
    sat_thr = float(policy.get("saturation_nes_threshold", 0.94))
    hard_thr = float(policy.get("hard_script_nes_threshold", 0.50))
    hold_min_tries = int(policy.get("max_tries", 3))

    # --- Tier 1 ---
    tier1_langs_out = []
    tier1_summary = {"1.a": {"total": 0, "complete": 0, "covered_slots": 0, "total_slots": 0},
                     "1.b": {"total": 0, "complete": 0, "covered_slots": 0, "total_slots": 0}}
    for lang in plan["tier1"]["languages"]:
        tier = lang["tier"]
        slots_out = []
        open_slots = 0
        covered_slots = 0
        for sl in lang["slots"]:
            live_st = [s for s in sl.get("strata", []) if s in live_strata]
            st_details = []
            best_g_values = []
            for s in live_st:
                sc = scores.get(s, {})
                g = best_gemini_score(sc)
                if g is not None:
                    best_g_values.append(g)
                st_details.append({
                    "stratum": s,
                    "origin": live_strata[s]["origin"],
                    "pages": live_strata[s]["pages"],
                    "gemini_nes": g,
                    "codex_sol_nes": sc["codex_sol"]["nes"] if "codex_sol" in sc else None,
                    "claude_nes": sc["claude"]["nes"] if "claude" in sc else None,
                    "local_readers": local_reader_count(sc),
                })
            if live_st:
                status = "covered"
                covered_slots += 1
            else:
                status = "open"
                open_slots += 1
            saturated = bool(best_g_values) and max(best_g_values) >= sat_thr
            hard_flag = bool(best_g_values) and min(best_g_values) < hard_thr
            tries = tries_of(sl) if status == "open" else []
            held = current_hold(sl, clickthroughs_dir, min_tries=hold_min_tries) if status == "open" else {}
            slots_out.append({
                **({"held": held} if held else {}),
                **({"tries": tries} if tries else {}),
                **({"known_source": sl["known_source"]} if status == "open" and sl.get("known_source") else {}),
                **({"fallback_candidates": sl["fallback_candidates"]} if status == "open" and sl.get("fallback_candidates") else {}),
                "slot_id": sl["slot_id"],
                "title": sl["title"],
                "modality": sl["modality"],
                "format_note": sl.get("format_note", ""),
                "script": sl.get("script", ""),
                "period": sl.get("period", ""),
                "status": status,
                "saturated": saturated,
                "hard_flag": hard_flag,
                "strata": st_details,
                "lead": sl.get("lead", ""),
                "notes": sl.get("notes", ""),
            })
        is_complete = open_slots == 0
        tier1_summary[tier]["total"] += 1
        tier1_summary[tier]["complete"] += 1 if is_complete else 0
        tier1_summary[tier]["covered_slots"] += covered_slots
        tier1_summary[tier]["total_slots"] += len(slots_out)
        tier1_langs_out.append({
            "id": lang["id"],
            "name": lang["name"],
            "tier": tier,
            "subgroup": lang.get("subgroup", ""),
            "scripts": lang.get("scripts", []),
            "regions": lang.get("regions", []),
            "headroom_note": lang.get("headroom_note", ""),
            "material_strategy": lang.get("material_strategy", ""),
            "covered_slots": covered_slots,
            "open_slots": open_slots,
            "total_slots": len(slots_out),
            "complete": is_complete,
            "slots": slots_out,
        })

    # --- Tier 2 ---
    t1_lang_map = {l["id"]: l for l in tier1_langs_out}
    top40_out = []
    for entry in plan["tier2"]["top_40_languages"]:
        t1_ref = entry.get("tier1_ref")
        live_st = [s for s in entry.get("strata", []) if s in live_strata]
        covered = bool(live_st) or (t1_ref in t1_lang_map and t1_lang_map[t1_ref]["covered_slots"] > 0)
        held = {} if covered else current_hold(entry, clickthroughs_dir, min_tries=hold_min_tries)
        top40_out.append({
            **entry,
            **({"held": held} if held else {}),
            "live_strata": live_st,
            "covered": covered,
            "covered_via": "tier1" if t1_ref else ("tier2" if live_st else None),
        })
    un_out = []
    for entry in plan["tier2"]["un_national_languages"]:
        live_st = [s for s in entry.get("strata", []) if s in live_strata]
        held = {} if live_st else current_hold(entry, clickthroughs_dir, min_tries=hold_min_tries)
        un_out.append({
            **entry,
            **({"held": held} if held else {}),
            "live_strata": live_st,
            "covered": bool(live_st),
        })

    # --- Tier 3 ---
    t3_live = [x for x in plan["tier3"]["strata"] if x["stratum"] in live_strata]
    t3_langs = sorted({x["language"] for x in t3_live})
    t3_regions = sorted({x["region"] for x in t3_live})
    t3_countries = sorted({x["country"] for x in t3_live})
    t3_scripts = sorted({x["script"] for x in t3_live})
    t3_scripts_outside = sorted(s for s in t3_scripts if s not in TIER12_CORE_SCRIPTS)
    t3_region_tries = {
        r: list(v)
        for r, v in (plan["tier3"].get("region_tries") or {}).items()
        if isinstance(v, list)
    }

    # --- Scoring coverage across all live strata ---
    gemini_scored = sum(1 for st in live_strata if best_gemini_score(scores.get(st, {})) is not None)
    sol_scored = sum(1 for st in live_strata if "codex_sol" in scores.get(st, {}))
    claude_scored = sum(1 for st in live_strata if "claude" in scores.get(st, {}))
    local_scored = sum(1 for st in live_strata if local_reader_count(scores.get(st, {})) > 0)
    ext_total = sum(1 for info in live_strata.values() if info["origin"] == "ext")

    return {
        "schema_version": plan.get("schema_version", 1),
        "policy": policy,
        "totals": {
            "live_strata": len(live_strata),
            "base_strata": len(live_strata) - ext_total,
            "ext_strata": ext_total,
            "gemini_scored": gemini_scored,
            "codex_sol_scored": sol_scored,
            "claude_scored": claude_scored,
            "local_any_scored": local_scored,
        },
        "tier1": {
            "summary": tier1_summary,
            "languages": tier1_langs_out,
        },
        "tier2": {
            "top_40_covered": sum(1 for x in top40_out if x["covered"]),
            "top_40_total": len(top40_out),
            "un_national_covered": sum(1 for x in un_out if x["covered"]),
            "un_national_total": len(un_out),
            "top_40_languages": top40_out,
            "un_national_languages": un_out,
        },
        "tier3": {
            "priority_regions": plan["tier3"].get("priority_regions", []),
            **({"region_tries": t3_region_tries} if t3_region_tries else {}),
            "strata_count": len(t3_live),
            "unique_languages": len(t3_langs),
            "unique_language_names": t3_langs,
            "distinct_regions": len(t3_regions),
            "region_names": t3_regions,
            "distinct_countries": len(t3_countries),
            "country_names": t3_countries,
            "distinct_scripts": len(t3_scripts),
            "script_codes": t3_scripts,
            "distinct_scripts_outside_t1_t2": len(t3_scripts_outside),
            "scripts_outside_t1_t2": t3_scripts_outside,
            "strata": t3_live,
        },
        "tier4": {
            "tracks": list((plan.get("tier4") or {}).get("tracks") or DEFAULT_TIER4_TRACKS),
            "track_tries": {
                k: list(v)
                for k, v in ((plan.get("tier4") or {}).get("track_tries") or {}).items()
                if isinstance(v, list)
            },
        },
        "stratum_assignments": plan.get("stratum_assignments", {}),
        "_live_strata": live_strata,
        "_scores": scores,
    }


def tier_own_gaps(state: dict[str, Any], tier: str) -> list[tuple[int, dict[str, Any]]]:
    """(tries, item) for ONLY that tier's own open unheld gaps; known_source counts as 0 tries."""
    out: list[tuple[dict[str, Any], dict[str, Any]]] = []
    if tier == "tier1":
        for subtier in ("1.a", "1.b"):
            rows = [
                (lang, sl)
                for lang in state["tier1"]["languages"]
                if lang["tier"] == subtier
                for sl in lang["slots"]
                if sl["status"] == "open" and not sl.get("held")
            ]
            rows.sort(key=lambda pair: not pair[1].get("known_source"))
            for lang, sl in rows:
                out.append((sl, {
                    "requested_tier": "tier1",
                    "selected_tier": subtier,
                    "rolled_over": subtier != "1.a",
                    "language_id": lang["id"],
                    "language_name": lang["name"],
                    "slot_id": sl["slot_id"],
                    "title": sl["title"],
                    "modality": sl["modality"],
                    "script": sl["script"],
                    "lead": sl["lead"],
                }))
    elif tier == "tier2":
        top = [e for e in state["tier2"]["top_40_languages"] if not e["covered"] and not e.get("held")]
        un = [u for u in state["tier2"]["un_national_languages"] if not u["covered"] and not u.get("held")]
        un.sort(key=lambda u: (0 if u.get("priority") else 1, u["id"]))
        for e in sorted([*top, *un], key=lambda e: not e.get("known_source")):
            out.append((e, {
                "requested_tier": "tier2",
                "selected_tier": "2",
                "subgroup": "top_40" if "rank" in e else "un_national",
                "rolled_over": False,
                "language_id": e["id"],
                "language_name": e["name"],
                **({"rank": e["rank"]} if "rank" in e else {"polities": e.get("polities", [])}),
                "script": e["script"],
                "region": e["region"],
                "lead": e.get("lead", ""),
            }))
    else:
        return []
    policy = state.get("policy") or {}
    std_floor = int(policy.get("standard_page_floor", 10))
    scarce_floor = int(policy.get("scarce_page_floor", 1))
    scarce_min_tries = int(policy.get("scarce_min_tries", 3))
    for entry, item in out:
        if entry.get("known_source"):
            item["known_source"] = entry["known_source"]
        if entry.get("fallback_candidates"):
            item["fallback_candidates"] = entry["fallback_candidates"]
        n_tries = len(tries_of(entry))
        if entry.get("tries"):
            item["earlier_tries"] = entry["tries"]
        if n_tries >= scarce_min_tries:
            item["page_floor"] = scarce_floor
            item["scarce_fallback_eligible"] = True
            item["page_floor_note"] = (
                f"Exhausted ({n_tries}/{scarce_min_tries} tries): scarce-material fallback active — "
                f"{scarce_floor}–{std_floor - 1} genuine human-transcribed pages may be frozen as a short/specimen stratum "
                f"(excluded from {std_floor}-page ArchiveOCR-Index clusters; upgradeable later if a >={std_floor}p source is found)."
            )
        else:
            item["page_floor"] = std_floor
            item["page_floor_note"] = (
                f"Standard {std_floor}-page floor (try {n_tries + 1}/{scarce_min_tries}): exhaust full search for >={std_floor}p; "
                f"log any clean 1–{std_floor - 1}p find in fallback_candidates without stopping early."
            )
    return [(0 if entry.get("known_source") else len(tries_of(entry)), item) for entry, item in out]


def _tier_supply_stats(state: dict[str, Any], tier: str) -> dict[str, Any]:
    mt = max_tries(state)
    own = tier_own_gaps(state, tier)
    searchable = [(n, item) for n, item in own if n < mt]
    tried_out_count = sum(1 for n, _ in own if n >= mt)
    by_tries_counts = collections.Counter(n for n, _ in searchable)
    by_tries = {str(k): by_tries_counts[k] for k in sorted(by_tries_counts)}
    min_t = min((n for n, _ in searchable), default=None)
    if tier == "tier1":
        held_count = sum(
            1
            for lang in state["tier1"]["languages"]
            for sl in lang["slots"]
            if sl["status"] == "open" and sl.get("held")
        )
    elif tier == "tier2":
        held_count = sum(
            1
            for key in ("top_40_languages", "un_national_languages")
            for e in state["tier2"][key]
            if not e["covered"] and e.get("held")
        )
    else:
        held_count = 0
    return {
        "searchable": len(searchable),
        "by_tries": by_tries,
        "min_tries": min_t,
        "tried_out": tried_out_count,
        "held": held_count,
    }


def compute_effective_weights(state: dict[str, Any]) -> dict[str, Any]:
    """Compute supply-aware effective effort weights across Tier 1/2/3/4 (no retry taper; blocked tiers spill to Tier 4)."""
    policy = state.get("policy") or {}
    raw_split = policy.get("effort_split") or {}
    w1_raw = float(raw_split.get("tier1", DEFAULT_EFFORT_SPLIT["tier1"]))
    w2_raw = float(raw_split.get("tier2", DEFAULT_EFFORT_SPLIT["tier2"]))
    w3_raw = float(raw_split.get("tier3", DEFAULT_EFFORT_SPLIT["tier3"]))
    w4_raw = float(raw_split.get("tier4", DEFAULT_EFFORT_SPLIT["tier4"]))
    total_raw = w1_raw + w2_raw + w3_raw + w4_raw
    if total_raw <= 0:
        w1_base = DEFAULT_EFFORT_SPLIT["tier1"]
        w2_base = DEFAULT_EFFORT_SPLIT["tier2"]
        w3_base = DEFAULT_EFFORT_SPLIT["tier3"]
        w4_base = DEFAULT_EFFORT_SPLIT["tier4"]
    else:
        w1_base = w1_raw / total_raw
        w2_base = w2_raw / total_raw
        w3_base = w3_raw / total_raw
        w4_base = w4_raw / total_raw

    t1_supply = _tier_supply_stats(state, "tier1")
    t2_supply = _tier_supply_stats(state, "tier2")
    t1_active = t1_supply["searchable"] > 0
    t2_active = t2_supply["searchable"] > 0
    t3_regions = state.get("tier3", {}).get("priority_regions") or ["Sub-Saharan Africa", "Central Asia", "Oceania"]
    t3_active = len(t3_regions) > 0

    w1, w2, w3, w4 = w1_base, w2_base, w3_base, w4_base
    reasons: list[str] = []

    # Spillover: any tier that cannot move forward spills its freed weight to Tier 4 (no retry taper).
    if not t2_active and w2 > 0:
        w4 += w2
        w2 = 0.0
        reasons.append(f"Tier 2 has 0 searchable gaps; its {w2_base * 100:.0f}% spilled over to Tier 4")
    if not t1_active and w1 > 0:
        w4 += w1
        w1 = 0.0
        reasons.append(f"Tier 1 has 0 searchable gaps; its {w1_base * 100:.0f}% spilled over to Tier 4")
    if not t3_active and w3 > 0:
        w4 += w3
        w3 = 0.0
        reasons.append(f"Tier 3 has 0 active priority regions; its {w3_base * 100:.0f}% spilled over to Tier 4")

    if not reasons:
        reasons.append("All active tiers at base weights (retry taper disabled)")

    eff = {
        "tier1": round(w1, 4),
        "tier2": round(w2, 4),
        "tier3": round(w3, 4),
        "tier4": round(w4, 4),
    }
    diff = round(1.0 - sum(eff.values()), 4)
    if diff != 0:
        target_k = "tier4" if eff["tier4"] > 0 else max(eff, key=lambda k: eff[k])
        eff[target_k] = round(eff[target_k] + diff, 4)

    return {
        "base_weights": {
            "tier1": round(w1_base, 4),
            "tier2": round(w2_base, 4),
            "tier3": round(w3_base, 4),
            "tier4": round(w4_base, 4),
        },
        "tier_supply": {
            "tier1": t1_supply,
            "tier2": t2_supply,
        },
        "effective_weights": eff,
        "reasons": reasons,
    }


def _resolve_effort_paths(
    state_dir: pathlib.Path | None = None,
    ledger_path: pathlib.Path | None = None,
    effort_log_path: pathlib.Path | None = None,
    leases_dir: pathlib.Path | None = None,
    engine_claims_dir: pathlib.Path | None = None,
) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path, pathlib.Path]:
    base = state_dir if state_dir is not None else default_state_dir()
    resolved_ledger = ledger_path if ledger_path is not None else (base / "ledger.jsonl")
    resolved_effort = effort_log_path if effort_log_path is not None else (base / "bench-expand-effort.jsonl")
    resolved_leases = leases_dir if leases_dir is not None else (base / "bench-gap-claims")
    if engine_claims_dir is not None:
        resolved_claims = engine_claims_dir
    elif state_dir is not None:
        resolved_claims = state_dir / "claims"
    elif leases_dir is not None:
        resolved_claims = leases_dir.parent / "claims"
    else:
        resolved_claims = base / "claims"
    return resolved_ledger, resolved_effort, resolved_leases, resolved_claims


def _lease_filename(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", key) + ".json"


@contextlib.contextmanager
def _leases_lock(leases_dir: pathlib.Path) -> Iterator[None]:
    leases_dir.mkdir(parents=True, exist_ok=True)
    lock_path = leases_dir / ".lock"
    with lock_path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def load_active_leases(
    leases_dir: pathlib.Path | None = None,
    engine_claims_dir: pathlib.Path | None = None,
    state_dir: pathlib.Path | None = None,
    now: float | None = None,
    prune: bool = True,
) -> list[dict[str, Any]]:
    """Return active (non-expired, live) gap leases; optionally prune stale/expired lease files."""
    _, _, resolved_leases, resolved_claims = _resolve_effort_paths(
        state_dir=state_dir,
        leases_dir=leases_dir,
        engine_claims_dir=engine_claims_dir,
    )
    if not resolved_leases.is_dir():
        return []
    ts_now = float(now if now is not None else time.time())
    check_engine = resolved_claims.is_dir()
    active: list[dict[str, Any]] = []
    for path in sorted(resolved_leases.glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(doc, dict):
            continue
        expires_at = float(doc.get("expires_at") or 0.0)
        claimed_at = float(doc.get("claimed_at") or 0.0)
        worker_tag = str(doc.get("worker_tag") or "")
        engine_claim_live = (
            check_engine
            and worker_tag.startswith("W52.")
            and (resolved_claims / worker_tag).is_dir()
        )
        expired = (not engine_claim_live) and (ts_now >= expires_at)
        stale = (
            check_engine
            and worker_tag.startswith("W52.")
            and (ts_now - claimed_at) > 60.0
            and not (resolved_claims / worker_tag).exists()
        )
        if expired or stale:
            if prune:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass
            continue
        active.append(doc)
    active.sort(key=lambda d: (float(d.get("claimed_at") or 0.0), str(d.get("gap_id") or ""), str(d.get("worker_tag") or "")))
    return active


def _release_worker_leases_unlocked(
    leases_dir: pathlib.Path,
    worker_tag: str,
    lease_token: str | None = None,
) -> list[str]:
    if not leases_dir.is_dir():
        return []
    released: list[str] = []
    for path in sorted(leases_dir.glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(doc, dict) or doc.get("worker_tag") != worker_tag:
            continue
        if lease_token is not None and doc.get("lease_token") != lease_token:
            continue
        gap_id = str(doc.get("gap_id") or path.stem)
        try:
            path.unlink()
        except FileNotFoundError:
            continue
        released.append(gap_id)
    return released


def release_lease(
    worker_tag: str,
    leases_dir: pathlib.Path | None = None,
    state_dir: pathlib.Path | None = None,
    lease_token: str | None = None,
) -> list[str]:
    """Release any active gap lease(s) held by worker_tag (optionally restricted to lease_token) under an exclusive lock."""
    _, _, resolved_leases, _ = _resolve_effort_paths(state_dir=state_dir, leases_dir=leases_dir)
    if not resolved_leases.is_dir():
        return []
    with _leases_lock(resolved_leases):
        return _release_worker_leases_unlocked(resolved_leases, worker_tag, lease_token=lease_token)


def measure_recent_effort(
    ledger_path: pathlib.Path | None = None,
    effort_log_path: pathlib.Path | None = None,
    leases_dir: pathlib.Path | None = None,
    engine_claims_dir: pathlib.Path | None = None,
    state_dir: pathlib.Path | None = None,
    window_hours: float = DEFAULT_EFFORT_WINDOW_HOURS,
    now: float | None = None,
    active_leases: list[dict[str, Any]] | None = None,
    prune_leases: bool = True,
) -> dict[str, Any]:
    """Measure rolling wall-clock effort (hours & sessions) per tier, including in-flight leases."""
    r_ledger, r_effort, r_leases, r_claims = _resolve_effort_paths(
        state_dir=state_dir,
        ledger_path=ledger_path,
        effort_log_path=effort_log_path,
        leases_dir=leases_dir,
        engine_claims_dir=engine_claims_dir,
    )
    ts_now = float(now if now is not None else time.time())
    window_start = ts_now - float(window_hours) * 3600.0

    # Load effort claim log indexed by worker_tag with stable global claim IDs
    effort_by_worker: dict[str, list[tuple[int, dict[str, Any]]]] = collections.defaultdict(list)
    if r_effort.is_file():
        claim_idx = 0
        for line in r_effort.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            wtag = str(row.get("worker_tag") or "")
            tier = str(row.get("tier") or "")
            if wtag and tier in EFFORT_TIERS:
                effort_by_worker[wtag].append((claim_idx, row))
                claim_idx += 1
        for rows in effort_by_worker.values():
            rows.sort(key=lambda pair: (float(pair[1].get("ts") or 0.0), pair[0]))

    # Load all bench-expand ledger rows (track full intervals for unified workers so pre-window runs
    # cannot bleed claims into later runs, and keep every row overlapping [window_start, ts_now]).
    overlapping_rows: list[dict[str, Any]] = []
    all_unified_intervals: dict[str, list[tuple[float, float]]] = collections.defaultdict(list)
    if r_ledger.is_file():
        for line in r_ledger.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            item = str(row.get("item") or "")
            if item not in LEGACY_BENCH_EXPAND_TIER and not item.startswith(UNIFIED_POOL_PREFIX):
                continue
            if row.get("launch_failure"):
                continue
            started = float(row.get("started") or 0.0)
            duration = float(row.get("duration") or 0.0)
            if duration <= 0.0:
                continue
            ended = started + duration
            if item.startswith(UNIFIED_POOL_PREFIX):
                all_unified_intervals[item].append((started, ended))
            if ended <= window_start or started >= ts_now:
                continue
            overlapping_rows.append(row)
    overlapping_rows.sort(key=lambda r: (float(r.get("started") or 0.0), float(r.get("duration") or 0.0)))

    tiers = EFFORT_TIERS
    completed_seconds: dict[str, float] = {t: 0.0 for t in tiers}
    completed_sessions: dict[str, int] = {t: 0 for t in tiers}
    all_durations: list[float] = []

    # Match unified-pool ledger rows to effort_log claims so each claim is attributed to AT MOST ONE run:
    #   Pass 1: exact run_id match (when both ledger row and claim carry run_id)
    #   Pass 2: exact in-session timestamps [started, ended]
    #   Pass 3: pre-start grace [started - CLAIM_PRESTART_GRACE_SECONDS, started) ONLY if unused and not
    #           inside any other ledger row's [s, e] for that worker_tag.
    used_claim_ids: set[int] = set()
    unified_rows: list[tuple[int, dict[str, Any]]] = []
    matched_by_row: dict[int, list[dict[str, Any]]] = {}

    for ridx, row in enumerate(overlapping_rows):
        item = str(row.get("item") or "")
        started = float(row.get("started") or 0.0)
        duration = float(row.get("duration") or 0.0)
        ended = started + duration
        ov_start = max(started, window_start)
        ov_end = min(ended, ts_now)
        ov_duration = max(0.0, ov_end - ov_start)
        if ov_duration <= 0.0:
            continue
        if item in LEGACY_BENCH_EXPAND_TIER:
            tier = LEGACY_BENCH_EXPAND_TIER[item]
            completed_seconds[tier] += ov_duration
            completed_sessions[tier] += 1
            all_durations.append(duration)
        elif item.startswith(UNIFIED_POOL_PREFIX):
            unified_rows.append((ridx, row))
            matched_by_row[ridx] = []

    # Pass 1: exact run_id match
    run_id_matched_rows: set[int] = set()
    for ridx, row in unified_rows:
        item = str(row.get("item") or "")
        ledger_run_id = str(row.get("run_id") or row.get("session_id") or "").strip()
        if not ledger_run_id:
            continue
        found = [
            (cid, c)
            for cid, c in effort_by_worker.get(item, [])
            if cid not in used_claim_ids and str(c.get("run_id") or "").strip() == ledger_run_id
        ]
        if found:
            for cid, c in found:
                used_claim_ids.add(cid)
                matched_by_row[ridx].append(c)
            run_id_matched_rows.add(ridx)

    def _run_id_conflicts(ledger_run_id: str, claim: dict[str, Any]) -> bool:
        claim_run_id = str(claim.get("run_id") or "").strip()
        return bool(ledger_run_id and claim_run_id and ledger_run_id != claim_run_id)

    # Pass 2: claims strictly inside [started, ended] (reject explicit run_id mismatches)
    for ridx, row in unified_rows:
        if ridx in run_id_matched_rows:
            continue
        item = str(row.get("item") or "")
        ledger_run_id = str(row.get("run_id") or row.get("session_id") or "").strip()
        started = float(row.get("started") or 0.0)
        ended = started + float(row.get("duration") or 0.0)
        for cid, c in effort_by_worker.get(item, []):
            if cid in used_claim_ids or _run_id_conflicts(ledger_run_id, c):
                continue
            cts = float(c.get("ts") or 0.0)
            if started <= cts <= ended:
                used_claim_ids.add(cid)
                matched_by_row[ridx].append(c)

    # Pass 3: claims within pre-start grace [started - 15s, started) not inside any other run's [s, e]
    # (reject explicit run_id mismatches)
    for ridx, row in unified_rows:
        if ridx in run_id_matched_rows:
            continue
        item = str(row.get("item") or "")
        ledger_run_id = str(row.get("run_id") or row.get("session_id") or "").strip()
        started = float(row.get("started") or 0.0)
        grace_lo = started - CLAIM_PRESTART_GRACE_SECONDS
        intervals = all_unified_intervals.get(item, [])
        for cid, c in effort_by_worker.get(item, []):
            if cid in used_claim_ids or _run_id_conflicts(ledger_run_id, c):
                continue
            cts = float(c.get("ts") or 0.0)
            if grace_lo <= cts < started:
                if any(iv_s <= cts <= iv_e for iv_s, iv_e in intervals):
                    continue
                used_claim_ids.add(cid)
                matched_by_row[ridx].append(c)

    # Attribute each unified-pool session's overlap using actual timestamp spans between claims
    for ridx, row in unified_rows:
        matched = matched_by_row.get(ridx) or []
        if not matched:
            continue
        matched.sort(key=lambda c: float(c.get("ts") or 0.0))
        started = float(row.get("started") or 0.0)
        duration = float(row.get("duration") or 0.0)
        ended = started + duration
        ov_start = max(started, window_start)
        ov_end = min(ended, ts_now)
        if ov_end <= ov_start:
            continue

        boundaries: list[float] = [started]
        for claim in matched[1:]:
            cts = float(claim.get("ts") or started)
            boundaries.append(max(boundaries[-1], min(ended, cts)))
        boundaries.append(ended)

        last_active_tier: str | None = None
        for idx_c, claim in enumerate(matched):
            span_start = max(boundaries[idx_c], ov_start)
            span_end = min(boundaries[idx_c + 1], ov_end)
            span_dur = max(0.0, span_end - span_start)
            tier = str(claim["tier"])
            if span_dur > 0.0:
                completed_seconds[tier] += span_dur
                last_active_tier = tier
        completed_sessions[last_active_tier or str(matched[-1]["tier"])] += 1
        all_durations.append(duration)

    median_session_seconds = (
        float(statistics.median(all_durations)) if all_durations else DEFAULT_MEDIAN_SESSION_SECONDS
    )

    leases = (
        active_leases
        if active_leases is not None
        else load_active_leases(
            leases_dir=r_leases,
            engine_claims_dir=r_claims,
            now=ts_now,
            prune=prune_leases,
        )
    )
    inflight_seconds: dict[str, float] = {t: 0.0 for t in tiers}
    inflight_count: dict[str, int] = {t: 0 for t in tiers}
    for lease in leases:
        tier = str(lease.get("tier") or "")
        if tier in inflight_seconds:
            elapsed = max(0.0, ts_now - float(lease.get("claimed_at") or ts_now))
            inflight_seconds[tier] += max(elapsed, median_session_seconds)
            inflight_count[tier] += 1

    total_seconds = sum(completed_seconds.values()) + sum(inflight_seconds.values())
    hours = {t: round((completed_seconds[t] + inflight_seconds[t]) / 3600.0, 4) for t in tiers}
    completed_hours = {t: round(completed_seconds[t] / 3600.0, 4) for t in tiers}
    inflight_hours = {t: round(inflight_seconds[t] / 3600.0, 4) for t in tiers}
    actual_shares = {
        t: (round((completed_seconds[t] + inflight_seconds[t]) / total_seconds, 4) if total_seconds > 0 else 0.0)
        for t in tiers
    }
    return {
        "window_hours": float(window_hours),
        "hours": hours,
        "completed_hours": completed_hours,
        "inflight_hours": inflight_hours,
        "total_hours": round(total_seconds / 3600.0, 4),
        "sessions": completed_sessions,
        "inflight_leases": inflight_count,
        "median_session_seconds": round(median_session_seconds, 1),
        "actual_shares": actual_shares,
        "active_leases": leases,
    }


def _select_tier3_region(
    state: dict[str, Any],
    regions: list[str],
    requested_tier: str,
) -> tuple[str, dict[str, Any]]:
    """Pick the Tier 3 region with the fewest failed passes, breaking ties by frozen strata."""
    region_counts = collections.Counter(x["region"] for x in state["tier3"]["strata"])
    region_tries = state["tier3"].get("region_tries") or {}
    best_region = min(
        regions,
        key=lambda r: (len(region_tries.get(r) or []), region_counts.get(r, 0)),
    )
    earlier = region_tries.get(best_region) or []
    item: dict[str, Any] = {
        "requested_tier": requested_tier,
        "selected_tier": "3",
        "rolled_over": False,
        "priority_region": best_region,
        "current_region_strata": region_counts.get(best_region, 0),
        "lead": f"Pick an open smaller/indigenous world language in {best_region} (outside Tier 1/2).",
    }
    if earlier:
        item["earlier_tries"] = list(earlier)
    return best_region, item


def _select_tier4_track(
    state: dict[str, Any],
    tracks: list[dict[str, str]],
    requested_tier: str,
) -> tuple[str, dict[str, Any]]:
    """Pick the Tier 4 benchmark-formats / 3x-expansion track with the fewest failed passes (preserving track priority order)."""
    track_tries = (state.get("tier4") or {}).get("track_tries") or {}
    best_idx, best_track = min(
        enumerate(tracks),
        key=lambda pair: (len(track_tries.get(pair[1]["id"]) or []), pair[0]),
    )
    track_id = str(best_track["id"])
    earlier = track_tries.get(track_id) or []
    item: dict[str, Any] = {
        "requested_tier": requested_tier,
        "selected_tier": "4",
        "rolled_over": False,
        "track_id": track_id,
        "title": str(best_track.get("title") or track_id),
        "lead": str(best_track.get("lead") or ""),
    }
    if earlier:
        item["earlier_tries"] = list(earlier)
    return track_id, item


def _choose_auto_target(
    state: dict[str, Any],
    eff: dict[str, Any],
    effort: dict[str, Any],
    active_leases: list[dict[str, Any]],
) -> tuple[str | None, str | None, dict[str, Any]]:
    leased_gap_ids = {str(l.get("gap_id") or "") for l in active_leases}
    mt = max_tries(state)
    t1_unclaimed = [
        (n, item)
        for n, item in tier_own_gaps(state, "tier1")
        if n < mt and item["slot_id"] not in leased_gap_ids
    ]
    t2_unclaimed = [
        (n, item)
        for n, item in tier_own_gaps(state, "tier2")
        if n < mt and f"tier2:{item['language_id']}" not in leased_gap_ids
    ]
    priorities = state["tier3"]["priority_regions"] or ["Sub-Saharan Africa", "Central Asia", "Oceania"]
    unleased_regions = [r for r in priorities if f"tier3:{r}" not in leased_gap_ids]
    t4_tracks = (state.get("tier4") or {}).get("tracks") or DEFAULT_TIER4_TRACKS
    unleased_tracks = [tr for tr in t4_tracks if f"tier4:{tr['id']}" not in leased_gap_ids]

    candidates: list[str] = []
    if eff["effective_weights"]["tier1"] > 0 and t1_unclaimed:
        candidates.append("tier1")
    if eff["effective_weights"]["tier2"] > 0 and t2_unclaimed:
        candidates.append("tier2")
    if eff["effective_weights"]["tier3"] > 0 and unleased_regions:
        candidates.append("tier3")
    if unleased_tracks and (eff["effective_weights"]["tier4"] > 0 or not candidates):
        candidates.append("tier4")
    if not candidates and unleased_regions:
        candidates.append("tier3")

    if not candidates:
        return None, None, {
            "no_unclaimed_work": True,
            "requested_tier": "auto",
            "selected_tier": None,
            "chosen_tier": None,
            "gap_id": None,
            "reason": "All searchable gaps, Tier 3 priority regions, and Tier 4 tracks are currently leased by active workers.",
            "effective_weights": dict(eff["effective_weights"]),
            "actual_shares_before": dict(effort["actual_shares"]),
        }

    tier_order = {"tier1": 0, "tier2": 1, "tier3": 2, "tier4": 3}
    chosen_tier = max(
        candidates,
        key=lambda t: (
            round(eff["effective_weights"][t] - effort["actual_shares"][t], 6),
            eff["effective_weights"][t],
            -tier_order[t],
        ),
    )

    if chosen_tier == "tier1":
        item = dict(min(t1_unclaimed, key=lambda pair: pair[0])[1])
        lease_key = str(item["slot_id"])
    elif chosen_tier == "tier2":
        item = dict(min(t2_unclaimed, key=lambda pair: pair[0])[1])
        lease_key = f"tier2:{item['language_id']}"
    elif chosen_tier == "tier3":
        best_region, item = _select_tier3_region(state, unleased_regions, "auto")
        lease_key = f"tier3:{best_region}"
    else:
        best_track_id, item = _select_tier4_track(state, unleased_tracks, "auto")
        lease_key = f"tier4:{best_track_id}"

    item["requested_tier"] = "auto"
    item["chosen_tier"] = chosen_tier
    item["gap_id"] = lease_key
    item["effective_weights"] = dict(eff["effective_weights"])
    item["actual_shares_before"] = dict(effort["actual_shares"])
    item["deficit_before"] = round(eff["effective_weights"][chosen_tier] - effort["actual_shares"][chosen_tier], 4)
    return chosen_tier, lease_key, item


def _assemble_effort_status(
    state: dict[str, Any],
    eff: dict[str, Any],
    effort: dict[str, Any],
) -> dict[str, Any]:
    deficits = {
        t: round(eff["effective_weights"][t] - effort["actual_shares"][t], 4)
        for t in EFFORT_TIERS
    }
    return {
        "base_weights": eff["base_weights"],
        "effective_weights": eff["effective_weights"],
        "tier_supply": eff["tier_supply"],
        "reasons": eff["reasons"],
        "effort": {k: v for k, v in effort.items() if k != "active_leases"},
        "deficits": deficits,
        "active_leases": effort["active_leases"],
        "tried_out": tried_out(state),
    }


def build_effort_status(
    state: dict[str, Any],
    *,
    state_dir: pathlib.Path | None = None,
    ledger_path: pathlib.Path | None = None,
    effort_log_path: pathlib.Path | None = None,
    leases_dir: pathlib.Path | None = None,
    engine_claims_dir: pathlib.Path | None = None,
    now: float | None = None,
    prune_leases: bool = False,
) -> dict[str, Any]:
    """Read-only snapshot of effective weights, rolling effort, deficits, leases, and tried-out gaps."""
    eff = compute_effective_weights(state)
    window_hours = float(state.get("policy", {}).get("effort_window_hours", DEFAULT_EFFORT_WINDOW_HOURS))
    effort = measure_recent_effort(
        ledger_path=ledger_path,
        effort_log_path=effort_log_path,
        leases_dir=leases_dir,
        engine_claims_dir=engine_claims_dir,
        state_dir=state_dir,
        window_hours=window_hours,
        now=now,
        prune_leases=prune_leases,
    )
    return _assemble_effort_status(state, eff, effort)


def format_effort_status(status: dict[str, Any]) -> str:
    """Format effort controller status as a concise readable table."""
    eff = status["effective_weights"]
    base = status["base_weights"]
    effort = status["effort"]
    deficits = status["deficits"]
    supply = status["tier_supply"]
    lines = [
        f"Bench-Expand Effort Controller (rolling {effort['window_hours']:.0f}h window; total={effort['total_hours']:.2f}h):",
        "  Tier    Base    Eff    Actual   Deficit    Hours (done+live)  Sessions  Supply",
    ]
    for t in EFFORT_TIERS:
        if t == "tier3":
            sup_str = "open breadth"
        elif t == "tier4":
            sup_str = "benchmark formats & 3x T1/T2"
        else:
            sup_str = "open"
        if t in supply:
            s = supply[t]
            min_s = "-" if s["min_tries"] is None else str(s["min_tries"])
            sup_str = f"{s['searchable']} open (min_tries={min_s}, tried_out={s['tried_out']}, held={s['held']})"
        lines.append(
            f"  {t:6s}  {base[t]*100:5.1f}%  {eff[t]*100:5.1f}%  {effort['actual_shares'][t]*100:5.1f}%  "
            f"{deficits[t]*100:+6.1f}%  {effort['hours'][t]:5.2f}h ({effort['completed_hours'][t]:.2f}+{effort['inflight_hours'][t]:.2f})  "
            f"{effort['sessions'][t]:3d} (+{effort['inflight_leases'][t]})  {sup_str}"
        )
    if status.get("reasons"):
        lines.append("  Reasons:")
        for r in status["reasons"]:
            lines.append(f"    - {r}")
    leases = status.get("active_leases") or []
    if leases:
        lines.append(f"  Active leases ({len(leases)}):")
        for l in leases:
            lines.append(f"    - {l.get('worker_tag')} -> {l.get('gap_id')} ({l.get('tier')})")
    waiting = status.get("tried_out") or []
    if waiting:
        lines.append(f"  Tried-out gaps ({len(waiting)}): {', '.join(waiting)}")
    return "\n".join(lines)


def _ready_lead_tier(state: dict[str, Any], lead_id: str) -> tuple[str, str]:
    """Attribute a ready downloaded lead to its linked handed_off tier, defaulting to tier1/1.a."""
    for lang in state["tier1"]["languages"]:
        for sl in lang["slots"]:
            if lead_id in (sl.get("held") or {}):
                return "tier1", str(lang.get("tier") or "1.a")
    for key in ("top_40_languages", "un_national_languages"):
        for entry in state["tier2"][key]:
            if lead_id in (entry.get("held") or {}) or lead_id in (entry.get("handed_off") or []):
                return "tier2", "2"
    return "tier1", "1.a"


def _choose_ready_lead_target(
    state: dict[str, Any],
    eff: dict[str, Any],
    effort: dict[str, Any],
    active_leases: list[dict[str, Any]],
    clickthroughs_dir: pathlib.Path | None,
    clickthroughs_cache: pathlib.Path | None,
) -> tuple[str, str, dict[str, Any]] | None:
    if clickthroughs_dir is None or clickthroughs_cache is None:
        return None
    ready_leads = load_ready_downloaded_leads(
        clickthroughs_dir, clickthroughs_cache, live_strata=state["_live_strata"]
    )
    actionable = [l for l in ready_leads if l.get("triage_bucket") != "needs_pair"]
    if not actionable:
        return None
    leased_gap_ids = {str(l.get("gap_id") or "") for l in active_leases}
    unleased = [l for l in actionable if f"lead:{l['id']}" not in leased_gap_ids]
    if not unleased:
        return None
    lead = unleased[0]
    chosen_tier, selected_tier = _ready_lead_tier(state, lead["id"])
    lease_key = f"lead:{lead['id']}"
    item = {
        "requested_tier": "auto",
        "selected_kind": "ready_lead",
        "selected_tier": selected_tier,
        "chosen_tier": chosen_tier,
        "lead_id": lead["id"],
        "ready_lead": lead,
        "gap_id": lease_key,
        "lease_key": lease_key,
        "lead": f"Freeze ready downloaded click-through lead {lead['id']} from {lead['cache_dir']}",
        "effective_weights": dict(eff["effective_weights"]),
        "actual_shares_before": dict(effort["actual_shares"]),
        "deficit_before": round(eff["effective_weights"][chosen_tier] - effort["actual_shares"][chosen_tier], 4),
    }
    return chosen_tier, lease_key, item


def preview_next_auto(
    state: dict[str, Any],
    *,
    state_dir: pathlib.Path | None = None,
    ledger_path: pathlib.Path | None = None,
    effort_log_path: pathlib.Path | None = None,
    leases_dir: pathlib.Path | None = None,
    engine_claims_dir: pathlib.Path | None = None,
    clickthroughs_dir: pathlib.Path | None = None,
    clickthroughs_cache: pathlib.Path | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Read-only preview of what claim_next would pick without writing any lease or log."""
    eff = compute_effective_weights(state)
    window_hours = float(state.get("policy", {}).get("effort_window_hours", DEFAULT_EFFORT_WINDOW_HOURS))
    effort = measure_recent_effort(
        ledger_path=ledger_path,
        effort_log_path=effort_log_path,
        leases_dir=leases_dir,
        engine_claims_dir=engine_claims_dir,
        state_dir=state_dir,
        window_hours=window_hours,
        now=now,
        prune_leases=False,
    )
    ready_pick = _choose_ready_lead_target(
        state, eff, effort, effort["active_leases"], clickthroughs_dir, clickthroughs_cache
    )
    if ready_pick is not None:
        return ready_pick[2]
    chosen_tier, _, item = _choose_auto_target(state, eff, effort, effort["active_leases"])
    if chosen_tier is None:
        item["effort_status"] = _assemble_effort_status(state, eff, effort)
    return item


def _snapshot_worker_leases_unlocked(leases_dir: pathlib.Path, worker_tag: str) -> dict[pathlib.Path, bytes]:
    if not leases_dir.is_dir():
        return {}
    snapshots: dict[pathlib.Path, bytes] = {}
    for path in sorted(leases_dir.glob("*.json")):
        try:
            raw = path.read_bytes()
            doc = json.loads(raw.decode("utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict) and doc.get("worker_tag") == worker_tag:
            snapshots[path] = raw
    return snapshots


def claim_next(
    state: dict[str, Any] | None,
    worker_tag: str,
    *,
    plan_path: pathlib.Path | None = None,
    bench_dir: pathlib.Path | None = None,
    clickthroughs_dir: pathlib.Path | None = None,
    clickthroughs_cache: pathlib.Path | None = None,
    state_builder: Any | None = None,
    state_dir: pathlib.Path | None = None,
    ledger_path: pathlib.Path | None = None,
    effort_log_path: pathlib.Path | None = None,
    leases_dir: pathlib.Path | None = None,
    engine_claims_dir: pathlib.Path | None = None,
    ttl_seconds: int = DEFAULT_LEASE_TTL_SECONDS,
    now: float | None = None,
) -> dict[str, Any]:
    """Atomically claim the next ready downloaded lead or open gap according to dynamic effort weights."""
    if not str(worker_tag or "").strip():
        raise SystemExit("--claim requires a non-empty WORKER_TAG")
    r_ledger, r_effort, r_leases, r_claims = _resolve_effort_paths(
        state_dir=state_dir,
        ledger_path=ledger_path,
        effort_log_path=effort_log_path,
        leases_dir=leases_dir,
        engine_claims_dir=engine_claims_dir,
    )
    ts_now = float(now if now is not None else time.time())

    with _leases_lock(r_leases):
        # Rebuild live coverage state INSIDE the exclusive lease lock (consistent lock order: _leases_lock -> _plan_lock)
        if state_builder is not None:
            live_state = state_builder()
        elif plan_path is not None:
            with _plan_lock(plan_path):
                live_state = build_state(
                    plan_path,
                    bench_dir if bench_dir is not None else DEFAULT_BENCH_DIR,
                    clickthroughs_dir if clickthroughs_dir is not None else DEFAULT_CLICKTHROUGHS_DIR,
                )
        elif state is not None:
            live_state = state
        else:
            live_state = build_state()

        window_hours = float(live_state.get("policy", {}).get("effort_window_hours", DEFAULT_EFFORT_WINDOW_HOURS))

        # Step 1: Non-destructively load active leases & snapshot worker's prior leases without unlinking yet
        all_active_leases = load_active_leases(
            leases_dir=r_leases,
            engine_claims_dir=r_claims,
            now=ts_now,
            prune=True,
        )
        prior_files = _snapshot_worker_leases_unlocked(r_leases, worker_tag)
        active_other_leases = [l for l in all_active_leases if l.get("worker_tag") != worker_tag]

        # Step 2: Compute effective weights, recent effort (excluding worker's own prior leases), and select target
        eff = compute_effective_weights(live_state)
        effort = measure_recent_effort(
            ledger_path=r_ledger,
            effort_log_path=r_effort,
            leases_dir=r_leases,
            engine_claims_dir=r_claims,
            window_hours=window_hours,
            now=ts_now,
            active_leases=active_other_leases,
            prune_leases=False,
        )

        ready_pick = _choose_ready_lead_target(
            live_state, eff, effort, active_other_leases, clickthroughs_dir, clickthroughs_cache
        )
        if ready_pick is not None:
            chosen_tier, lease_key, item = ready_pick
        else:
            chosen_tier, lease_key, item = _choose_auto_target(live_state, eff, effort, active_other_leases)

        if chosen_tier is None or lease_key is None:
            item["effort_status"] = _assemble_effort_status(live_state, eff, effort)
            return item

        lease_token = uuid.uuid4().hex[:12]
        run_id = os.environ.get("AGENT_SESSION_ID") or f"{worker_tag}:{int(ts_now)}"
        lease: dict[str, Any] = {
            "gap_id": lease_key,
            "lease_key": lease_key,
            "lease_token": lease_token,
            "tier": chosen_tier,
            "selected_tier": item["selected_tier"],
            **({"selected_kind": item["selected_kind"]} if item.get("selected_kind") else {}),
            "worker_tag": worker_tag,
            "run_id": run_id,
            "claimed_at": ts_now,
            "expires_at": ts_now + float(ttl_seconds),
        }

        # Step 3: Write the new lease file atomically (old lease files at other paths stay untouched until commit)
        new_lease_path = r_leases / _lease_filename(lease_key)
        _atomic_write_text(new_lease_path, json.dumps(lease, indent=2, ensure_ascii=False) + "\n")

        # Step 4: Append safely to effort_log_path; on ANY exception, roll back new lease and preserve prior leases
        log_row = {
            "ts": ts_now,
            "worker_tag": worker_tag,
            "run_id": run_id,
            "lease_token": lease_token,
            "tier": chosen_tier,
            "selected_tier": item["selected_tier"],
            "gap_id": lease_key,
        }
        try:
            _append_jsonl_safely(r_effort, log_row)
        except Exception:
            if new_lease_path in prior_files:
                _atomic_write_bytes(new_lease_path, prior_files[new_lease_path])
            else:
                try:
                    new_lease_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise

        # Step 5: Commit complete -> unlink any prior lease files at different paths
        for old_path in prior_files:
            if old_path != new_lease_path:
                try:
                    old_path.unlink()
                except FileNotFoundError:
                    pass

        item["lease_key"] = lease_key
        item["lease_token"] = lease_token
        item["lease"] = lease
        return item


def substitute_gap(
    plan_path: pathlib.Path,
    bench_dir: pathlib.Path,
    finds_path: pathlib.Path | None,
    old_slot_id: str,
    *,
    new_slot_id: str,
    title: str,
    modality: str,
    script: str,
    period: str,
    lead: str,
    distinct_from: str,
    reason: str,
    format_note: str = "",
    from_find: str = "",
    today: str | None = None,
    clickthroughs_dir: pathlib.Path = DEFAULT_CLICKTHROUGHS_DIR,
) -> dict[str, Any]:
    """Replace a tried-out open Tier 1 slot 1-for-1 with a guarded in-language substitute."""
    with _plan_lock(plan_path):
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        policy = plan.get("policy") or {}
        guardrails = policy.get("substitute_guardrails") or {}
        if guardrails.get("allow_autonomous", True) is False:
            raise SystemExit("Autonomous gap substitution is disabled by policy.substitute_guardrails.allow_autonomous")

        req_tries = int(guardrails.get("max_tries_required", policy.get("max_tries", 3)))
        today_str = today or datetime.date.today().isoformat()

        # Locate old_slot_id among Tier 1 slots
        target_lang: dict[str, Any] | None = None
        target_idx: int = -1
        old_slot: dict[str, Any] | None = None
        active_slot_ids: set[str] = set()
        for lang in plan["tier1"]["languages"]:
            for idx, sl in enumerate(lang["slots"]):
                active_slot_ids.add(sl["slot_id"])
                if sl["slot_id"] == old_slot_id:
                    target_lang = lang
                    target_idx = idx
                    old_slot = sl

        if target_lang is None or old_slot is None:
            raise SystemExit(f"No Tier 1 slot {old_slot_id!r} found for substitution")
        if old_slot.get("strata"):
            raise SystemExit(f"Slot {old_slot_id!r} is already covered ({old_slot['strata']}); cannot substitute")

        held = current_hold(old_slot, clickthroughs_dir)
        if held:
            raise SystemExit(
                f"Slot {old_slot_id!r} is currently held on active click-through lead(s) {held}; cannot substitute"
            )
        if old_slot.get("known_source"):
            raise SystemExit(
                f"Slot {old_slot_id!r} has a known_source (resets effective tries to 0); try it rather than substituting"
            )

        old_tries = tries_of(old_slot)
        if len(old_tries) < req_tries:
            raise SystemExit(
                f"Slot {old_slot_id!r} has only {len(old_tries)} tries; at least {req_tries} required before substitution"
            )

        # Validate new_slot_id
        new_slot_id = str(new_slot_id or "").strip()
        if not SLOT_ID_RE.fullmatch(new_slot_id):
            raise SystemExit(f"Invalid --new-slot-id {new_slot_id!r}: must match ^[a-z0-9][a-z0-9-]*$")
        retired_ids = {str(g.get("id") or "") for g in plan.get("retired_gaps", [])}
        if new_slot_id in active_slot_ids or new_slot_id in retired_ids:
            raise SystemExit(f"Slot id {new_slot_id!r} already exists in active slots or retired_gaps")

        # Validate modality and no handwriting -> type downgrade
        modality = str(modality or "").strip()
        if modality not in ("handwriting", "type"):
            raise SystemExit("--modality must be 'handwriting' or 'type'")
        if guardrails.get("no_handwriting_to_type_downgrade", True):
            if old_slot.get("modality") == "handwriting" and modality != "handwriting":
                raise SystemExit(
                    f"Modality downgrade refused: {old_slot_id!r} is handwriting, so substitute cannot be {modality!r}"
                )

        # Validate required justification fields
        required_text = {
            "--title": title,
            "--script": script,
            "--period": period,
            "--lead": lead,
            "--reason": reason,
            "--distinct-from": distinct_from,
        }
        missing = [flag for flag, val in required_text.items() if not str(val or "").strip()]
        if missing:
            raise SystemExit(f"Substitution requires non-empty: {', '.join(missing)}")

        title_s = title.strip()
        script_s = script.strip()
        period_s = period.strip()
        lead_s = lead.strip()
        reason_s = reason.strip()
        distinct_s = distinct_from.strip()
        format_note_s = str(format_note or "").strip()

        # Must differ structurally from the retired slot itself (prevent try-count reset by rename)
        def _slot_sig(
            t_v: Any, m_v: Any, s_v: Any, p_v: Any, f_v: Any
        ) -> tuple[str, str, str, str, str]:
            return (
                str(t_v or "").strip().lower(),
                str(m_v or "").strip().lower(),
                str(s_v or "").strip().lower(),
                str(p_v or "").strip().lower(),
                str(f_v or "").strip().lower(),
            )

        if _slot_sig(title_s, modality, script_s, period_s, format_note_s) == _slot_sig(
            old_slot.get("title"),
            old_slot.get("modality"),
            old_slot.get("script"),
            old_slot.get("period"),
            old_slot.get("format_note"),
        ):
            raise SystemExit(
                f"Substitute slot must differ structurally from retired slot {old_slot_id!r} on at least one of "
                f"title, modality, script, period, or format_note"
            )

        # No duplicate (modality, script, title) in same language
        for idx, sl in enumerate(target_lang["slots"]):
            if idx == target_idx:
                continue
            if (
                str(sl.get("modality") or "").strip().lower() == modality.lower()
                and str(sl.get("script") or "").strip().lower() == script_s.lower()
                and str(sl.get("title") or "").strip().lower() == title_s.lower()
            ):
                raise SystemExit(
                    f"Duplicate slot refused: {target_lang['id']!r} already has slot {sl['slot_id']!r} "
                    f"with ({modality}, {script_s}, {title_s!r})"
                )

        # Structural saturation duplication check against every saturated covered slot of the same modality
        state = build_state(plan_path, bench_dir, clickthroughs_dir)
        lang_state = next((l for l in state["tier1"]["languages"] if l["id"] == target_lang["id"]), None)
        if lang_state is not None:
            for cov in lang_state["slots"]:
                if cov["status"] != "covered" or not cov["saturated"] or cov["modality"] != modality:
                    continue
                cov_script = str(cov.get("script") or "").strip().lower()
                cov_period = str(cov.get("period") or "").strip().lower()
                cov_fmt = str(cov.get("format_note") or "").strip().lower()
                diff_script = script_s.lower() != cov_script
                diff_period = period_s.lower() != cov_period
                diff_fmt = bool(format_note_s) and (format_note_s.lower() != cov_fmt)
                if not diff_script and not diff_period and not diff_fmt:
                    raise SystemExit(
                        f"Saturation duplication refused: proposed slot matches saturated slot {cov['slot_id']!r} "
                        f"in {target_lang['id']!r} on ({modality}, script={cov.get('script')!r}, "
                        f"period={cov.get('period')!r}); must differ structurally on script, period, or --format-note"
                    )

        # Optional --from-find validation
        from_find_s = str(from_find or "").strip()
        if from_find_s:
            eff_finds_path = finds_path if finds_path is not None else DEFAULT_FINDS
            finds = load_finds(eff_finds_path)
            matches = [f for f in finds if f.get("id") == from_find_s]
            if not matches:
                raise SystemExit(f"No off-list find {from_find_s!r} in {eff_finds_path}")
            find_row = matches[0]
            if find_row.get("status") != "open":
                raise SystemExit(f"Find {from_find_s!r} has status {find_row.get('status')!r}; must be 'open'")
            if str(find_row.get("blocked_by") or "").strip():
                raise SystemExit(f"Find {from_find_s!r} is blocked by owner rule: {find_row['blocked_by']}")

        # Construct 1-for-1 replacement slot in-place
        new_slot: dict[str, Any] = {
            "slot_id": new_slot_id,
            "title": title_s,
            "modality": modality,
            **({"format_note": format_note_s} if format_note_s else {}),
            "script": script_s,
            "period": period_s,
            "strata": [],
            "lead": lead_s,
            "notes": f"Autonomous substitute for {old_slot_id} ({today_str}). Distinct from existing strata: {distinct_s}",
            "substituted_from": old_slot_id,
            "distinct_from": distinct_s,
        }
        if from_find_s:
            new_slot["source_find"] = from_find_s

        target_lang["slots"][target_idx] = new_slot

        last_reopen = str((old_tries[-1].get("reopen") if old_tries else "") or reason_s).strip()
        retired_entry: dict[str, Any] = {
            "id": old_slot["slot_id"],
            "language_id": target_lang["id"],
            "title": old_slot.get("title") or old_slot["slot_id"],
            "modality": old_slot.get("modality", ""),
            "script": old_slot.get("script", ""),
            "period": old_slot.get("period", ""),
            "date": today_str,
            "reason": reason_s,
            "reopen": last_reopen,
            "tries": old_tries,
            "replaced_by": new_slot_id,
            "previous_slot": copy.deepcopy(old_slot),
        }
        for opt_key in ("lead", "handed_off", "source_find", "format_note"):
            if old_slot.get(opt_key):
                retired_entry[opt_key] = copy.deepcopy(old_slot[opt_key])
        plan.setdefault("retired_gaps", []).append(retired_entry)

        # Validate candidate plan with audit_plan before atomically replacing plan_path
        serialized = json.dumps(plan, indent=2, ensure_ascii=False) + "\n"
        fd, tmp_name = tempfile.mkstemp(prefix=f".{plan_path.name}.", suffix=".tmp", dir=str(plan_path.parent))
        tmp_path = pathlib.Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(serialized)
                handle.flush()
                os.fsync(handle.fileno())
            audit_finds_path = finds_path if (finds_path is not None and finds_path.exists()) else None
            audit_res = audit_plan(tmp_path, bench_dir, clickthroughs_dir, finds_path=audit_finds_path)
            if not audit_res["ok"]:
                raise SystemExit(f"Substituted plan failed audit: {'; '.join(audit_res['errors'])}")
            os.replace(tmp_path, plan_path)
        except BaseException:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

        return {
            "retired_id": old_slot_id,
            "new_slot_id": new_slot_id,
            "language_id": target_lang["id"],
            "slot_count": len(target_lang["slots"]),
            **({"source_find": from_find_s} if from_find_s else {}),
            "audit_ok": True,
        }


def searchable_gaps(state: dict[str, Any], requested_tier: str) -> list[tuple[int, dict[str, Any]]]:
    """(tries, item) for each open gap nobody is holding, in plan order: 1.a, 1.b, then Tier 2."""
    out = []
    for subtier in ("1.a", "1.b") if requested_tier == "tier1" else ():
        rows = [(lang, sl) for lang in state["tier1"]["languages"] if lang["tier"] == subtier
                for sl in lang["slots"] if sl["status"] == "open" and not sl.get("held")]
        rows.sort(key=lambda pair: not pair[1].get("known_source"))
        for lang, sl in rows:
            out.append((sl, {
                "requested_tier": requested_tier,
                "selected_tier": subtier,
                "rolled_over": subtier != "1.a",
                "language_id": lang["id"],
                "language_name": lang["name"],
                "slot_id": sl["slot_id"],
                "title": sl["title"],
                "modality": sl["modality"],
                "script": sl["script"],
                "lead": sl["lead"],
            }))
    top = [e for e in state["tier2"]["top_40_languages"] if not e["covered"] and not e.get("held")]
    un = [u for u in state["tier2"]["un_national_languages"] if not u["covered"] and not u.get("held")]
    un.sort(key=lambda u: (0 if u.get("priority") else 1, u["id"]))
    for e in sorted([*top, *un], key=lambda e: not e.get("known_source")):
        out.append((e, {
            "requested_tier": requested_tier,
            "selected_tier": "2",
            "subgroup": "top_40" if "rank" in e else "un_national",
            "rolled_over": requested_tier != "tier2",
            "language_id": e["id"],
            "language_name": e["name"],
            **({"rank": e["rank"]} if "rank" in e else {"polities": e.get("polities", [])}),
            "script": e["script"],
            "region": e["region"],
            "lead": e.get("lead", ""),
        }))
    policy = state.get("policy") or {}
    std_floor = int(policy.get("standard_page_floor", 10))
    scarce_floor = int(policy.get("scarce_page_floor", 1))
    scarce_min_tries = int(policy.get("scarce_min_tries", 3))
    for entry, item in out:
        if entry.get("known_source"):
            item["known_source"] = entry["known_source"]
        if entry.get("fallback_candidates"):
            item["fallback_candidates"] = entry["fallback_candidates"]
        n_tries = len(entry.get("tries") or [])
        if entry.get("tries"):
            item["earlier_tries"] = entry["tries"]
        if n_tries >= scarce_min_tries:
            item["page_floor"] = scarce_floor
            item["scarce_fallback_eligible"] = True
            item["page_floor_note"] = (
                f"Exhausted ({n_tries}/{scarce_min_tries} tries): scarce-material fallback active — "
                f"{scarce_floor}–{std_floor - 1} genuine human-transcribed pages may be frozen as a short/specimen stratum "
                f"(excluded from {std_floor}-page ArchiveOCR-Index clusters; upgradeable later if a >={std_floor}p source is found)."
            )
        else:
            item["page_floor"] = std_floor
            item["page_floor_note"] = (
                f"Standard {std_floor}-page floor (try {n_tries + 1}/{scarce_min_tries}): exhaust full search for >={std_floor}p; "
                f"log any clean 1–{std_floor - 1}p find in fallback_candidates without stopping early."
            )
    return [(0 if entry.get("known_source") else len(entry.get("tries") or []), item) for entry, item in out]


def max_tries(state: dict[str, Any]) -> int:
    return int(state.get("policy", {}).get("max_tries", 3))


def tried_out(state: dict[str, Any]) -> list[str]:
    """Gaps that have had every try and wait for the owner to retire or replace them."""
    return [item.get("slot_id") or f"tier2:{item['language_id']}"
            for n, item in searchable_gaps(state, "tier1") if n >= max_tries(state)]


def pick_next(state: dict[str, Any], requested_tier: str) -> dict[str, Any]:
    """The open gap with the fewest failed tries; ties go 1.a -> 1.b -> 2. Spills over to Tier 4 when none is left."""
    if requested_tier == "auto":
        return preview_next_auto(state)
    if requested_tier in ("tier1", "tier2"):
        gaps = [(n, item) for n, item in searchable_gaps(state, requested_tier) if n < max_tries(state)]
        if gaps:
            return min(gaps, key=lambda pair: pair[0])[1]  # min() keeps the order above among equals
        return {**pick_next(state, "tier4"), "requested_tier": requested_tier, "rolled_over": True}

    if requested_tier == "tier3":
        priorities = state["tier3"]["priority_regions"] or ["Sub-Saharan Africa", "Central Asia", "Oceania"]
        _, item = _select_tier3_region(state, priorities, requested_tier)
        return item

    # tier4
    tracks = (state.get("tier4") or {}).get("tracks") or DEFAULT_TIER4_TRACKS
    _, item = _select_tier4_track(state, tracks, requested_tier)
    return item


def next_cloud_eow(state: dict[str, Any], provider: str, limit: int = 20) -> list[dict[str, Any]]:
    """Prioritize unscored extension strata for Claude or Codex EOW sweeps.

    Priority order:
      1. Weak-Gemini strata (gemini_nes < 0.70), worst Gemini score first.
      2. Tier 1.a, then Tier 1.b, then Tier 2, then Tier 3.
      3. Lower Gemini NES first as tie-breaker.
    """
    reader_key = "claude" if provider == "claude" else "codex_sol"
    tier_rank = {"1.a": 0, "1.b": 1, "2": 2, "3": 3}
    assignments = state["stratum_assignments"]
    candidates = []
    for st, info in state["_live_strata"].items():
        if info["origin"] != "ext":
            continue
        sc = state["_scores"].get(st, {})
        if reader_key in sc:
            continue
        g = best_gemini_score(sc)
        asn = assignments.get(st, {})
        tier = asn.get("tier", "3")
        is_weak = g is not None and g < 0.70
        candidates.append({
            "stratum": st,
            "tier": tier,
            "language": asn.get("language_name") or info["language"],
            "script": info["script"],
            "pages": info["pages"],
            "gemini_nes": g,
            "weak_gemini": is_weak,
            "priority_key": (
                0 if is_weak else 1,
                tier_rank.get(tier, 4),
                g if g is not None else 1.5,
                st,
            ),
        })
    candidates.sort(key=lambda x: x["priority_key"])
    for c in candidates:
        c.pop("priority_key", None)
    return candidates[:limit]


def load_finds(path: pathlib.Path = DEFAULT_FINDS) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_finds(path: pathlib.Path, finds: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in finds), encoding="utf-8")


def record_find(path: pathlib.Path, fields: dict[str, Any], today: str) -> str:
    """Append one open find. The id comes from the URL, so two sessions cannot hand out the same one."""
    required = (*FIND_FIELDS, *FIND_TESTS)
    missing = [k for k in required if not str(fields.get(k) or "").strip()]
    unknown = sorted(set(fields) - set(required) - {"blocked_by"})
    if missing or unknown:
        raise SystemExit(f"A find needs {', '.join(missing) or 'no other fields'}; unknown: {unknown}")
    url = str(fields["url"]).strip()
    for old in load_finds(path):
        if old.get("url") == url:
            raise SystemExit(f"Already recorded as {old.get('id')} ({old.get('status')}): {url}")
    find_id = "F-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    row = {"id": find_id, "date": today, **{k: fields[k] for k in required}, "status": "open"}
    if str(fields.get("blocked_by") or "").strip():
        row["blocked_by"] = fields["blocked_by"]
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return find_id


def close_find(path: pathlib.Path, find_id: str, status: str, reason: str, stratum: str) -> None:
    if status == "frozen" and not stratum.strip():
        raise SystemExit("--status frozen needs --stratum")
    if status == "rejected" and not reason.strip():
        raise SystemExit("--status rejected needs --reason")
    if status not in ("frozen", "rejected"):
        raise SystemExit("--status must be frozen or rejected")
    finds = load_finds(path)
    matches = [f for f in finds if f.get("id") == find_id]
    if not matches:
        raise SystemExit(f"No such find: {find_id}")
    matches[0]["status"] = status
    if stratum.strip():
        matches[0]["stratum"] = stratum.strip()
    if reason.strip():
        matches[0]["reason"] = reason.strip()
    _write_finds(path, finds)


def audit_finds(path: pathlib.Path, live: Any) -> list[str]:
    try:
        finds = load_finds(path)
    except ValueError as exc:
        return [f"{path.name} has a line that is not JSON: {exc}"]
    errors: list[str] = []
    ids: set[str] = set()
    urls: set[str] = set()
    for i, find in enumerate(finds, 1):
        name = find.get("id") or f"{path.name} line {i}"
        needed = ("id", "date", *FIND_FIELDS, *(FIND_TESTS if find.get("status") == "open" else ()))
        missing = [k for k in needed if not str(find.get(k) or "").strip()]
        if missing:
            errors.append(f"Find {name} is missing {', '.join(missing)}")
        if find.get("id") in ids or find.get("url") in urls:
            errors.append(f"Find {name} repeats an id or URL")
        ids.add(find.get("id"))
        urls.add(find.get("url"))
        status = find.get("status")
        if status not in ("open", "frozen", "rejected"):
            errors.append(f"Find {name} status must be open, frozen or rejected")
        elif status == "frozen" and find.get("stratum") not in live:
            errors.append(f"Find {name} is frozen but names no live stratum")
        elif status == "rejected" and not str(find.get("reason") or "").strip():
            errors.append(f"Find {name} is rejected without a reason")
    return errors


def format_finds(finds: list[dict[str, Any]], include_blocked: bool = False) -> str:
    opened = [f for f in finds if f.get("status") == "open"]
    blocked = [f for f in opened if f.get("blocked_by")]
    shown = opened if include_blocked else [f for f in opened if not f.get("blocked_by")]
    lines = [f"Off-list finds, good sources with no open gap ({len(shown)} shown; "
             f"{len(blocked)} of {len(opened)} open wait on an owner rule):"]
    for f in shown:
        lines.append(f"  {f['id']} [{f['language']}; {f['modality']}; {f['period']}] {f['what']}")
        lines.append(f"      {f['url']}")
        lines.append(f"      nearest: {f.get('nearest_covered')}; differs: {f.get('how_it_differs')}")
        lines.append(f"      unchecked: {f['unchecked']}")
        if f.get("blocked_by"):
            lines.append(f"      BLOCKED: {f['blocked_by']}")
    return "\n".join(lines)


def audit_plan(
    plan_path: pathlib.Path = DEFAULT_PLAN,
    bench_dir: pathlib.Path = DEFAULT_BENCH_DIR,
    clickthroughs_dir: pathlib.Path = DEFAULT_CLICKTHROUGHS_DIR,
    finds_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    live = load_manifests(bench_dir)
    assignments = plan.get("stratum_assignments", {})
    errors: list[str] = []
    warnings: list[str] = []

    missing = sorted(set(live) - set(assignments))
    extra = sorted(set(assignments) - set(live))
    if missing:
        errors.append(f"Unmapped live strata missing from bench_coverage_plan.json: {missing}")
    if extra:
        errors.append(f"Ghost/unknown strata in bench_coverage_plan.json not in live manifests: {extra}")

    withdrawn = set(plan.get("policy", {}).get("exclusions", {}).get("withdrawn_strata", []))
    reappeared = sorted(withdrawn & set(live))
    if reappeared:
        errors.append(f"Withdrawn strata reappeared in live manifests: {reappeared}")

    holders = [(sl["slot_id"], sl) for lang in plan["tier1"]["languages"] for sl in lang["slots"]]
    holders += [(f"tier2:{e['id']}", e) for key in ("top_40_languages", "un_national_languages") for e in plan["tier2"][key]]
    def filled(note: Any, *keys: str) -> bool:
        return isinstance(note, dict) and all(str(note.get(k) or "").strip() for k in keys)

    active = {name for name, _ in holders}
    for i, gone in enumerate(plan.get("retired_gaps", [])):
        if not filled(gone, "id", "title", "date", "reason", "replaced_by") or not isinstance(gone.get("tries"), list):
            errors.append(f"retired_gaps[{i}] needs id, title, date, reason, replaced_by and its tries")
        elif gone["id"] in active:
            errors.append(f"{gone['id']} is both retired and in the plan")
    for name, entry in holders:
        if not isinstance(entry.get("tries", []), list) or not all(filled(t, "date", "reason", "reopen") for t in tries_of(entry)):
            errors.append(f"{name} tries needs a list of entries, each with date, reason and reopen")
        if "set_aside" in entry:
            warnings.append(f"{name} still uses set_aside, which counts as one try; record it with --record-try instead")
        if "known_source" in entry and not filled(entry["known_source"], "date", "url", "evidence"):
            errors.append(f"{name} known_source needs date, url and evidence")
        if "handed_off" not in entry:
            continue
        ids = entry["handed_off"]
        if not (isinstance(ids, list) and ids and all(isinstance(i, str) for i in ids)):
            errors.append(f"{name} handed_off needs a list of click-through lead ids")
            continue
        for lead_id in ids:
            if load_lead(clickthroughs_dir, lead_id) is None:
                errors.append(f"{name} handed_off names a missing or unreadable click-through lead: {lead_id}")

    if "region_tries" in plan["tier3"]:
        rt = plan["tier3"]["region_tries"]
        t3_priorities = set(plan["tier3"].get("priority_regions") or ["Sub-Saharan Africa", "Central Asia", "Oceania"])
        if not isinstance(rt, dict):
            errors.append("tier3.region_tries must be a dict mapping priority region to a list of tries")
        else:
            for region, tries in rt.items():
                if region not in t3_priorities:
                    warnings.append(f"tier3:{region} region_tries names a region outside priority_regions")
                if not isinstance(tries, list) or not all(filled(t, "date", "reason", "reopen") for t in tries):
                    errors.append(f"tier3:{region} tries needs a list of entries, each with date, reason and reopen")

    seen_ids: set[str] = set()
    for lang in plan["tier1"]["languages"]:
        lid = lang["id"]
        if lid in seen_ids:
            errors.append(f"Duplicate Tier 1 language id: {lid}")
        seen_ids.add(lid)
        for sl in lang["slots"]:
            for st in sl.get("strata", []):
                if st not in live:
                    warnings.append(f"Slot {sl['slot_id']} references non-live stratum {st}")

    ranks = [e["rank"] for e in plan["tier2"]["top_40_languages"]]
    if len(ranks) != 40 or sorted(ranks) != list(range(1, 41)):
        errors.append(f"Top-40 list ranks invalid (count={len(ranks)})")

    t1_ids = {l["id"] for l in plan["tier1"]["languages"]}
    un_ids = [u["id"] for u in plan["tier2"]["un_national_languages"]]
    if len(un_ids) != len(set(un_ids)):
        errors.append("Duplicate id in tier2.un_national_languages")
    dup_un = sorted(set(un_ids) & t1_ids)
    if dup_un:
        errors.append(f"UN national languages duplicate Tier 1 ids: {dup_un}")

    if finds_path is None and plan_path == DEFAULT_PLAN:
        finds_path = DEFAULT_FINDS
    if finds_path is not None:
        errors.extend(audit_finds(finds_path, live))

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "live_strata": len(live),
        "assigned_strata": len(assignments),
    }


def format_summary(state: dict[str, Any]) -> str:
    t = state["totals"]
    s1a = state["tier1"]["summary"]["1.a"]
    s1b = state["tier1"]["summary"]["1.b"]
    t2 = state["tier2"]
    t3 = state["tier3"]
    lines = [
        "ArchiveOCRBench Coverage Progress",
        f"  Live strata: {t['live_strata']} ({t['base_strata']} base + {t['ext_strata']} ext)",
        f"  Scoring: Gemini={t['gemini_scored']}  Codex-Sol={t['codex_sol_scored']}  Claude={t['claude_scored']}  Local(any)={t['local_any_scored']}",
        f"  Tier 1.a (core):      {s1a['complete']}/{s1a['total']} languages complete | {s1a['covered_slots']}/{s1a['total_slots']} slots covered",
        f"  Tier 1.b (secondary): {s1b['complete']}/{s1b['total']} languages complete | {s1b['covered_slots']}/{s1b['total_slots']} slots covered",
        f"  Tier 2 Top-40:        {t2['top_40_covered']}/{t2['top_40_total']}",
        f"  Tier 2 UN National:   {t2['un_national_covered']}/{t2['un_national_total']}",
        f"  Tier 3 Breadth:       {t3['unique_languages']} langs, "
        f"{t3['distinct_countries']} countries, {t3['distinct_regions']} regions, "
        f"{t3['distinct_scripts']} scripts ({t3['distinct_scripts_outside_t1_t2']} outside T1/T2)",
    ]
    return "\n".join(lines)


def record_try(plan_path: pathlib.Path, gap: str, reason: str, reopen: str, today: str) -> int:
    """Append one failed search to a gap or Tier 3 priority region under an exclusive plan lock and return its try count."""
    if not reason.strip() or not reopen.strip():
        raise SystemExit("--record-try needs --reason (what was searched) and --reopen (what would settle it).")
    with _plan_lock(plan_path):
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        note = {"date": today, "reason": reason.strip(), "reopen": reopen.strip()}
        if gap.startswith("tier3:"):
            region = gap[len("tier3:"):]
            priorities = plan["tier3"].get("priority_regions") or ["Sub-Saharan Africa", "Central Asia", "Oceania"]
            if region not in priorities:
                raise SystemExit(
                    f"No Tier 3 priority region {region!r}; expected one of: {', '.join(priorities)}."
                )
            region_tries = plan["tier3"].setdefault("region_tries", {})
            region_tries.setdefault(region, []).append(note)
            _atomic_write_text(plan_path, json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
            return len(region_tries[region])
        if gap.startswith("tier4:"):
            track_id = gap[len("tier4:"):]
            tracks = (plan.get("tier4") or {}).get("tracks") or DEFAULT_TIER4_TRACKS
            valid_ids = [str(tr["id"]) for tr in tracks]
            if track_id not in valid_ids:
                raise SystemExit(
                    f"No Tier 4 track {track_id!r}; expected one of: {', '.join(valid_ids)}."
                )
            t4 = plan.setdefault("tier4", {"tracks": list(DEFAULT_TIER4_TRACKS)})
            track_tries = t4.setdefault("track_tries", {})
            track_tries.setdefault(track_id, []).append(note)
            _atomic_write_text(plan_path, json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
            return len(track_tries[track_id])
        entries = {sl["slot_id"]: sl for lang in plan["tier1"]["languages"] for sl in lang["slots"]}
        entries.update({f"tier2:{e['id']}": e for key in ("top_40_languages", "un_national_languages") for e in plan["tier2"][key]})
        if gap not in entries:
            raise SystemExit(f"No gap {gap!r}: give a Tier 1 slot id, tier2:<language id>, tier3:<region>, or tier4:<track>.")
        entries[gap].setdefault("tries", []).append(note)
        _atomic_write_text(plan_path, json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
        return len(tries_of(entries[gap]))


def format_language(state: dict[str, Any], query: str) -> str:
    q = query.strip().lower()
    matches = [l for l in state["tier1"]["languages"] if l["id"].lower() == q or q in l["name"].lower()]
    if not matches:
        return f"No Tier 1 language matching {query!r}."
    lang = matches[0]
    lines = [
        f"{lang['name']} [{lang['id']}] — Tier {lang['tier']} ({lang['subgroup']})",
        f"  Status: {'COMPLETE' if lang['complete'] else 'IN PROGRESS'} ({lang['covered_slots']}/{lang['total_slots']} slots covered)",
        f"  Scripts: {', '.join(lang['scripts'])} | Regions: {', '.join(lang['regions'])}",
        f"  Strategy: {lang['material_strategy']}",
    ]
    if lang.get("headroom_note"):
        lines.append(f"  Headroom: {lang['headroom_note']}")
    lines.append("  Slots:")
    for sl in lang["slots"]:
        st_str = ", ".join(
            f"{d['stratum']}(G={d['gemini_nes'] if d['gemini_nes'] is not None else '-'},L={d['local_readers']})"
            for d in sl["strata"]
        ) or "OPEN"
        lines.append(f"    [{sl['status']:9s}] {sl['slot_id']} ({sl['modality']}, {sl['script']}, {sl['period']}): {sl['title']} -> {st_str}")
        if sl["status"] == "open" and sl.get("lead"):
            lines.append(f"                lead: {sl['lead']}")
        known = sl.get("known_source")
        if known:
            lines.append(f"                known source {known.get('date')}: {known.get('url')}")
            lines.append(f"                evidence: {known.get('evidence')}")
        for lead_id, lead_status in (sl.get("held") or {}).items():
            lines.append(f"                temporarily filled: click-through lead {lead_id} is {lead_status}")
        for n, note in enumerate(sl.get("tries") or [], 1):
            lines.append(f"                try {n}, {note.get('date')}: {note.get('reason')}")
            lines.append(f"                would settle it: {note.get('reopen')}")
    return "\n".join(lines)


def load_ai_index_hints(
    targets_path: pathlib.Path = DEFAULT_AI_TARGETS,
    meta_path: pathlib.Path = DEFAULT_AI_META,
) -> dict[str, Any] | None:
    """Load ArchiveOCR-Index v1.0 acquisition shortfalls separately from build_state.

    Returns None when targets_path is absent so callers without sidecar metadata
    keep working unchanged.
    """
    if not targets_path.exists():
        return None
    try:
        targets = json.loads(targets_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(targets, dict) or not isinstance(targets.get("categories"), dict):
        return None

    categories: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    for cid, info in targets["categories"].items():
        if not isinstance(info, dict):
            continue
        row = {
            "category_id": cid,
            "label": info.get("label", cid),
            "status": info.get("category_status", "unknown"),
            "conditional": bool(info.get("conditional", False)),
            "capped_clusters": int(info.get("eligible_clusters_10plus_pages_capped_by_script", 0)),
            "target_clusters": int(info.get("target_clusters", 0)),
            "normal_minimum": int(info.get("normal_minimum", 0)),
            "hard_floor": int(info.get("hard_floor", 0)),
            "pending_clusters_10plus_pages": int(info.get("pending_clusters_10plus_pages", 0)),
            "shortfall_to_target": int(info.get("shortfall_to_target", 0)),
            "shortfall_to_normal_min": int(info.get("shortfall_to_normal_min", 0)),
            "shortfall_to_hard_floor": int(info.get("shortfall_to_hard_floor", 0)),
            "meets_difficulty_floors": bool(info.get("meets_difficulty_floors", False)),
            "difficulty_pending_clusters_10plus_pages": int(
                info.get("difficulty_pending_clusters_10plus_pages", 0)
            ),
        }
        categories.append(row)
        by_id[cid] = row

    categories.sort(
        key=lambda r: (
            -r["shortfall_to_hard_floor"],
            -r["shortfall_to_normal_min"],
            -r["shortfall_to_target"],
            r["category_id"],
        )
    )

    marginalia_flagged = 0
    marginalia_pending = 0
    mixed_print_hw_flagged = 0
    mixed_script_total = 0
    mixed_script_10p_eligible = 0
    bilingual_multi_pair_total = 0
    meta_loaded = False
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = None
        if isinstance(meta, dict) and isinstance(meta.get("clusters"), dict):
            meta_loaded = True
            for cl in meta["clusters"].values():
                if not isinstance(cl, dict):
                    continue
                flags = cl.get("convention_flags") or {}
                if cl.get("has_marginalia") is True or flags.get("include_marginalia") is True:
                    marginalia_flagged += 1
                if cl.get("has_mixed_print_hw") is True:
                    mixed_print_hw_flagged += 1
                if cl.get("convention_flags_status") == "pending_audit":
                    marginalia_pending += 1
                pairs = cl.get("fineweb2_pairs") or []
                if isinstance(pairs, list):
                    if len(pairs) > 1:
                        bilingual_multi_pair_total += 1
                    scripts = {
                        str(p).rsplit("_", 1)[-1]
                        for p in pairs
                        if isinstance(p, str) and "_" in p
                    }
                    if len(scripts) > 1:
                        mixed_script_total += 1
                        elig = cl.get("eligibility") or {}
                        if elig.get("status") == "eligible" and int(cl.get("page_count") or 0) >= 10:
                            mixed_script_10p_eligible += 1

    deg = by_id.get("2_degraded_microfilm")
    tbl = by_id.get("3_tables_ledgers")
    m7 = by_id.get("7_marginalia_mixed_layout")
    priority_gaps = {
        "degraded_microfilm": {
            "status": deg["status"] if deg else "missing",
            "capped_clusters": deg["capped_clusters"] if deg else 0,
            "target_clusters": deg["target_clusters"] if deg else 0,
            "shortfall_to_hard_floor": deg["shortfall_to_hard_floor"] if deg else None,
            "shortfall_to_normal_min": deg["shortfall_to_normal_min"] if deg else None,
            "shortfall_to_target": deg["shortfall_to_target"] if deg else None,
            "pending_clusters_10plus_pages": deg["pending_clusters_10plus_pages"] if deg else 0,
        },
        "tables_ledgers": {
            "status": tbl["status"] if tbl else "missing",
            "capped_clusters": tbl["capped_clusters"] if tbl else 0,
            "target_clusters": tbl["target_clusters"] if tbl else 0,
            "shortfall_to_hard_floor": tbl["shortfall_to_hard_floor"] if tbl else None,
            "shortfall_to_normal_min": tbl["shortfall_to_normal_min"] if tbl else None,
            "shortfall_to_target": tbl["shortfall_to_target"] if tbl else None,
            "pending_clusters_10plus_pages": tbl["pending_clusters_10plus_pages"] if tbl else 0,
        },
        "marginalia_mixed_layout": {
            "status": m7["status"] if m7 else "missing",
            "capped_clusters": m7["capped_clusters"] if m7 else 0,
            "target_clusters": m7["target_clusters"] if m7 else 0,
            "shortfall_to_hard_floor": m7["shortfall_to_hard_floor"] if m7 else None,
            "shortfall_to_normal_min": m7["shortfall_to_normal_min"] if m7 else None,
            "shortfall_to_target": m7["shortfall_to_target"] if m7 else None,
            "pending_clusters_10plus_pages": m7["pending_clusters_10plus_pages"] if m7 else 0,
        },
        "marginalia_commentaries": {
            "status": (
                "sidecar_missing"
                if not meta_loaded
                else ("tracked" if marginalia_flagged > 0 else "pending_audit")
            ),
            "flagged_clusters": marginalia_flagged if meta_loaded else None,
            "pending_audit_clusters": marginalia_pending if meta_loaded else None,
        },
        "typed_with_handwritten_edits": {
            "status": "sidecar_missing" if not meta_loaded else "tracked",
            "tagged_clusters": mixed_print_hw_flagged if meta_loaded else None,
            "note": "Tracked via has_mixed_print_hw in strata_index_meta.json (Category 7 diagnostic).",
        },
        "mixed_script": {
            "status": "sidecar_missing" if not meta_loaded else "tracked",
            "clusters_total": mixed_script_total if meta_loaded else None,
            "eligible_10plus_pages": mixed_script_10p_eligible if meta_loaded else None,
            "bilingual_multi_pair_clusters": bilingual_multi_pair_total if meta_loaded else None,
        },
    }

    return {
        "schema_version": targets.get("schema_version"),
        "source": str(targets_path.name),
        "meta_source": str(meta_path.name) if meta_loaded else None,
        "categories": categories,
        "priority_gaps": priority_gaps,
    }


def format_ai_index_hints(hints: dict[str, Any]) -> str:
    """Format ArchiveOCR-Index v1.0 acquisition hints as a separate text block."""
    lines = [
        "ArchiveOCR-Index v1.0 Acquisition Hints (separate from build_state / public site):",
    ]
    for c in hints.get("categories", []):
        sf = (
            f"shortfall target={c['shortfall_to_target']}"
            f" min={c['shortfall_to_normal_min']}"
            f" floor={c['shortfall_to_hard_floor']}"
        )
        pending = f" pending_10p={c['pending_clusters_10plus_pages']}" if c["pending_clusters_10plus_pages"] else ""
        diff = ""
        if not c["meets_difficulty_floors"] and c["difficulty_pending_clusters_10plus_pages"]:
            diff = f" diff_pending={c['difficulty_pending_clusters_10plus_pages']}"
        lines.append(
            f"  [{c['status']:16s}] {c['label']}: "
            f"{c['capped_clusters']}/{c['target_clusters']} capped-10p "
            f"({sf}{pending}{diff})"
        )

    pg = hints.get("priority_gaps", {})
    lines.append("  Priority coverage gaps:")
    deg = pg.get("degraded_microfilm", {})
    lines.append(
        f"    - degraded/microfilm: {deg.get('status')} "
        f"({deg.get('capped_clusters', 0)}/{deg.get('target_clusters', 0)} capped-10p, "
        f"shortfall floor={deg.get('shortfall_to_hard_floor')}, "
        f"pending_10p={deg.get('pending_clusters_10plus_pages', 0)})"
    )
    tbl = pg.get("tables_ledgers", {})
    lines.append(
        f"    - Tables & Ledgers: {tbl.get('status')} "
        f"({tbl.get('capped_clusters', 0)}/{tbl.get('target_clusters', 0)} capped-10p, "
        f"shortfall floor={tbl.get('shortfall_to_hard_floor')})"
    )
    m7 = pg.get("marginalia_mixed_layout", {})
    if m7:
        lines.append(
            f"    - Marginalia & Mixed Print+HW (Cat 7): {m7.get('status')} "
            f"({m7.get('capped_clusters', 0)}/{m7.get('target_clusters', 0)} capped-10p, "
            f"shortfall floor={m7.get('shortfall_to_hard_floor')})"
        )
    marg = pg.get("marginalia_commentaries", {})
    if marg.get("status") == "sidecar_missing":
        lines.append("    - marginalia/commentaries: sidecar_missing")
    else:
        lines.append(
            f"    - marginalia/commentaries: {marg.get('status')} "
            f"(flagged={marg.get('flagged_clusters')}, pending_audit={marg.get('pending_audit_clusters')})"
        )
    typed = pg.get("typed_with_handwritten_edits", {})
    lines.append(
        f"    - typed-with-handwritten-edits / mixed print+hw: {typed.get('status')} "
        f"(tagged={typed.get('tagged_clusters')}; {typed.get('note', '')})"
    )
    mx = pg.get("mixed_script", {})
    if mx.get("status") == "sidecar_missing":
        lines.append("    - mixed-script: sidecar_missing")
    else:
        lines.append(
            f"    - mixed-script: {mx.get('clusters_total')} clusters "
            f"({mx.get('eligible_10plus_pages')} eligible-10p; "
            f"{mx.get('bilingual_multi_pair_clusters')} bilingual multi-pair total)"
        )
    return "\n".join(lines)


def load_ready_downloaded_leads(
    clickthroughs_dir: pathlib.Path = DEFAULT_CLICKTHROUGHS_DIR,
    cache_dir: pathlib.Path = DEFAULT_CLICKTHROUGHS_CACHE,
    live_strata: dict[str, Any] | set[str] | None = None,
) -> list[dict[str, Any]]:
    """Scan clickthrough lead JSONs for status=='downloaded' with cached local files ready to freeze.

    Skips leads marked triage_bucket == 'drop' or whose stratum is already frozen in live_strata.
    """
    if not clickthroughs_dir.is_dir():
        return []
    frozen = set(live_strata) if live_strata else set()
    bucket_rank = {"ready": 0, "quick_win": 1, "needs_alignment": 2, "needs_extraction": 2, "needs_pair": 3}
    leads: list[dict[str, Any]] = []
    for path in sorted(clickthroughs_dir.glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(doc, dict):
            continue
        if str(doc.get("status") or "").strip().lower() != "downloaded":
            continue
        triage_obj = doc.get("triage") if isinstance(doc.get("triage"), dict) else {}
        bucket = str(triage_obj.get("bucket") or doc.get("triage_bucket") or "").strip().lower()
        if bucket in ("drop", "already_frozen"):
            continue
        stratum = str(doc.get("stratum") or "").strip()
        frozen_stratum = str(doc.get("frozen_stratum") or "").strip()
        if (stratum and stratum in frozen) or (frozen_stratum and frozen_stratum in frozen):
            continue
        lead_id = str(doc.get("id") or path.stem).strip()
        lead_cache = cache_dir / lead_id
        cached_files = (
            [p for p in lead_cache.rglob("*") if p.is_file() and not p.name.startswith(".")]
            if lead_cache.is_dir()
            else []
        )
        if not cached_files:
            continue
        leads.append({
            "id": lead_id,
            "file": path.name,
            "title": doc.get("title") or "",
            "language_script": doc.get("language_script") or "",
            "stratum": stratum,
            "triage_bucket": bucket,
            "added_by": doc.get("added_by") or "",
            "cache_dir": str(lead_cache),
            "cached_files_count": len(cached_files),
        })
    leads.sort(key=lambda item: (bucket_rank.get(str(item.get("triage_bucket") or "").lower(), 5), item["id"]))
    return leads


def format_ready_downloaded_leads(leads: list[dict[str, Any]], limit: int = 12) -> str:
    """Format ready downloaded clickthrough leads for the top of --next output."""
    if not leads:
        return ""
    blocked = [item["id"] for item in leads if item.get("triage_bucket") == "needs_pair"]
    leads = [item for item in leads if item.get("triage_bucket") != "needs_pair"]
    blocked_line = f"Downloaded but blocked on a scan/text pair (not ready): {', '.join(blocked)}"
    if not leads:
        return blocked_line
    lines = [
        f"Ready Downloaded Click-Through Leads ({len(leads)} ready locally — drain 2-3 per session before web hunting):",
    ]
    for item in leads[:limit]:
        bucket = f"[{item['triage_bucket']}] " if item.get("triage_bucket") else ""
        lang = item.get("language_script") or "unspecified"
        lines.append(
            f"  - {item['id']} {bucket}({lang}; {item['cached_files_count']} file(s) in {item['cache_dir']})"
        )
        if item.get("title"):
            lines.append(f"    {item['title']}")
    if len(leads) > limit:
        lines.append(f"  ... and {len(leads) - limit} more (pass --json for full list)")
    if blocked:
        lines.append(blocked_line)
    return "\n".join(lines)


def load_requested_leads(
    clickthroughs_dir: pathlib.Path = DEFAULT_CLICKTHROUGHS_DIR, today: datetime.date | None = None
) -> list[dict[str, Any]]:
    """Leads whose scans or books are on order from a library (status=='requested'), so nobody hunts for them.

    A request is overdue REQUEST_OVERDUE_DAYS after its expected date, or after it was placed if no date was given.
    """
    today = today or datetime.date.today()
    leads: list[dict[str, Any]] = []
    for path in sorted(clickthroughs_dir.glob("*.json")) if clickthroughs_dir.is_dir() else []:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(doc, dict) or str(doc.get("status") or "").strip().lower() != "requested":
            continue
        req = doc.get("request") if isinstance(doc.get("request"), dict) else {}
        try:
            due = datetime.date.fromisoformat(str(req.get("expected") or req.get("placed")))
            overdue = today > due + datetime.timedelta(days=REQUEST_OVERDUE_DAYS)
        except ValueError:
            overdue = True  # an undated request must be looked at, not waited on forever
        leads.append({
            "id": str(doc.get("id") or path.stem),
            "title": doc.get("title") or "",
            "language_script": doc.get("language_script") or "",
            "numbers": req.get("numbers") or [],
            "route": req.get("route") or "",
            "expected": req.get("expected"),
            "overdue": overdue,
        })
    return leads


def format_requested_leads(leads: list[dict[str, Any]]) -> str:
    if not leads:
        return ""
    lines = [f"Already Requested From A Library ({len(leads)}; do not hunt for these works; a ready source met in an archive-wide batch is still welcome):"]
    for item in leads:
        when = f"expected {item['expected']}" if item["expected"] else "no delivery date"
        late = "; OVERDUE, ask the owner to check it" if item["overdue"] else ""
        lines.append(f"  - {item['id']} ({item['language_script']}; {item['route']} #{', #'.join(item['numbers'])}; {when}{late})")
    return "\n".join(lines)


def public_state(state: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in state.items() if not k.startswith("_")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=pathlib.Path, default=None)
    parser.add_argument("--bench-dir", type=pathlib.Path, default=None)
    parser.add_argument("--ai-targets", type=pathlib.Path, default=DEFAULT_AI_TARGETS)
    parser.add_argument("--ai-meta", type=pathlib.Path, default=DEFAULT_AI_META)
    parser.add_argument("--clickthroughs-dir", type=pathlib.Path, default=None)
    parser.add_argument("--clickthroughs-cache", type=pathlib.Path, default=DEFAULT_CLICKTHROUGHS_CACHE)
    parser.add_argument("--state-dir", type=pathlib.Path, default=None)
    parser.add_argument("--ledger", type=pathlib.Path, default=None)
    parser.add_argument("--effort-log", type=pathlib.Path, default=None)
    parser.add_argument("--leases-dir", type=pathlib.Path, default=None)
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--language", type=str)
    parser.add_argument("--next", dest="next_tier", choices=["tier1", "tier2", "tier3", "tier4", "auto"])
    parser.add_argument("--claim", metavar="WORKER_TAG")
    parser.add_argument("--release-lease", metavar="WORKER_TAG")
    parser.add_argument("--lease-token", default=None)
    parser.add_argument("--effort-status", action="store_true")
    parser.add_argument("--record-try", metavar="GAP")
    parser.add_argument("--reason", default="")
    parser.add_argument("--reopen", default="")
    parser.add_argument("--substitute-gap", metavar="OLD_SLOT_ID")
    parser.add_argument("--new-slot-id", default="")
    parser.add_argument("--title", default="")
    parser.add_argument("--modality", choices=["handwriting", "type"], default=None)
    parser.add_argument("--script", default="")
    parser.add_argument("--period", default="")
    parser.add_argument("--format-note", default="")
    parser.add_argument("--lead", default="")
    parser.add_argument("--distinct-from", default="")
    parser.add_argument("--from-find", default="")
    parser.add_argument("--finds-file", type=pathlib.Path, default=DEFAULT_FINDS)
    parser.add_argument("--finds", action="store_true")
    parser.add_argument("--record-find", metavar="JSON")
    parser.add_argument("--close-find", metavar="ID")
    parser.add_argument("--status", default="")
    parser.add_argument("--stratum", default="")
    parser.add_argument("--next-cloud-eow", choices=["claude", "codex"])
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    explicit_plan = args.plan is not None
    explicit_bench = args.bench_dir is not None
    explicit_clickthroughs = args.clickthroughs_dir is not None
    args.plan = args.plan if explicit_plan else DEFAULT_PLAN
    args.bench_dir = args.bench_dir if explicit_bench else DEFAULT_BENCH_DIR
    args.clickthroughs_dir = args.clickthroughs_dir if explicit_clickthroughs else DEFAULT_CLICKTHROUGHS_DIR

    if args.audit:
        finds_path = None if args.finds_file == DEFAULT_FINDS else args.finds_file
        res = audit_plan(args.plan, args.bench_dir, args.clickthroughs_dir, finds_path)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"Audit: {'OK' if res['ok'] else 'FAILED'} (live={res['live_strata']}, assigned={res['assigned_strata']})")
            for e in res["errors"]:
                print(f"  ERROR: {e}")
            for w in res["warnings"]:
                print(f"  WARN: {w}")
        return 0 if res["ok"] else 1

    if args.release_lease:
        released = release_lease(
            args.release_lease,
            leases_dir=args.leases_dir,
            state_dir=args.state_dir,
            lease_token=args.lease_token,
        )
        if args.json:
            print(json.dumps({
                "worker_tag": args.release_lease,
                **({"lease_token": args.lease_token} if args.lease_token is not None else {}),
                "released": released,
            }, indent=2, ensure_ascii=False))
        elif released:
            print(f"Released {len(released)} lease(s) for {args.release_lease}: {', '.join(released)}")
        else:
            print(f"No active lease for {args.release_lease}")
        return 0

    if args.record_try:
        count = record_try(args.plan, args.record_try, args.reason, args.reopen, datetime.date.today().isoformat())
        print(f"{args.record_try}: {count} failed {'try' if count == 1 else 'tries'} recorded")
        return 0

    if args.substitute_gap:
        res = substitute_gap(
            args.plan,
            args.bench_dir,
            args.finds_file,
            args.substitute_gap,
            new_slot_id=args.new_slot_id,
            title=args.title,
            modality=args.modality or "",
            script=args.script,
            period=args.period,
            format_note=args.format_note,
            lead=args.lead,
            distinct_from=args.distinct_from,
            reason=args.reason,
            from_find=args.from_find,
            today=datetime.date.today().isoformat(),
            clickthroughs_dir=args.clickthroughs_dir,
        )
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            extra = f", source_find={res['source_find']}" if res.get("source_find") else ""
            print(
                f"Substituted {res['retired_id']} -> {res['new_slot_id']} in {res['language_id']} "
                f"(slots={res['slot_count']}{extra}, audit=OK)"
            )
        return 0

    if args.record_find:
        try:
            fields = json.loads(args.record_find)
        except ValueError as exc:
            raise SystemExit(f"--record-find takes one JSON object: {exc}")
        if not isinstance(fields, dict):
            raise SystemExit("--record-find takes one JSON object")
        print(record_find(args.finds_file, fields, datetime.date.today().isoformat()))
        return 0

    if args.close_find:
        close_find(args.finds_file, args.close_find, args.status, args.reason, args.stratum)
        print(f"{args.close_find}: {args.status}")
        return 0

    if args.finds:
        finds = load_finds(args.finds_file)
        if args.json:
            print(json.dumps([f for f in finds if f.get("status") == "open"], indent=2, ensure_ascii=False))
        else:
            print(format_finds(finds, include_blocked=True))
        return 0

    if args.claim:
        auth_plan, auth_bench, auth_ct = _authoritative_paths(
            args.plan,
            args.bench_dir,
            args.clickthroughs_dir,
            explicit_plan=explicit_plan,
            explicit_bench=explicit_bench,
            explicit_clickthroughs=explicit_clickthroughs,
        )
        nxt = claim_next(
            None,
            args.claim,
            plan_path=auth_plan,
            bench_dir=auth_bench,
            clickthroughs_dir=auth_ct,
            clickthroughs_cache=args.clickthroughs_cache,
            state_dir=args.state_dir,
            ledger_path=args.ledger,
            effort_log_path=args.effort_log,
            leases_dir=args.leases_dir,
        )
        state = build_state(auth_plan, auth_bench, auth_ct)
        effort_status: dict[str, Any] | None = nxt.get("effort_status") or build_effort_status(
            state,
            state_dir=args.state_dir,
            ledger_path=args.ledger,
            effort_log_path=args.effort_log,
            leases_dir=args.leases_dir,
            prune_leases=False,
        )
        hints = load_ai_index_hints(args.ai_targets, args.ai_meta)
        if nxt.get("selected_kind") == "ready_lead" and nxt.get("ready_lead"):
            ready_leads = [nxt["ready_lead"]]
        else:
            all_ready = load_ready_downloaded_leads(
                auth_ct, args.clickthroughs_cache, live_strata=state["_live_strata"]
            )
            leased_lead_ids = {
                str(l.get("gap_id") or "")[5:]
                for l in (effort_status.get("active_leases") or [])
                if str(l.get("gap_id") or "").startswith("lead:")
            }
            ready_leads = [l for l in all_ready if l["id"] not in leased_lead_ids]
        requested = load_requested_leads(auth_ct)
        finds = load_finds(args.finds_file)
        if args.json:
            payload = dict(nxt)
            payload["tried_out"] = tried_out(state)
            payload["requested_leads"] = requested
            payload["ready_downloaded_leads"] = ready_leads
            payload["off_list_finds"] = [f for f in finds if f.get("status") == "open" and not f.get("blocked_by")]
            payload["effort_status"] = effort_status
            if hints is not None:
                payload["ai_index_hints"] = hints
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            if ready_leads:
                print(format_ready_downloaded_leads(ready_leads))
                print()
            if requested:
                print(format_requested_leads(requested))
                print()
            display_nxt = {k: v for k, v in nxt.items() if k != "effort_status"}
            print(json.dumps(display_nxt, indent=2, ensure_ascii=False))
            print()
            print(format_effort_status(effort_status))
            waiting = tried_out(state)
            if waiting:
                print(f"\n{len(waiting)} gaps have had {max_tries(state)} tries and wait for the owner to retire or replace: {', '.join(waiting)}")
            if any(f.get("status") == "open" for f in finds):
                print()
                print(format_finds(finds))
            print("\nTo search one archive for many gaps at once: source_harvest.py --portals, then --batch <archive> --take")
            if hints is not None:
                print()
                print(format_ai_index_hints(hints))
        return 0

    if args.next_tier == "auto":
        auth_plan, auth_bench, auth_ct = _authoritative_paths(
            args.plan,
            args.bench_dir,
            args.clickthroughs_dir,
            explicit_plan=explicit_plan,
            explicit_bench=explicit_bench,
            explicit_clickthroughs=explicit_clickthroughs,
        )
    else:
        auth_plan, auth_bench, auth_ct = args.plan, args.bench_dir, args.clickthroughs_dir

    state = build_state(auth_plan, auth_bench, auth_ct)

    if args.effort_status:
        status = build_effort_status(
            state,
            state_dir=args.state_dir,
            ledger_path=args.ledger,
            effort_log_path=args.effort_log,
            leases_dir=args.leases_dir,
            prune_leases=False,
        )
        if args.json:
            print(json.dumps(status, indent=2, ensure_ascii=False))
        else:
            print(format_effort_status(status))
        return 0

    if args.next_tier:
        effort_status = None
        if args.next_tier == "auto":
            nxt = preview_next_auto(
                state,
                state_dir=args.state_dir,
                ledger_path=args.ledger,
                effort_log_path=args.effort_log,
                leases_dir=args.leases_dir,
                clickthroughs_dir=auth_ct,
                clickthroughs_cache=args.clickthroughs_cache,
            )
            effort_status = nxt.get("effort_status") or build_effort_status(
                state,
                state_dir=args.state_dir,
                ledger_path=args.ledger,
                effort_log_path=args.effort_log,
                leases_dir=args.leases_dir,
                prune_leases=False,
            )
        else:
            nxt = pick_next(state, args.next_tier)

        hints = load_ai_index_hints(args.ai_targets, args.ai_meta)
        ready_leads = load_ready_downloaded_leads(
            auth_ct, args.clickthroughs_cache, live_strata=state["_live_strata"]
        )
        requested = load_requested_leads(auth_ct)
        finds = load_finds(args.finds_file)
        if args.json:
            payload = dict(nxt)
            payload["tried_out"] = tried_out(state)
            payload["requested_leads"] = requested
            payload["ready_downloaded_leads"] = ready_leads
            payload["off_list_finds"] = [f for f in finds if f.get("status") == "open" and not f.get("blocked_by")]
            if effort_status is not None:
                payload["effort_status"] = effort_status
            if hints is not None:
                payload["ai_index_hints"] = hints
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            if ready_leads:
                print(format_ready_downloaded_leads(ready_leads))
                print()
            if requested:
                print(format_requested_leads(requested))
                print()
            display_nxt = {k: v for k, v in nxt.items() if k != "effort_status"}
            print(json.dumps(display_nxt, indent=2, ensure_ascii=False))
            if effort_status is not None:
                print()
                print(format_effort_status(effort_status))
            waiting = tried_out(state)
            if waiting:
                print(f"\n{len(waiting)} gaps have had {max_tries(state)} tries and wait for the owner to retire or replace: {', '.join(waiting)}")
            if any(f.get("status") == "open" for f in finds):
                print()
                print(format_finds(finds))
            print("\nTo search one archive for many gaps at once: source_harvest.py --portals, then --batch <archive> --take")
            if hints is not None:
                print()
                print(format_ai_index_hints(hints))
        return 0

    if args.next_cloud_eow:
        items = next_cloud_eow(state, args.next_cloud_eow, limit=args.limit)
        if args.json:
            print(json.dumps(items, indent=2, ensure_ascii=False))
        else:
            print(f"Next {len(items)} unscored ext strata for {args.next_cloud_eow} EOW (weak-Gemini first, then Tier 1):")
            for it in items:
                g = f"{it['gemini_nes']:.3f}" if it["gemini_nes"] is not None else "  -  "
                wk = "WEAK" if it["weak_gemini"] else "    "
                print(f"  {it['stratum']:4s} T{it['tier']:3s} {wk} G={g} n={it['pages']:2d} {it['script']:9s} {it['language']}")
        return 0

    if args.language:
        if args.json:
            q = args.language.strip().lower()
            matches = [l for l in state["tier1"]["languages"] if l["id"].lower() == q or q in l["name"].lower()]
            print(json.dumps(matches[0] if matches else {}, indent=2, ensure_ascii=False))
        else:
            print(format_language(state, args.language))
        return 0

    if args.json:
        print(json.dumps(public_state(state), indent=2, ensure_ascii=False))
        return 0

    print(format_summary(state))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
