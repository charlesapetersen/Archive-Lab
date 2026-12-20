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
  --next tier1|tier2|tier3     Pick next open work item (rollover: 1.a -> 1.b -> 2 -> 3).
  --next-cloud-eow claude|codex
                               Prioritize unscored strata for EOW sweep
                               (weak-Gemini strata first, then Tier 1 gaps).
  --audit                      Check plan vs. live manifests for drift; exit 1 on errors.
  --json                       Emit structured JSON for hooks.py / ArchiveOCRBench.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
DEFAULT_PLAN = REPO_ROOT / "ArchiveOCRBench" / "data" / "bench_coverage_plan.json"
DEFAULT_BENCH_DIR = REPO_ROOT / "ArchiveProcessor" / "segbench-results" / "bench-corpus"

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
            st = row.get("stratum")
            nes = row.get("nes")
            if not st or not isinstance(nes, (int, float)):
                continue
            reader = canonical_reader(str(row.get("reader", "")))
            pages = int(row.get("pages") or 0)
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


def build_state(plan_path: pathlib.Path = DEFAULT_PLAN, bench_dir: pathlib.Path = DEFAULT_BENCH_DIR) -> dict[str, Any]:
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
        hard_stop_slots = 0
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
            if sl.get("status_hint") == "hard_stop":
                status = "hard_stop"
                hard_stop_slots += 1
                covered_slots += 1
            elif live_st:
                status = "covered"
                covered_slots += 1
            else:
                status = "open"
                open_slots += 1
            saturated = bool(best_g_values) and max(best_g_values) >= sat_thr
            hard_flag = bool(best_g_values) and min(best_g_values) < hard_thr
            slots_out.append({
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
            "jan15_target_slots": lang.get("jan15_target_slots", len(slots_out)),
            "hard_script_stop_rule": lang.get("hard_script_stop_rule", {}),
            "material_strategy": lang.get("material_strategy", ""),
            "covered_slots": covered_slots,
            "open_slots": open_slots,
            "hard_stop_slots": hard_stop_slots,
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
        top40_out.append({
            **entry,
            "live_strata": live_st,
            "covered": covered,
            "covered_via": "tier1" if t1_ref else ("tier2" if live_st else None),
        })
    un_out = []
    for entry in plan["tier2"]["un_national_languages"]:
        live_st = [s for s in entry.get("strata", []) if s in live_strata]
        un_out.append({
            **entry,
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
        "horizon_date": plan.get("horizon_date", "2027-01-15"),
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
            "jan15_targets": plan["tier2"].get("jan15_targets", {}),
            "top_40_covered": sum(1 for x in top40_out if x["covered"]),
            "top_40_total": len(top40_out),
            "un_national_covered": sum(1 for x in un_out if x["covered"]),
            "un_national_total": len(un_out),
            "top_40_languages": top40_out,
            "un_national_languages": un_out,
        },
        "tier3": {
            "jan15_targets": plan["tier3"].get("jan15_targets", {}),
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


def pick_next(state: dict[str, Any], requested_tier: str) -> dict[str, Any]:
    """Select next open actionable work item with rollover: 1.a -> 1.b -> 2 -> 3."""
    if requested_tier == "tier1":
        for subtier in ("1.a", "1.b"):
            for lang in state["tier1"]["languages"]:
                if lang["tier"] != subtier or lang["complete"]:
                    continue
                for sl in lang["slots"]:
                    if sl["status"] == "open":
                        return {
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
                        }
        # Both 1.a and 1.b complete -> roll over to tier2, then tier3
        res = pick_next(state, "tier2")
        res["requested_tier"] = requested_tier
        res["rolled_over"] = True
        return res

    if requested_tier == "tier2":
        for entry in state["tier2"]["top_40_languages"]:
            if not entry["covered"]:
                return {
                    "requested_tier": requested_tier,
                    "selected_tier": "2",
                    "subgroup": "top_40",
                    "rolled_over": False,
                    "language_id": entry["id"],
                    "language_name": entry["name"],
                    "rank": entry["rank"],
                    "script": entry["script"],
                    "region": entry["region"],
                    "lead": entry.get("lead", ""),
                }
        un_open = [u for u in state["tier2"]["un_national_languages"] if not u["covered"]]
        un_open.sort(key=lambda u: (0 if u.get("jan15_priority") else 1, u["id"]))
        if un_open:
            u = un_open[0]
            return {
                "requested_tier": requested_tier,
                "selected_tier": "2",
                "subgroup": "un_national",
                "rolled_over": False,
                "language_id": u["id"],
                "language_name": u["name"],
                "polities": u.get("polities", []),
                "script": u["script"],
                "region": u["region"],
                "lead": u.get("lead", ""),
            }
        res = pick_next(state, "tier3")
        res["requested_tier"] = requested_tier
        res["rolled_over"] = True
        return res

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


def audit_plan(plan_path: pathlib.Path = DEFAULT_PLAN, bench_dir: pathlib.Path = DEFAULT_BENCH_DIR) -> dict[str, Any]:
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
        f"ArchiveOCRBench Coverage Progress (horizon: {state['horizon_date']})",
        f"  Live strata: {t['live_strata']} ({t['base_strata']} base + {t['ext_strata']} ext)",
        f"  Scoring: Gemini={t['gemini_scored']}  Codex-Sol={t['codex_sol_scored']}  Claude={t['claude_scored']}  Local(any)={t['local_any_scored']}",
        f"  Tier 1.a (core):      {s1a['complete']}/{s1a['total']} languages complete | {s1a['covered_slots']}/{s1a['total_slots']} slots covered",
        f"  Tier 1.b (secondary): {s1b['complete']}/{s1b['total']} languages complete | {s1b['covered_slots']}/{s1b['total_slots']} slots covered",
        f"  Tier 2 Top-40:        {t2['top_40_covered']}/{t2['top_40_total']} (target {t2['jan15_targets'].get('top_40_covered', '?')})",
        f"  Tier 2 UN National:   {t2['un_national_covered']}/{t2['un_national_total']} (target {t2['jan15_targets'].get('un_national_covered', '?')})",
        f"  Tier 3 Breadth:       {t3['unique_languages']} langs (target {t3['jan15_targets'].get('unique_languages', '?')}), "
        f"{t3['distinct_countries']} countries, {t3['distinct_regions']} regions, "
        f"{t3['distinct_scripts']} scripts ({t3['distinct_scripts_outside_t1_t2']} outside T1/T2)",
    ]
    return "\n".join(lines)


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
    hs = lang.get("hard_script_stop_rule") or {}
    if hs.get("note"):
        lines.append(f"  Hard-script stop: {'YES' if hs.get('triggered') else 'no'} — {hs['note']}")
    lines.append("  Slots:")
    for sl in lang["slots"]:
        st_str = ", ".join(
            f"{d['stratum']}(G={d['gemini_nes'] if d['gemini_nes'] is not None else '-'},L={d['local_readers']})"
            for d in sl["strata"]
        ) or "OPEN"
        lines.append(f"    [{sl['status']:9s}] {sl['slot_id']} ({sl['modality']}, {sl['script']}, {sl['period']}): {sl['title']} -> {st_str}")
        if sl["status"] == "open" and sl.get("lead"):
            lines.append(f"                lead: {sl['lead']}")
    return "\n".join(lines)


def public_state(state: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in state.items() if not k.startswith("_")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=pathlib.Path, default=DEFAULT_PLAN)
    parser.add_argument("--bench-dir", type=pathlib.Path, default=DEFAULT_BENCH_DIR)
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--language", type=str)
    parser.add_argument("--next", dest="next_tier", choices=["tier1", "tier2", "tier3"])
    parser.add_argument("--next-cloud-eow", choices=["claude", "codex"])
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.audit:
        res = audit_plan(args.plan, args.bench_dir)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"Audit: {'OK' if res['ok'] else 'FAILED'} (live={res['live_strata']}, assigned={res['assigned_strata']})")
            for e in res["errors"]:
                print(f"  ERROR: {e}")
            for w in res["warnings"]:
                print(f"  WARN: {w}")
        return 0 if res["ok"] else 1

    state = build_state(args.plan, args.bench_dir)

    if args.next_tier:
        nxt = pick_next(state, args.next_tier)
        if args.json:
            print(json.dumps(nxt, indent=2, ensure_ascii=False))
        else:
            print(json.dumps(nxt, indent=2, ensure_ascii=False))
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
