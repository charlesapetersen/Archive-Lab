#!/usr/bin/env python3
"""Build an internal, sortable HTML review sheet of all ArchiveOCRBench coverage-plan strata.

Outputs:
  ArchiveOCRBench/site/strata-sheet.html  (internal only — NEVER publish to public/)

Includes full internal details omitted from the public Option A sealed holdout:
  - Attempt counts and full per-attempt search logs (date, reason, reopen condition)
  - Rough heuristic likelihood of finding a qualifying source with further attempts
  - Leads, slot notes, known_source candidates, and resolved manual follow-up (click-through) leads
  - Frozen strata IDs, page counts, and best cloud / local NES scores
  - Retired / substituted gaps

Usage:
  python3 ArchiveOCRBench/build_strata_sheet.py
  python3 ArchiveOCRBench/build_strata_sheet.py --output /path/to/strata-sheet.html
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any

BENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCH_DIR.parent
CORPUS_DIR = REPO_ROOT / "ArchiveProcessor" / "scripts" / "segbench" / "corpus"
PLAN_PATH = BENCH_DIR / "data" / "bench_coverage_plan.json"
PANEL_PATH = BENCH_DIR / "data" / "panel-data.json"
BENCH_CORPUS_DIR = REPO_ROOT / "ArchiveProcessor" / "segbench-results" / "bench-corpus"
CLICKTHROUGHS_DIR = REPO_ROOT / "execution-plans" / "items" / "W52.bench-expand-clickthroughs"
DEFAULT_OUTPUT = BENCH_DIR / "site" / "strata-sheet.html"

if str(CORPUS_DIR) not in sys.path:
    sys.path.insert(0, str(CORPUS_DIR))
import bench_progress  # noqa: E402


def estimate_likelihood(
    tries_n: int,
    max_tries: int,
    *,
    covered: bool,
    retired: bool = False,
    modality: str = "type",
    has_known_source: bool = False,
    is_held: bool = False,
    is_tier2: bool = False,
) -> dict[str, Any]:
    if covered or retired:
        return {
            "fill_likelihood": None,
            "fill_likelihood_label": None,
            "fill_likelihood_pct": -1,
            "fill_likelihood_note": None,
        }
    if has_known_source:
        return {
            "fill_likelihood": "high",
            "fill_likelihood_label": "High (~70%)",
            "fill_likelihood_pct": 70,
            "fill_likelihood_note": "Candidate source logged; awaiting verification.",
        }
    if is_held:
        return {
            "fill_likelihood": "moderate",
            "fill_likelihood_label": "Moderate (~50%)",
            "fill_likelihood_pct": 50,
            "fill_likelihood_note": "Candidate lead held for manual follow-up.",
        }
    if tries_n >= max_tries:
        return {
            "fill_likelihood": "very_low",
            "fill_likelihood_label": "Very low (<10%)",
            "fill_likelihood_pct": 5,
            "fill_likelihood_note": f"Exhausted {tries_n}/{max_tries} search attempts without a qualifying source.",
        }
    if tries_n == 0:
        if modality == "handwriting" or is_tier2:
            return {
                "fill_likelihood": "moderate_high",
                "fill_likelihood_label": "Mod–High (~60%)",
                "fill_likelihood_pct": 60,
                "fill_likelihood_note": "Untried gap; historical handwriting and rare-language sources are harder to locate than print.",
            }
        return {
            "fill_likelihood": "high",
            "fill_likelihood_label": "High (~80%)",
            "fill_likelihood_pct": 80,
            "fill_likelihood_note": "Untried print/type gap; most untried print slots fill on the first search.",
        }
    if tries_n == 1:
        if modality == "handwriting" or is_tier2:
            return {
                "fill_likelihood": "moderate",
                "fill_likelihood_label": "Moderate (~30–40%)",
                "fill_likelihood_pct": 35,
                "fill_likelihood_note": f"1 of {max_tries} search attempts exhausted; remaining chances taper for handwriting/rare-language gaps.",
            }
        return {
            "fill_likelihood": "moderate",
            "fill_likelihood_label": "Moderate (~40–50%)",
            "fill_likelihood_pct": 45,
            "fill_likelihood_note": f"1 of {max_tries} search attempts exhausted; moderate chance on remaining attempts.",
        }
    if modality == "handwriting" or is_tier2:
        return {
            "fill_likelihood": "low",
            "fill_likelihood_label": "Low (~10–20%)",
            "fill_likelihood_pct": 15,
            "fill_likelihood_note": f"{tries_n} of {max_tries} search attempts exhausted; prior searches found no qualifying source.",
        }
    return {
        "fill_likelihood": "low",
        "fill_likelihood_label": "Low (~15–25%)",
        "fill_likelihood_pct": 20,
        "fill_likelihood_note": f"{tries_n} of {max_tries} search attempts exhausted; prior searches found no qualifying source.",
    }


def load_world_era_scores(panel_path: Path) -> dict[str, dict[str, Any]]:
    if not panel_path.exists():
        return {}
    try:
        panel = json.loads(panel_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    we = ((panel.get("public") or {}).get("world_era") or {}).get("items") or []
    by_id: dict[str, dict[str, Any]] = {}
    for item in we:
        sid = item.get("id")
        if sid:
            by_id[sid] = item
    return by_id


def resolve_manual_followups(entry: dict[str, Any], clickthroughs_dir: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for lead_id in entry.get("handed_off") or []:
        doc = bench_progress.load_lead(clickthroughs_dir, lead_id) or {}
        in_hand = bench_progress.lead_in_hand(doc)
        triage = doc.get("triage") if isinstance(doc.get("triage"), dict) else {}
        out.append({
            "id": lead_id,
            "status": str(doc.get("status") or "unknown"),
            "in_hand": bool(in_hand),
            "title": str(doc.get("title") or lead_id),
            "url": str(doc.get("url") or ""),
            "access": str(doc.get("access") or ""),
            "blocker": str(doc.get("blocker") or ""),
            "what_to_download": str(doc.get("what_to_download") or ""),
            "triage_bucket": str(triage.get("bucket") or ""),
        })
    return out


def build_rows(
    plan_path: Path = PLAN_PATH,
    bench_corpus_dir: Path = BENCH_CORPUS_DIR,
    clickthroughs_dir: Path = CLICKTHROUGHS_DIR,
    panel_path: Path = PANEL_PATH,
) -> dict[str, Any]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    live_strata = bench_progress.load_manifests(bench_corpus_dir)
    raw_scores = bench_progress.load_scores(bench_corpus_dir)
    we_by_id = load_world_era_scores(panel_path)

    policy = plan.get("policy") or {}
    max_tries = int(policy.get("max_tries", 3))
    sat_thr = float(policy.get("saturation_nes_threshold", 0.94))
    hard_thr = float(policy.get("hard_script_nes_threshold", 0.50))

    def enrich_strata(sids: list[str]) -> tuple[list[dict[str, Any]], int, float | None, float | None, list[float]]:
        details: list[dict[str, Any]] = []
        pages_total = 0
        cloud_vals: list[float] = []
        local_vals: list[float] = []
        gemini_vals: list[float] = []
        for sid in sids:
            if sid not in live_strata:
                continue
            info = live_strata[sid]
            sc = raw_scores.get(sid, {})
            g = bench_progress.best_gemini_score(sc)
            sol = sc["codex_sol"]["nes"] if "codex_sol" in sc else None
            cl = sc["claude"]["nes"] if "claude" in sc else None
            we = we_by_id.get(sid) or {}
            bc = we.get("best_cloud") or {}
            bl = we.get("best_local") or {}
            best_cloud = round(float(bc["nes"]) / 100.0, 4) if bc.get("nes") is not None else (
                max(v for v in (g, sol, cl) if v is not None) if any(v is not None for v in (g, sol, cl)) else None
            )
            best_local = round(float(bl["nes"]) / 100.0, 4) if bl.get("nes") is not None else None
            pages = int(info.get("pages") or 0)
            pages_total += pages
            if g is not None:
                gemini_vals.append(g)
            if best_cloud is not None:
                cloud_vals.append(best_cloud)
            if best_local is not None:
                local_vals.append(best_local)
            details.append({
                "id": sid,
                "pages": pages,
                "gemini_nes": g,
                "sol_nes": sol,
                "claude_nes": cl,
                "best_cloud_nes": best_cloud,
                "best_cloud_reader": bc.get("reader"),
                "best_local_nes": best_local,
                "best_local_reader": bl.get("reader"),
                "verdict": we.get("verdict"),
            })
        return (
            details,
            pages_total,
            max(cloud_vals) if cloud_vals else None,
            max(local_vals) if local_vals else None,
            gemini_vals,
        )

    rows: list[dict[str, Any]] = []

    # 1. Tier 1.a & 1.b slots
    for lang in plan["tier1"]["languages"]:
        tier = lang["tier"]
        tier_sort = 1 if tier == "1.a" else 2
        for sl in lang["slots"]:
            live_ids = [s for s in sl.get("strata", []) if s in live_strata]
            st_details, pages_total, best_cloud, best_local, g_vals = enrich_strata(live_ids)
            covered = bool(live_ids)
            tries = bench_progress.tries_of(sl)
            followups = resolve_manual_followups(sl, clickthroughs_dir)
            is_held = (not covered) and bool(bench_progress.current_hold(sl, clickthroughs_dir, min_tries=max_tries))
            has_ks = (not covered) and bool(sl.get("known_source"))
            tries_n = len(tries)

            if covered:
                status, status_label, status_sort = "covered", "Covered", 4
            elif is_held:
                status, status_label, status_sort = "held", "Held (manual follow-up)", 2
            elif tries_n >= max_tries and not has_ks:
                status, status_label, status_sort = "exhausted", f"Exhausted ({tries_n}/{max_tries})", 3
            else:
                status, status_label, status_sort = "open", "Open", 1

            lik = estimate_likelihood(
                tries_n,
                max_tries,
                covered=covered,
                modality=str(sl.get("modality") or "type"),
                has_known_source=has_ks,
                is_held=is_held,
                is_tier2=False,
            )
            rows.append({
                "tier": f"Tier {tier}",
                "tier_group": tier,
                "tier_sort": tier_sort,
                "language": lang["name"],
                "language_id": lang["id"],
                "slot_id": sl["slot_id"],
                "title": sl["title"],
                "subtitle": sl.get("format_note") or "",
                "modality": "Handwriting" if sl.get("modality") == "handwriting" else "Type",
                "script": sl.get("script") or "",
                "period": sl.get("period") or "",
                "status": status,
                "status_label": status_label,
                "status_sort": status_sort,
                "saturated": bool(g_vals) and max(g_vals) >= sat_thr,
                "hard_flag": bool(g_vals) and min(g_vals) < hard_thr,
                "attempts": tries_n,
                "max_attempts": max_tries,
                "tries": tries,
                "live_tries": sl.get("live_tries") or [],
                "live_attempts": len(sl.get("live_tries") or []),
                **lik,
                "strata": st_details,
                "strata_count": len(st_details),
                "pages_total": pages_total,
                "best_cloud_nes": best_cloud,
                "best_local_nes": best_local,
                "lead": sl.get("lead") or "",
                "notes": sl.get("notes") or "",
                "known_source": sl.get("known_source") or None,
                "fallback_candidates": sl.get("fallback_candidates") or [],
                "manual_followups": followups,
                "substituted_from": sl.get("substituted_from") or "",
            })

    # 2. Tier 2 — Top 40 (non-Tier-1-ref)
    for entry in plan["tier2"]["top_40_languages"]:
        if entry.get("tier1_ref"):
            continue
        live_ids = [s for s in entry.get("strata", []) if s in live_strata]
        st_details, pages_total, best_cloud, best_local, _ = enrich_strata(live_ids)
        covered = bool(live_ids)
        tries = bench_progress.tries_of(entry)
        followups = resolve_manual_followups(entry, clickthroughs_dir)
        is_held = (not covered) and bool(bench_progress.current_hold(entry, clickthroughs_dir, min_tries=max_tries))
        tries_n = len(tries)

        if covered:
            status, status_label, status_sort = "covered", "Covered", 4
        elif is_held:
            status, status_label, status_sort = "held", "Held (manual follow-up)", 2
        elif tries_n >= max_tries:
            status, status_label, status_sort = "exhausted", f"Exhausted ({tries_n}/{max_tries})", 3
        else:
            status, status_label, status_sort = "open", "Open", 1

        lik = estimate_likelihood(tries_n, max_tries, covered=covered, is_held=is_held, is_tier2=True)
        rows.append({
            "tier": "Tier 2 · Top 40",
            "tier_group": "2",
            "tier_sort": 3,
            "language": entry["name"],
            "language_id": entry["id"],
            "slot_id": f"tier2:{entry['id']}",
            "title": f"Top-40 Language (#{entry.get('rank')}) — {entry['name']}",
            "subtitle": entry.get("region") or "",
            "modality": "—",
            "script": entry.get("script") or "",
            "period": "—",
            "status": status,
            "status_label": status_label,
            "status_sort": status_sort,
            "saturated": False,
            "hard_flag": False,
            "attempts": tries_n,
            "max_attempts": max_tries,
            "tries": tries,
            "live_tries": entry.get("live_tries") or [],
            "live_attempts": len(entry.get("live_tries") or []),
            **lik,
            "strata": st_details,
            "strata_count": len(st_details),
            "pages_total": pages_total,
            "best_cloud_nes": best_cloud,
            "best_local_nes": best_local,
            "lead": entry.get("lead") or "",
            "notes": "",
            "known_source": entry.get("known_source") or None,
            "fallback_candidates": entry.get("fallback_candidates") or [],
            "manual_followups": followups,
            "substituted_from": "",
        })

    # 3. Tier 2 — UN National
    for entry in plan["tier2"]["un_national_languages"]:
        live_ids = [s for s in entry.get("strata", []) if s in live_strata]
        st_details, pages_total, best_cloud, best_local, _ = enrich_strata(live_ids)
        covered = bool(live_ids)
        tries = bench_progress.tries_of(entry)
        followups = resolve_manual_followups(entry, clickthroughs_dir)
        is_held = (not covered) and bool(bench_progress.current_hold(entry, clickthroughs_dir, min_tries=max_tries))
        tries_n = len(tries)

        if covered:
            status, status_label, status_sort = "covered", "Covered", 4
        elif is_held:
            status, status_label, status_sort = "held", "Held (manual follow-up)", 2
        elif tries_n >= max_tries:
            status, status_label, status_sort = "exhausted", f"Exhausted ({tries_n}/{max_tries})", 3
        else:
            status, status_label, status_sort = "open", "Open", 1

        lik = estimate_likelihood(tries_n, max_tries, covered=covered, is_held=is_held, is_tier2=True)
        polities = ", ".join(entry.get("polities") or [])
        rows.append({
            "tier": "Tier 2 · UN",
            "tier_group": "2",
            "tier_sort": 4,
            "language": entry["name"],
            "language_id": entry["id"],
            "slot_id": f"tier2:{entry['id']}",
            "title": f"UN National — {entry['name']}" + (" (Priority)" if entry.get("priority") else ""),
            "subtitle": f"{polities} · {entry.get('region') or ''}".strip(" ·"),
            "modality": "—",
            "script": entry.get("script") or "",
            "period": "—",
            "status": status,
            "status_label": status_label,
            "status_sort": status_sort,
            "saturated": False,
            "hard_flag": False,
            "attempts": tries_n,
            "max_attempts": max_tries,
            "tries": tries,
            "live_tries": entry.get("live_tries") or [],
            "live_attempts": len(entry.get("live_tries") or []),
            **lik,
            "strata": st_details,
            "strata_count": len(st_details),
            "pages_total": pages_total,
            "best_cloud_nes": best_cloud,
            "best_local_nes": best_local,
            "lead": entry.get("lead") or "",
            "notes": "",
            "known_source": entry.get("known_source") or None,
            "fallback_candidates": entry.get("fallback_candidates") or [],
            "manual_followups": followups,
            "substituted_from": "",
        })

    # 4. Tier 3 live strata
    for entry in plan["tier3"]["strata"]:
        sid = entry["stratum"]
        if sid not in live_strata:
            continue
        st_details, pages_total, best_cloud, best_local, _ = enrich_strata([sid])
        we = we_by_id.get(sid) or {}
        med = str(we.get("medium") or "")
        modality = "Handwriting" if med == "handwriting" else ("Type" if med else "—")
        rows.append({
            "tier": "Tier 3",
            "tier_group": "3",
            "tier_sort": 5,
            "language": entry["language"],
            "language_id": sid,
            "slot_id": sid,
            "title": str(we.get("kind") or f"{entry['language']} ({sid})"),
            "subtitle": f"{entry.get('country') or ''} · {entry.get('region') or ''}".strip(" ·"),
            "modality": modality,
            "script": entry.get("script") or "",
            "period": str(we.get("period_detail") or we.get("era_label") or "—"),
            "status": "covered",
            "status_label": "Covered",
            "status_sort": 4,
            "saturated": False,
            "hard_flag": False,
            "attempts": 0,
            "max_attempts": max_tries,
            "tries": [],
            "live_tries": [],
            "live_attempts": 0,
            "fill_likelihood": None,
            "fill_likelihood_label": None,
            "fill_likelihood_pct": -1,
            "fill_likelihood_note": None,
            "strata": st_details,
            "strata_count": len(st_details),
            "pages_total": pages_total,
            "best_cloud_nes": best_cloud,
            "best_local_nes": best_local,
            "lead": "",
            "notes": str(we.get("note") or ""),
            "known_source": None,
            "manual_followups": [],
            "substituted_from": "",
        })

    # 5. Tier 4 tracks (benchmark formats & 3x Tier 1/2 expansion)
    t4_plan = plan.get("tier4") or {}
    t4_tracks = t4_plan.get("tracks") or []
    t4_tries_map = t4_plan.get("track_tries") or {}
    t4_live_map = t4_plan.get("track_live_tries") or {}
    # Match clickthrough leads whose stratum references tier4:<track>
    t4_leads_by_track: dict[str, list[dict[str, Any]]] = {str(tr["id"]): [] for tr in t4_tracks}
    if CLICKTHROUGHS_DIR.is_dir():
        for lp in sorted(CLICKTHROUGHS_DIR.glob("*.json")):
            try:
                ldoc = json.loads(lp.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            sfield = str(ldoc.get("stratum") or "")
            for tid in t4_leads_by_track:
                if f"tier4:{tid}" in sfield:
                    t4_leads_by_track[tid].append({
                        "id": ldoc.get("id") or lp.stem,
                        "status": ldoc.get("status") or "pending",
                        "title": ldoc.get("title") or lp.stem,
                        "url": ldoc.get("url") or "",
                        "access": ldoc.get("access") or "",
                        "blocker": ldoc.get("blocker") or "",
                        "request": ldoc.get("request"),
                    })
                    break

    for tr in t4_tracks:
        tid = str(tr["id"])
        tries = t4_tries_map.get(tid) or []
        ltries = t4_live_map.get(tid) or []
        fu = t4_leads_by_track.get(tid) or []
        rows.append({
            "tier": "Tier 4",
            "tier_group": "4",
            "tier_sort": 5,
            "language": "Cross-script",
            "language_id": f"tier4:{tid}",
            "slot_id": f"tier4:{tid}",
            "title": tr.get("title") or tid,
            "subtitle": "Benchmark formats & 3× Tier 1/2 expansion track",
            "modality": "Mixed",
            "script": "Multi",
            "period": "All eras",
            "status": "open",
            "status_label": "Open",
            "status_sort": 1,
            "saturated": False,
            "hard_flag": False,
            "attempts": len(tries),
            "max_attempts": max_tries,
            "tries": tries,
            "live_tries": ltries,
            "live_attempts": len(ltries),
            "fill_likelihood": "high",
            "fill_likelihood_label": "High",
            "fill_likelihood_pct": 85,
            "fill_likelihood_note": f"Active Tier 4 track with {len(fu)} filed leads ({sum(1 for x in fu if x['status']=='downloaded')} downloaded, {sum(1 for x in fu if x['status']=='requested')} requested).",
            "strata": [],
            "strata_count": 0,
            "pages_total": 0,
            "best_cloud_nes": None,
            "best_local_nes": None,
            "lead": tr.get("lead") or "",
            "notes": "",
            "known_source": None,
            "fallback_candidates": [],
            "manual_followups": fu,
            "substituted_from": "",
        })

    # 6. Retired gaps
    for rg in plan.get("retired_gaps") or []:
        tries = rg.get("tries") or []
        prev_slot = rg.get("previous_slot") if isinstance(rg.get("previous_slot"), dict) else {}
        rg_live_tries = rg.get("live_tries") or prev_slot.get("live_tries") or []
        rows.append({
            "tier": "Retired",
            "tier_group": "retired",
            "tier_sort": 6,
            "language": rg.get("language_id") or "",
            "language_id": rg.get("language_id") or "",
            "slot_id": rg.get("id") or "",
            "title": rg.get("title") or rg.get("id") or "",
            "subtitle": f"Replaced by {rg.get('replaced_by')}" if rg.get("replaced_by") else "Retired gap",
            "modality": "Handwriting" if rg.get("modality") == "handwriting" else "Type",
            "script": rg.get("script") or "",
            "period": rg.get("period") or "",
            "status": "retired",
            "status_label": "Retired",
            "status_sort": 5,
            "saturated": False,
            "hard_flag": False,
            "attempts": len(tries),
            "max_attempts": max_tries,
            "tries": tries,
            "live_tries": rg_live_tries,
            "live_attempts": len(rg_live_tries),
            "fill_likelihood": None,
            "fill_likelihood_label": None,
            "fill_likelihood_pct": -1,
            "fill_likelihood_note": None,
            "strata": [],
            "strata_count": 0,
            "pages_total": 0,
            "best_cloud_nes": None,
            "best_local_nes": None,
            "lead": "",
            "notes": rg.get("reason") or "",
            "known_source": None,
            "manual_followups": [],
            "substituted_from": "",
        })

    # Load ArchiveOCR-Index v1.0 7-category summary
    index_categories: list[dict[str, Any]] = []
    ai_targets_path = BENCH_DIR / "data" / "ai_index_targets.json"
    if ai_targets_path.is_file():
        try:
            ai_doc = json.loads(ai_targets_path.read_text(encoding="utf-8"))
            for cid, c in (ai_doc.get("categories") or {}).items():
                index_categories.append({
                    "id": cid,
                    "label": c.get("label") or cid,
                    "conditional": bool(c.get("conditional")),
                    "status": c.get("category_status") or "unknown",
                    "capped_10p": int(c.get("eligible_clusters_10plus_pages_capped_by_script") or 0),
                    "uncapped_10p": int(c.get("eligible_clusters_10plus_pages") or 0),
                    "pending_10p": int(c.get("pending_clusters_10plus_pages") or 0),
                    "target": int(c.get("target_clusters") or 15),
                    "floor": int(c.get("hard_floor") or 10),
                    "shortfall_target": int(c.get("shortfall_to_target") or 0),
                    "marg_10p": c.get("has_marginalia_clusters_10p"),
                    "mixed_10p": c.get("has_mixed_print_hw_clusters_10p"),
                })
        except (OSError, json.JSONDecodeError):
            pass

    return {
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "max_tries": max_tries,
        "index_categories": index_categories,
        "rows": rows,
    }


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ArchiveOCRBench · Internal Strata &amp; Acquisition Review Sheet</title>
<style>
:root {
  --bg: #ede4d5;
  --surface: #f6f2eb;
  --tan: #e5dccb;
  --light-tan: #d9d3c7;
  --dark-tan: #bcb5a7;
  --masthead: #242424;
  --ink: rgba(0, 0, 0, .82);
  --dim: #5e5a53;
  --orange: #ce4f25;
  --orange-soft: rgba(206, 79, 37, .12);
  --blue: #229fe2;
  --blue-soft: rgba(34, 159, 226, .12);
  --blue-ink: #0d5e85;
  --ochre: #9a5512;
  --ochre-soft: rgba(154, 85, 18, .12);
  --serif: "Adelle", "Bitter", "Rockwell", Georgia, serif;
  --sans: "Adelle Sans", "Source Sans 3", "Helvetica Neue", Arial, sans-serif;
  --mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--ink); font: 400 15px/1.55 var(--serif); }
a { color: var(--blue-ink); text-decoration: underline; text-underline-offset: 2px; }
a:hover { color: var(--orange); }
header.masthead {
  background: var(--masthead);
  color: #f6f2eb;
  border-bottom: 3px solid var(--orange);
  padding: 1.15rem 1.25rem 1rem;
}
.masthead-inner { width: 100%; margin: 0 auto; display: flex; flex-wrap: wrap; gap: .75rem 1.5rem; align-items: flex-end; justify-content: space-between; }
.kicker { font: 700 .72rem/1.2 var(--sans); letter-spacing: .09em; text-transform: uppercase; color: var(--orange); margin: 0 0 .25rem; }
h1 { font: 800 1.55rem/1.15 var(--sans); margin: 0 0 .25rem; color: #fff; }
.subtitle { font: italic 400 .93rem/1.4 var(--serif); color: #d9d3c7; margin: 0; max-width: 96ch; }
.nav-links { display: flex; gap: 1.25rem; font: 700 .74rem/1 var(--sans); letter-spacing: .07em; text-transform: uppercase; }
.nav-links a { color: #f6f2eb; text-decoration: none; border-bottom: 2px solid transparent; padding-bottom: 3px; }
.nav-links a:hover { border-color: var(--orange); color: #fff; }

main { width: 100%; margin: 0 auto; padding: 1rem 1.25rem 2.5rem; }
.section-bar { width: 40px; height: 8px; background: #333; margin-bottom: .45rem; }
.note-box {
  background: var(--surface);
  border: 1px solid var(--light-tan);
  border-left: 4px solid var(--orange);
  padding: .6rem .9rem;
  margin-bottom: .85rem;
  font-size: .88rem;
}
.card {
  background: var(--surface);
  border: 1px solid var(--light-tan);
  border-radius: 0;
  padding: .85rem 1rem;
}
.controls { display: grid; gap: .75rem; margin-bottom: .9rem; }
.filter-row { display: flex; flex-wrap: wrap; gap: .4rem .45rem; align-items: center; }
.filter-label { font: 700 .72rem/1 var(--sans); letter-spacing: .07em; text-transform: uppercase; color: var(--dim); margin-right: .35rem; min-width: 76px; }
.pill {
  appearance: none;
  border: 1px solid var(--dark-tan);
  background: #fff;
  color: var(--ink);
  border-radius: 4em;
  padding: .28rem .75rem;
  font: 700 .76rem/1.2 var(--sans);
  cursor: pointer;
}
.pill:hover { border-color: var(--orange); }
.pill[aria-pressed="true"] { background: var(--orange); border-color: var(--orange); color: #fff; }
.toolbar { display: flex; flex-wrap: wrap; gap: .65rem; align-items: center; justify-content: space-between; padding-top: .35rem; border-top: 1px solid var(--light-tan); }
.search-input {
  flex: 1 1 320px;
  max-width: 520px;
  padding: .42rem .75rem;
  border: 1px solid var(--dark-tan);
  background: #fff;
  font: 400 .9rem/1.3 var(--sans);
  color: var(--ink);
  border-radius: 0;
}
.search-input:focus { outline: 2px solid var(--orange); outline-offset: -1px; }
.btn {
  appearance: none;
  border: 1px solid #333;
  background: var(--surface);
  color: var(--ink);
  padding: .38rem .8rem;
  font: 700 .76rem/1.2 var(--sans);
  letter-spacing: .04em;
  text-transform: uppercase;
  cursor: pointer;
  border-radius: 0;
}
.btn:hover { background: #333; color: #fff; }
.summary-line { font: 400 .92rem/1.45 var(--serif); color: var(--dim); margin: .25rem 0 .85rem; }
.summary-line strong { color: var(--ink); }

.table-wrap { overflow-x: auto; border: 1px solid var(--light-tan); background: #fff; }
table { width: 100%; border-collapse: collapse; font: 400 .81rem/1.38 var(--sans); table-layout: auto; }
thead th {
  position: sticky;
  top: 0;
  background: #2e2e2e;
  color: #f6f2eb;
  text-align: left;
  padding: .46rem .42rem;
  font: 700 .69rem/1.2 var(--sans);
  letter-spacing: .04em;
  text-transform: uppercase;
  white-space: nowrap;
  cursor: pointer;
  user-select: none;
  border-bottom: 2px solid var(--orange);
}
thead th:hover { background: #3d3d3d; }
thead th.num, tbody td.num { text-align: right; font-variant-numeric: tabular-nums; }
thead th.col-narrow, tbody td.col-narrow { width: 1%; white-space: nowrap; }
thead th.col-tries, tbody td.col-tries { width: 48px; text-align: center; white-space: nowrap; padding-left: .28rem; padding-right: .28rem; }
tbody td.col-lang { max-width: 118px; }
tbody td.col-slot { min-width: 155px; max-width: 245px; }
tbody td.col-sp { max-width: 115px; }
tbody td.col-strata { width: 1%; max-width: 125px; }
thead th .sort-ind { margin-left: .22rem; opacity: .55; font-size: .68rem; }
thead th.is-sorted .sort-ind { opacity: 1; color: var(--orange); }
tbody td { padding: .42rem .42rem; border-bottom: 1px solid var(--light-tan); vertical-align: top; }
tbody tr:nth-child(even) { background: #faf7f1; }
tbody tr:hover { background: #f6e2c2; }

.slot-title { font-weight: 700; color: var(--ink); }
.slot-sub { font-size: .75rem; color: var(--dim); margin-top: 1px; }
.slot-id { font: 400 .7rem/1.2 var(--mono); color: var(--dim); word-break: break-all; }
.badge {
  display: inline-block;
  padding: .1rem .34rem;
  border: 1px solid var(--dark-tan);
  background: var(--surface);
  color: var(--ink);
  font: 700 .65rem/1.2 var(--sans);
  letter-spacing: .03em;
  text-transform: uppercase;
  white-space: nowrap;
}
.badge + .badge { margin-left: .2rem; }
.badge.is-covered { border-color: var(--blue); background: var(--blue-soft); color: var(--blue-ink); }
.badge.is-open { border-color: var(--dark-tan); background: #fff; color: var(--dim); }
.badge.is-held { border-color: var(--ochre); background: var(--ochre-soft); color: var(--ochre); }
.badge.is-stop { border-color: var(--orange); background: var(--orange-soft); color: #9c3412; }
.badge.is-t1 { border-color: #333; background: var(--tan); color: var(--ink); }
.chip {
  display: inline-block;
  margin: 0 .2rem .18rem 0;
  padding: .06rem .3rem;
  border: 1px solid var(--dark-tan);
  background: var(--surface);
  font: 600 .7rem/1.2 var(--mono);
  white-space: nowrap;
}

.detail-cell { min-width: 240px; font-size: .78rem; overflow-wrap: anywhere; word-break: break-word; }
.detail-block { margin-bottom: .35rem; }
.detail-block:last-child { margin-bottom: 0; }
.detail-k { font-weight: 700; color: var(--ink); }
.followup-item {
  border-left: 3px solid var(--ochre);
  padding: .2rem .45rem;
  margin: .25rem 0;
  background: rgba(154, 85, 18, .06);
}
.known-src {
  border-left: 3px solid var(--blue);
  padding: .2rem .45rem;
  margin: .25rem 0;
  background: rgba(34, 159, 226, .06);
}
details.tries-details { margin-top: .25rem; }
details.tries-details summary {
  cursor: pointer;
  font-weight: 700;
  color: var(--blue-ink);
  font-size: .78rem;
}
.try-entry {
  border-left: 2px solid var(--dark-tan);
  padding: .2rem 0 .2rem .5rem;
  margin: .3rem 0;
  font-size: .78rem;
}
.try-date { font-family: var(--mono); font-weight: 700; color: var(--dim); }
.try-reopen { color: var(--ochre); margin-top: 2px; }

footer {
  background: var(--masthead);
  color: #d9d3c7;
  border-top: 4px solid var(--orange);
  padding: 1.25rem 2rem;
  font-size: .85rem;
}
.footer-inner { width: 100%; margin: 0 auto; display: flex; flex-wrap: wrap; justify-content: space-between; gap: .75rem; }
</style>
</head>
<body>
<header class="masthead">
  <div class="masthead-inner">
    <div>
      <p class="kicker">ArchiveOCRBench · Internal Review Sheet</p>
      <h1>All Strata &amp; Acquisition Progress Sheet</h1>
      <p class="subtitle">Sortable master table across Tiers 1.a, 1.b, 2, 3, 4 (benchmark formats &amp; 3× expansion), and retired gaps — plus the live 7-category ArchiveOCR-Index v1.0 scorecard, search attempt histories, manual follow-up leads, and measured OCR scores.</p>
    </div>
    <nav class="nav-links" aria-label="Related sheets">
      <a href="index.html">Internal Bench Dashboard</a>
    </nav>
  </div>
</header>

<main>
  <div class="section-bar"></div>
  <div class="note-box">
    <strong>Internal working sheet (Option A sealed holdout):</strong> This view includes full leads, click-through URLs, and failed-attempt notes for owner review and acquisition triage. It lives only in <code>ArchiveOCRBench/site/</code> and is never exported to <code>public/</code>. <strong>Est. Likelihood</strong> is a rough heuristic based on prior attempts against the 3-attempt cap, modality (type vs. handwriting), and whether a candidate source or manual follow-up lead is already in hand.
  </div>

  <section class="card" id="index-cat-card" style="margin-bottom:1.1rem; padding:1rem 1.2rem;">
    <div style="display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:.5rem; margin-bottom:.65rem;">
      <strong style="font-family:var(--mono); font-size:.82rem; letter-spacing:.04em; text-transform:uppercase; color:var(--navy);">ArchiveOCR-Index v1.0 · All 7 Categories (15×10 target · 10 floor · ≤2/script)</strong>
      <span style="font-size:.76rem; color:var(--muted);">Source: <code>ai_index_targets.json</code></span>
    </div>
    <div id="index-cat-grid" style="display:grid; grid-template-columns:repeat(auto-fit, minmax(210px, 1fr)); gap:.55rem;"></div>
  </section>

  <section class="card">
    <div class="controls">
      <div class="filter-row" id="tier-filters"><span class="filter-label">Tier</span></div>
      <div class="filter-row" id="status-filters"><span class="filter-label">Status</span></div>
      <div class="filter-row" id="modality-filters"><span class="filter-label">Modality</span></div>
      <div class="filter-row" id="likelihood-filters"><span class="filter-label">Likelihood</span></div>
      <div class="toolbar">
        <input type="search" class="search-input" id="search-box" placeholder="Search language, slot, script, stratum ID, lead, follow-up, or attempt reason…">
        <div style="display:flex; gap:.5rem; flex-wrap:wrap;">
          <button type="button" class="btn" id="toggle-details-btn">Expand All Logs</button>
          <button type="button" class="btn" id="reset-btn">Reset Filters</button>
          <button type="button" class="btn" id="export-csv-btn">Export CSV</button>
        </div>
      </div>
    </div>
    <p class="summary-line" id="summary-line" aria-live="polite"></p>
    <div class="table-wrap">
      <table id="strata-table">
        <thead>
          <tr id="table-head-row"></tr>
        </thead>
        <tbody id="table-body"></tbody>
      </table>
    </div>
  </section>
</main>

<footer>
  <div class="footer-inner">
    <span>Generated <strong id="gen-ts"></strong> from <code>bench_coverage_plan.json</code>, live manifests, and <code>W52.bench-expand-clickthroughs/</code>.</span>
    <span>ArchiveOCRBench · Internal Review Sheet</span>
  </div>
</footer>

<script id="sheet-data" type="application/json">__DATA_JSON__</script>
<script>
const DATA = JSON.parse(document.getElementById("sheet-data").textContent);
document.getElementById("gen-ts").textContent = DATA.generated_at;

const state = {
  tier: "all",
  status: "all",
  modality: "all",
  likelihood: "all",
  query: "",
  sortKey: "default",
  sortDir: 1,
  expandAll: false,
};

const COLUMNS = [
  { key: "tier_sort", label: "Tier", cls: "col-narrow" },
  { key: "language", label: "Language" },
  { key: "title", label: "Slot / Stratum" },
  { key: "modality", label: "Modality", cls: "col-narrow" },
  { key: "script", label: "Script & Period" },
  { key: "status_sort", label: "Status", cls: "col-narrow" },
  { key: "attempts", label: "Tries", cls: "col-tries", title: "Recorded engine search attempts / max attempts" },
  { key: "live_attempts", label: "Live", cls: "col-tries", title: "Recorded live-session (Stanford / login portal / debug Chrome) attempts" },
  { key: "fill_likelihood_pct", label: "Likelihood", cls: "col-narrow", title: "Rough heuristic likelihood of finding a qualifying source with more attempts" },
  { key: "detail_count", label: "Leads, Manual Follow-Ups & Attempt Log" },
  { key: "pages_total", label: "Strata / Pages", num: true, cls: "col-narrow" },
  { key: "best_cloud_nes", label: "Cloud / Local", num: true, cls: "col-narrow" },
];

const URL_RE = /(https?:\/\/[^\s<>"')]+)/g;
function appendLinkedText(parent, text) {
  if (!text) return;
  const parts = String(text).split(URL_RE);
  parts.forEach((part, idx) => {
    if (idx % 2 === 1) {
      const a = document.createElement("a");
      a.href = part;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = part.length > 64 ? part.slice(0, 61) + "…" : part;
      a.title = part;
      parent.append(a);
    } else if (part) {
      parent.append(document.createTextNode(part));
    }
  });
}

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function badge(text, cls = "") {
  return el("span", text, "badge" + (cls ? " " + cls : ""));
}

function pct(v) {
  return v == null ? "—" : (v * 100).toFixed(1) + "%";
}

// Precompute search haystack and detail count
DATA.rows.forEach(r => {
  r.detail_count = (r.tries ? r.tries.length : 0)
    + (r.manual_followups ? r.manual_followups.length * 3 : 0)
    + (r.known_source ? 3 : 0)
    + (r.lead ? 1 : 0);
  const parts = [
    r.tier, r.language, r.language_id, r.slot_id, r.title, r.subtitle,
    r.modality, r.script, r.period, r.status_label, r.fill_likelihood_label,
    r.lead, r.notes, r.substituted_from,
    ...(r.strata || []).map(s => s.id),
    ...(r.tries || []).flatMap(t => [t.date, t.reason, t.reopen]),
    ...(r.manual_followups || []).flatMap(f => [f.id, f.title, f.status, f.access, f.blocker, f.url]),
    r.known_source ? [r.known_source.url, r.known_source.evidence].join(" ") : "",
  ];
  r._haystack = parts.filter(Boolean).join(" ").toLowerCase();
});

function renderPills(hostId, items, stateKey) {
  const host = document.getElementById(hostId);
  const label = host.querySelector(".filter-label");
  host.replaceChildren(label);
  items.forEach(([val, text]) => {
    const b = el("button", text, "pill");
    b.type = "button";
    b.setAttribute("aria-pressed", String(state[stateKey] === val));
    b.addEventListener("click", () => {
      state[stateKey] = val;
      renderAll();
    });
    host.append(b);
  });
}

const isShortCovered = r => r.status === "covered" && r.pages_total > 0 && r.pages_total < 10;

function filteredRows() {
  const q = state.query.trim().toLowerCase();
  return DATA.rows.filter(r => {
    if (state.tier !== "all" && r.tier_group !== state.tier) return false;
    if (state.status === "open_any" && !["open", "held", "exhausted"].includes(r.status)) return false;
    if (state.status === "open" && r.status !== "open") return false;
    if (state.status === "held" && r.status !== "held") return false;
    if (state.status === "exhausted" && r.status !== "exhausted") return false;
    if (state.status === "short_covered" && !isShortCovered(r)) return false;
    if (state.status === "needs_live" && !(["open", "held", "exhausted"].includes(r.status) && (r.live_attempts || 0) === 0)) return false;
    if (state.status === "covered" && r.status !== "covered") return false;
    if (state.status === "retired" && r.status !== "retired") return false;
    if (state.modality !== "all" && r.modality.toLowerCase() !== state.modality) return false;
    if (state.likelihood === "high" && !["high", "moderate_high"].includes(r.fill_likelihood)) return false;
    if (state.likelihood === "moderate" && r.fill_likelihood !== "moderate") return false;
    if (state.likelihood === "low" && r.fill_likelihood !== "low") return false;
    if (state.likelihood === "very_low" && r.fill_likelihood !== "very_low") return false;
    if (q && !r._haystack.includes(q)) return false;
    return true;
  });
}

function sortedRows(rows) {
  const copy = rows.slice();
  const dir = state.sortDir;
  copy.sort((a, b) => {
    if (state.sortKey === "default") {
      if (a.status_sort !== b.status_sort) return a.status_sort - b.status_sort;
      if (a.tier_sort !== b.tier_sort) return a.tier_sort - b.tier_sort;
      if (a.fill_likelihood_pct !== b.fill_likelihood_pct) return b.fill_likelihood_pct - a.fill_likelihood_pct;
      return a.language.localeCompare(b.language) || a.title.localeCompare(b.title);
    }
    const k = state.sortKey;
    const av = a[k], bv = b[k];
    if (av == null && bv == null) return 0;
    if (av == null) return 1;
    if (bv == null) return -1;
    if (typeof av === "number" && typeof bv === "number") return (av - bv) * dir;
    return String(av).localeCompare(String(bv)) * dir;
  });
  return copy;
}

function renderHeader() {
  const tr = document.getElementById("table-head-row");
  tr.replaceChildren();
  COLUMNS.forEach(col => {
    const classes = [col.num ? "num" : "", col.cls || "", state.sortKey === col.key ? "is-sorted" : ""].filter(Boolean).join(" ");
    const th = el("th", null, classes);
    if (col.title) th.title = col.title;
    th.append(document.createTextNode(col.label));
    const ind = el("span", state.sortKey === col.key ? (state.sortDir === 1 ? "▲" : "▼") : "⇅", "sort-ind");
    th.append(ind);
    th.addEventListener("click", () => {
      if (state.sortKey === col.key) state.sortDir *= -1;
      else {
        state.sortKey = col.key;
        state.sortDir = (col.key === "fill_likelihood_pct" || col.key === "pages_total" || col.key === "best_cloud_nes" || col.key === "attempts") ? -1 : 1;
      }
      renderAll();
    });
    tr.append(th);
  });
}

function renderDetailCell(r) {
  const td = el("td", null, "detail-cell");

  if (r.known_source) {
    const ks = el("div", null, "known-src");
    ks.append(el("span", "Known source ", "detail-k"), badge(r.known_source.date || "logged", "is-covered"), document.createTextNode(" "));
    if (r.known_source.url) appendLinkedText(ks, r.known_source.url);
    if (r.known_source.evidence) {
      const ev = el("div", r.known_source.evidence);
      ev.style.marginTop = "2px";
      ks.append(ev);
    }
    td.append(ks);
  }

  if (r.fallback_candidates && r.fallback_candidates.length) {
    const det = el("details", null, "tries-details");
    if (state.expandAll) det.open = true;
    det.append(el("summary", `Scarce fallback candidates (${r.fallback_candidates.length} on hand after Try 3)`));
    r.fallback_candidates.forEach(fb => {
      const te = el("div", null, "try-entry");
      te.append(badge(`Grp ${fb.group || "?"}`, "is-open"), document.createTextNode(" "), badge(`${fb.pages || "?"}p`, "is-held"), document.createTextNode(" "));
      if (fb.tier) te.append(badge(fb.tier, "is-t1"), document.createTextNode(" "));
      appendLinkedText(te, fb.source || "");
      if (fb.url) {
        te.append(document.createTextNode(" · "));
        appendLinkedText(te, fb.url);
      }
      det.append(te);
    });
    td.append(det);
  }

  if (r.manual_followups && r.manual_followups.length) {
    r.manual_followups.forEach(f => {
      const box = el("div", null, "followup-item");
      box.append(el("span", "Manual follow-up: ", "detail-k"), badge(f.status, f.in_hand ? "is-held" : "is-covered"), document.createTextNode(" "));
      if (f.access) box.append(badge(f.access, "is-open"), document.createTextNode(" "));
      if (f.url) {
        const a = el("a", f.title);
        a.href = f.url; a.target = "_blank"; a.rel = "noopener noreferrer";
        box.append(a);
      } else {
        box.append(document.createTextNode(f.title));
      }
      if (f.blocker) {
        const bl = el("div", `Blocker: ${f.blocker}`);
        bl.style.fontSize = ".76rem"; bl.style.color = "var(--dim)";
        box.append(bl);
      }
      if (f.what_to_download) {
        const dl = el("div", `Action: ${f.what_to_download}`);
        dl.style.fontSize = ".76rem";
        box.append(dl);
      }
      td.append(box);
    });
  }

  if (r.lead) {
    const b = el("div", null, "detail-block");
    b.append(el("span", "Lead: ", "detail-k"));
    appendLinkedText(b, r.lead);
    td.append(b);
  }

  if (r.notes) {
    const b = el("div", null, "detail-block");
    b.append(el("span", r.status === "retired" ? "Retirement reason: " : "Notes: ", "detail-k"));
    appendLinkedText(b, r.notes);
    td.append(b);
  }

  if (r.substituted_from) {
    const b = el("div", null, "detail-block");
    b.append(el("span", "Substituted from: ", "detail-k"), el("code", r.substituted_from));
    td.append(b);
  }

  if (r.live_tries && r.live_tries.length) {
    const det = el("details", null, "tries-details");
    if (state.expandAll) det.open = true;
    det.append(el("summary", `Live-session attempts (${r.live_tries.length} Stanford/portal ${r.live_tries.length === 1 ? "try" : "tries"})`));
    r.live_tries.forEach((t, idx) => {
      const te = el("div", null, "try-entry");
      te.append(el("span", `Live ${idx + 1} · ${t.date || "?"} `, "try-date"));
      if (t.outcome) te.append(badge(t.outcome, t.outcome === "lead_logged" ? "is-covered" : t.outcome === "already_in_clickthroughs" ? "is-held" : "is-open"), document.createTextNode(" "));
      if (t.lead_id) te.append(el("code", t.lead_id), document.createTextNode(" · "));
      if (t.portals && t.portals.length) te.append(el("em", `[${t.portals.join(", ")}] `));
      appendLinkedText(te, t.reason || "");
      det.append(te);
    });
    td.append(det);
  }

  if (r.tries && r.tries.length) {
    const det = el("details", null, "tries-details");
    if (state.expandAll) det.open = true;
    det.append(el("summary", `Attempt history (${r.tries.length} recorded ${r.tries.length === 1 ? "try" : "tries"})`));
    r.tries.forEach((t, idx) => {
      const te = el("div", null, "try-entry");
      te.append(el("span", `Try ${idx + 1} · ${t.date || "?"}: `, "try-date"));
      appendLinkedText(te, t.reason || "");
      if (t.reopen) {
        const ro = el("div", null, "try-reopen");
        ro.append(el("strong", "Reopen if: "), document.createTextNode(t.reopen));
        te.append(ro);
      }
      det.append(te);
    });
    td.append(det);
  }

  if (!td.childNodes.length) td.textContent = "—";
  return td;
}

function renderIndexCategories() {
  const grid = document.getElementById("index-cat-grid");
  if (!grid) return;
  grid.replaceChildren();
  const cats = DATA.index_categories || [];
  for (const c of cats) {
    const box = el("div", null, null);
    box.style.cssText = "background:var(--bg); border:1px solid var(--border); border-radius:6px; padding:.55rem .7rem; font-size:.78rem;";
    const stColor = c.status === "ready" ? "#1e6f43" : (c.status === "meets_normal_min" ? "#25578d" : "#a34a00");
    const head = el("div", null, null);
    head.style.cssText = "display:flex; justify-content:space-between; align-items:center; gap:.4rem; margin-bottom:.25rem;";
    const lbl = el("strong", c.label + (c.conditional ? " *" : ""));
    lbl.style.fontSize = ".79rem";
    const st = el("span", c.status);
    st.style.cssText = `font-family:var(--mono); font-size:.69rem; font-weight:700; color:${stColor};`;
    head.append(lbl, st);
    const meta = el("div", `Capped: ${c.capped_10p}/${c.target} (uncapped ${c.uncapped_10p}, pend ${c.pending_10p})`);
    meta.style.cssText = "font-family:var(--mono); font-size:.72rem; color:var(--muted);";
    box.append(head, meta);
    if (c.marg_10p != null || c.mixed_10p != null) {
      const sub = el("div", `marg10p=${c.marg_10p ?? 0} · mixed10p=${c.mixed_10p ?? 0}`);
      sub.style.cssText = "font-family:var(--mono); font-size:.7rem; color:var(--muted); margin-top:.15rem;";
      box.append(sub);
    }
    grid.append(box);
  }
}

function renderAll() {
  renderIndexCategories();
  const all = DATA.rows;
  renderPills("tier-filters", [
    ["all", `All (${all.length})`],
    ["1.a", `Tier 1.a (${all.filter(r => r.tier_group === "1.a").length})`],
    ["1.b", `Tier 1.b (${all.filter(r => r.tier_group === "1.b").length})`],
    ["2", `Tier 2 (${all.filter(r => r.tier_group === "2").length})`],
    ["3", `Tier 3 (${all.filter(r => r.tier_group === "3").length})`],
    ["4", `Tier 4 (${all.filter(r => r.tier_group === "4").length})`],
    ["retired", `Retired (${all.filter(r => r.tier_group === "retired").length})`],
  ], "tier");

  renderPills("status-filters", [
    ["all", `All (${all.length})`],
    ["open_any", `All Open (${all.filter(r => ["open", "held", "exhausted"].includes(r.status)).length})`],
    ["open", `Open (${all.filter(r => r.status === "open").length})`],
    ["held", `Held · Manual Follow-up (${all.filter(r => r.status === "held").length})`],
    ["exhausted", `Exhausted 3/3 (${all.filter(r => r.status === "exhausted").length})`],
    ["short_covered", `Short (<10p) (${all.filter(isShortCovered).length})`],
    ["needs_live", `Needs Live Try (${all.filter(r => ["open", "held", "exhausted"].includes(r.status) && (r.live_attempts || 0) === 0).length})`],
    ["covered", `Covered (${all.filter(r => r.status === "covered").length})`],
  ], "status");

  renderPills("modality-filters", [
    ["all", "All"],
    ["handwriting", "Handwriting"],
    ["type", "Type"],
  ], "modality");

  renderPills("likelihood-filters", [
    ["all", "All"],
    ["high", "High / Mod–High"],
    ["moderate", "Moderate"],
    ["low", "Low"],
    ["very_low", "Very low"],
  ], "likelihood");

  renderHeader();

  const rows = sortedRows(filteredRows());
  const openN = rows.filter(r => r.status === "open").length;
  const heldN = rows.filter(r => r.status === "held").length;
  const exhN = rows.filter(r => r.status === "exhausted").length;
  const shortN = rows.filter(isShortCovered).length;
  const covN = rows.filter(r => r.status === "covered").length;
  const sumEl = document.getElementById("summary-line");
  sumEl.innerHTML = `Showing <strong>${rows.length}</strong> of ${all.length} rows — <strong>${openN}</strong> open, <strong>${heldN}</strong> held for manual follow-up, <strong>${exhN}</strong> exhausted (3/3), <strong>${covN}</strong> covered${shortN ? ` (<strong>${shortN}</strong> &lt;10p)` : ""}. Click any column header to sort.`;

  const tb = document.getElementById("table-body");
  tb.replaceChildren();
  rows.forEach(r => {
    const tr = tb.insertRow();

    const tdTier = tr.insertCell();
    tdTier.className = "col-narrow";
    tdTier.append(badge(r.tier, r.tier_group === "1.a" || r.tier_group === "1.b" ? "is-t1" : (r.tier_group === "retired" ? "is-stop" : "is-open")));

    const tdLang = tr.insertCell();
    tdLang.className = "col-lang";
    tdLang.textContent = r.language;

    const tdTitle = tr.insertCell();
    tdTitle.className = "col-slot";
    tdTitle.append(el("div", r.title, "slot-title"));
    if (r.subtitle) tdTitle.append(el("div", r.subtitle, "slot-sub"));
    if (r.slot_id) tdTitle.append(el("div", r.slot_id, "slot-id"));

    const tdMod = tr.insertCell();
    tdMod.className = "col-narrow";
    tdMod.textContent = r.modality === "Handwriting" ? "Handwriting" : r.modality;

    const tdSP = tr.insertCell();
    tdSP.className = "col-sp";
    tdSP.textContent = [r.script, r.period && r.period !== "—" ? r.period : ""].filter(Boolean).join(" · ") || "—";

    const tdSt = tr.insertCell();
    tdSt.className = "col-narrow";
    const stCls = r.status === "covered" ? "is-covered" : r.status === "held" ? "is-held" : (r.status === "exhausted" || r.status === "retired") ? "is-stop" : "is-open";
    const shortStatus = r.status === "held" ? "Held" : r.status === "exhausted" ? "Exhausted" : r.status_label;
    tdSt.append(badge(shortStatus, stCls));
    if (isShortCovered(r)) tdSt.append(document.createTextNode(" "), badge("<10p", "is-held"));
    if (r.saturated) tdSt.append(document.createTextNode(" "), badge("Sat", "is-held"));
    if (r.hard_flag) tdSt.append(document.createTextNode(" "), badge("Hard", "is-stop"));

    const tdAtt = tr.insertCell();
    tdAtt.className = "col-tries";
    if (r.status === "covered") {
      tdAtt.textContent = r.attempts > 0 ? `${r.attempts}p` : "—";
      if (r.attempts > 0) tdAtt.title = `${r.attempts} failed attempt(s) before covering`;
    } else {
      tdAtt.textContent = `${r.attempts}/${r.max_attempts}`;
    }

    const tdLive = tr.insertCell();
    tdLive.className = "col-tries";
    if (r.status === "covered") {
      tdLive.textContent = (r.live_attempts || 0) > 0 ? `${r.live_attempts}p` : "—";
    } else {
      tdLive.textContent = `${r.live_attempts || 0}/3`;
    }

    const tdLik = tr.insertCell();
    tdLik.className = "col-narrow";
    if (r.fill_likelihood_label) {
      const lCls = (r.fill_likelihood === "high" || r.fill_likelihood === "moderate_high") ? "is-covered"
        : r.fill_likelihood === "moderate" ? "is-held"
        : r.fill_likelihood === "very_low" ? "is-stop" : "is-open";
      const b = badge(r.fill_likelihood_label, lCls);
      if (r.fill_likelihood_note) b.title = r.fill_likelihood_note;
      tdLik.append(b);
    } else {
      tdLik.textContent = "—";
    }

    tr.append(renderDetailCell(r));

    const tdStrata = tr.insertCell();
    tdStrata.className = "num col-strata";
    if (r.strata && r.strata.length) {
      const wrap = el("div");
      r.strata.forEach(s => wrap.append(el("span", `${s.id} (${s.pages}p)`, "chip")));
      tdStrata.append(wrap);
    } else {
      tdStrata.textContent = "—";
    }

    const tdScores = tr.insertCell();
    tdScores.className = "num col-narrow";
    if (r.best_cloud_nes != null || r.best_local_nes != null) {
      tdScores.textContent = `${pct(r.best_cloud_nes)} / ${pct(r.best_local_nes)}`;
    } else {
      tdScores.textContent = "—";
    }
  });
}

document.getElementById("search-box").addEventListener("input", e => {
  state.query = e.target.value;
  renderAll();
});

document.getElementById("toggle-details-btn").addEventListener("click", e => {
  state.expandAll = !state.expandAll;
  e.target.textContent = state.expandAll ? "Collapse All Logs" : "Expand All Logs";
  renderAll();
});

document.getElementById("reset-btn").addEventListener("click", () => {
  state.tier = "all"; state.status = "all"; state.modality = "all"; state.likelihood = "all";
  state.query = ""; state.sortKey = "default"; state.sortDir = 1;
  document.getElementById("search-box").value = "";
  renderAll();
});

document.getElementById("export-csv-btn").addEventListener("click", () => {
  const rows = sortedRows(filteredRows());
  const headers = ["Tier", "Language", "SlotID", "Title", "Modality", "Script", "Period", "Status", "Attempts", "MaxAttempts", "EstLikelihood", "Strata", "Pages", "BestCloudNES", "BestLocalNES", "Lead", "ManualFollowUps", "AttemptReasons"];
  const esc = v => `"${String(v == null ? "" : v).replace(/"/g, '""')}"`;
  const lines = [headers.map(esc).join(",")];
  rows.forEach(r => {
    lines.push([
      r.tier, r.language, r.slot_id, r.title, r.modality, r.script, r.period, r.status_label,
      r.attempts, r.max_attempts, r.fill_likelihood_label || "",
      (r.strata || []).map(s => s.id).join(" "), r.pages_total,
      r.best_cloud_nes != null ? (r.best_cloud_nes * 100).toFixed(1) : "",
      r.best_local_nes != null ? (r.best_local_nes * 100).toFixed(1) : "",
      r.lead,
      (r.manual_followups || []).map(f => `${f.id} (${f.status}): ${f.title} ${f.url}`).join(" | "),
      (r.tries || []).map((t, i) => `Try ${i + 1} (${t.date}): ${t.reason}`).join(" | "),
    ].map(esc).join(","));
  });
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `archiveocrbench-strata-sheet-${DATA.generated_at.slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
});

renderAll();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build internal sortable ArchiveOCRBench strata review sheet.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output HTML path")
    args = parser.parse_args()

    payload = build_rows()
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__DATA_JSON__", data_json)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"wrote {args.output} ({len(payload['rows'])} rows)")


if __name__ == "__main__":
    main()
