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
  --next tier1|tier2|tier3     Pick the open gap with the fewest tries; ties go 1.a -> 1.b -> 2, then 3.
  --record-try GAP --reason R --reopen C
                               Log one failed search for a gap (a slot id, or tier2:<language id>).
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
needs a person. It is held, so --next passes over it, until none of those leads is still in hand
(see lead_in_hand). It is never counted as covered while held.

An off-list find is a good source that fills no open gap. "Good" (owner, 2026-12-24) means a kind of writing
not already covered, not saturated, and wanted if the language had two or three times as many strata; an open
find answers each in FIND_TESTS. It is kept, one JSON line
each, in W52.bench-expand-slices/off-list-finds.jsonl: status open, frozen or rejected. `blocked_by` names an
owner rule that bars freezing it for now; only the owner lifts that. Finds never change the order of gaps.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import hashlib
import json
import pathlib
import sys
from typing import Any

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


def current_hold(entry: dict[str, Any], clickthroughs_dir: pathlib.Path) -> dict[str, str]:
    """Lead id -> status for each handed-off lead still in hand; empty means the gap is selectable."""
    found = {lead_id: lead_in_hand(load_lead(clickthroughs_dir, lead_id)) for lead_id in entry.get("handed_off") or []}
    return {lead_id: status for lead_id, status in found.items() if status}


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
            held = current_hold(sl, clickthroughs_dir) if status == "open" else {}
            slots_out.append({
                **({"held": held} if held else {}),
                **({"tries": tries} if tries else {}),
                **({"known_source": sl["known_source"]} if status == "open" and sl.get("known_source") else {}),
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
        held = {} if covered else current_hold(entry, clickthroughs_dir)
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
        held = {} if live_st else current_hold(entry, clickthroughs_dir)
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
        "stratum_assignments": plan.get("stratum_assignments", {}),
        "_live_strata": live_strata,
        "_scores": scores,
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
    for entry, item in out:
        if entry.get("known_source"):
            item["known_source"] = entry["known_source"]
        if entry.get("tries"):
            item["earlier_tries"] = entry["tries"]
    return [(0 if entry.get("known_source") else len(entry.get("tries") or []), item) for entry, item in out]


def max_tries(state: dict[str, Any]) -> int:
    return int(state.get("policy", {}).get("max_tries", 3))


def tried_out(state: dict[str, Any]) -> list[str]:
    """Gaps that have had every try and wait for the owner to retire or replace them."""
    return [item.get("slot_id") or f"tier2:{item['language_id']}"
            for n, item in searchable_gaps(state, "tier1") if n >= max_tries(state)]


def pick_next(state: dict[str, Any], requested_tier: str) -> dict[str, Any]:
    """The open gap with the fewest failed tries; ties go 1.a -> 1.b -> 2. Tier 3 when none is left to try."""
    if requested_tier in ("tier1", "tier2"):
        gaps = [(n, item) for n, item in searchable_gaps(state, requested_tier) if n < max_tries(state)]
        if gaps:
            return min(gaps, key=lambda pair: pair[0])[1]  # min() keeps the order above among equals
        return {**pick_next(state, "tier3"), "requested_tier": requested_tier, "rolled_over": True}

    # tier3
    region_counts = collections.Counter(x["region"] for x in state["tier3"]["strata"])
    priorities = state["tier3"]["priority_regions"] or ["Sub-Saharan Africa", "Central Asia", "Oceania"]
    best_region = min(priorities, key=lambda r: region_counts.get(r, 0))
    return {
        "requested_tier": requested_tier,
        "selected_tier": "3",
        "rolled_over": False,
        "priority_region": best_region,
        "current_region_strata": region_counts.get(best_region, 0),
        "lead": f"Pick an open smaller/indigenous world language in {best_region} (outside Tier 1/2).",
    }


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
    """Append one failed search to a gap in the plan and return its try count."""
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    entries = {sl["slot_id"]: sl for lang in plan["tier1"]["languages"] for sl in lang["slots"]}
    entries.update({f"tier2:{e['id']}": e for key in ("top_40_languages", "un_national_languages") for e in plan["tier2"][key]})
    if gap not in entries:
        raise SystemExit(f"No gap {gap!r}: give a Tier 1 slot id or tier2:<language id>.")
    if not reason.strip() or not reopen.strip():
        raise SystemExit("--record-try needs --reason (what was searched) and --reopen (what would settle it).")
    entries[gap].setdefault("tries", []).append({"date": today, "reason": reason.strip(), "reopen": reopen.strip()})
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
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
                if flags.get("include_marginalia") is True:
                    marginalia_flagged += 1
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
        "marginalia_commentaries": {
            "status": (
                "sidecar_missing"
                if not meta_loaded
                else ("pending_audit" if marginalia_pending > 0 and marginalia_flagged == 0 else "tracked")
            ),
            "flagged_clusters": marginalia_flagged if meta_loaded else None,
            "pending_audit_clusters": marginalia_pending if meta_loaded else None,
        },
        "typed_with_handwritten_edits": {
            "status": "untracked_in_sidecar",
            "tagged_clusters": None,
            "note": "No dedicated sidecar field yet in strata_index_meta.json.",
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
        f"    - typed-with-handwritten-edits: {typed.get('status')} ({typed.get('note', '')})"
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
    parser.add_argument("--plan", type=pathlib.Path, default=DEFAULT_PLAN)
    parser.add_argument("--bench-dir", type=pathlib.Path, default=DEFAULT_BENCH_DIR)
    parser.add_argument("--ai-targets", type=pathlib.Path, default=DEFAULT_AI_TARGETS)
    parser.add_argument("--ai-meta", type=pathlib.Path, default=DEFAULT_AI_META)
    parser.add_argument("--clickthroughs-dir", type=pathlib.Path, default=DEFAULT_CLICKTHROUGHS_DIR)
    parser.add_argument("--clickthroughs-cache", type=pathlib.Path, default=DEFAULT_CLICKTHROUGHS_CACHE)
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--language", type=str)
    parser.add_argument("--next", dest="next_tier", choices=["tier1", "tier2", "tier3"])
    parser.add_argument("--record-try", metavar="GAP")
    parser.add_argument("--reason", default="")
    parser.add_argument("--reopen", default="")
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

    if args.record_try:
        count = record_try(args.plan, args.record_try, args.reason, args.reopen, datetime.date.today().isoformat())
        print(f"{args.record_try}: {count} failed {'try' if count == 1 else 'tries'} recorded")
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

    state = build_state(args.plan, args.bench_dir, args.clickthroughs_dir)

    if args.next_tier:
        nxt = pick_next(state, args.next_tier)
        hints = load_ai_index_hints(args.ai_targets, args.ai_meta)
        ready_leads = load_ready_downloaded_leads(
            args.clickthroughs_dir, args.clickthroughs_cache, live_strata=state["_live_strata"]
        )
        requested = load_requested_leads(args.clickthroughs_dir)
        finds = load_finds(args.finds_file)
        if args.json:
            payload = dict(nxt)
            payload["tried_out"] = tried_out(state)
            payload["requested_leads"] = requested
            payload["ready_downloaded_leads"] = ready_leads
            payload["off_list_finds"] = [f for f in finds if f.get("status") == "open" and not f.get("blocked_by")]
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
            print(json.dumps(nxt, indent=2, ensure_ascii=False))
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
