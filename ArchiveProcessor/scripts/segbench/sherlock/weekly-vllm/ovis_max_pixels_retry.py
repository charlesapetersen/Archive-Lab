#!/usr/bin/env python3
"""Score and apply W52.ovis-max-pixels-retry-capped (Option C fallback) results.

Verifies every frozen baseline reply SHA-256 and retry reply against the fetched
Sherlock bundle `ovisocr3-max-pixels-retry-20261224` (batch `20261224-233558`,
job `57014920`), reproduces the baseline metrics for each of the 41 affected
(pack_name, stratum) rows across 26 `ext-*.json` reports, scores the Option-C
merged results (uncapped default, falling back to flat `mm_processor_kwargs.max_pixels=8294400`
only on above-limit errored/capped pages), writes the aggregate report JSON + Markdown
card, and with `--apply` updates the 26 `ext-*.json` files in place while retaining
`uncapped_baseline` and `max_pixels_fallback` provenance on each updated row.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
sys.path.insert(0, str(HERE.parents[1] / "colab"))
sys.path.insert(0, str(HERE.parents[1] / "corpus"))
sys.path.insert(0, str(HERE.parents[1]))

import ext_colab_batch as B  # noqa: E402
import ext_colab_score as ECS  # noqa: E402
import ocr_panel_score as S  # noqa: E402

KEY = "ovisocr3"
MAX_PIXELS = 2880 ** 2
TREATMENT = {"mm_processor_kwargs": {"max_pixels": MAX_PIXELS}}
TERMINAL = ("ok", "cap", "error")
ARTIFACTS = Path.home() / ".local/state/archive-autonomous/artifacts"
DEFAULT_FREEZE = ARTIFACTS / "ovisocr3-max-pixels-retry-20261224/retry-freeze.json"
DEFAULT_FETCHED = ARTIFACTS / "sherlock-weekly-vllm-20261224b/results/ovisocr3-max-pixels-retry-20261224"
DEFAULT_SH22 = ARTIFACTS / "sherlock-weekly-vllm-20261222/results"
DEFAULT_SH22_RERUN = ARTIFACTS / "sherlock-weekly-vllm-20261222-rerun/results"
RESULTS_DIR = REPO / "ArchiveProcessor/segbench-results/bench-corpus"
REPORT_JSON = RESULTS_DIR / "ovisocr3-max-pixels-retry-20261224.json"
REPORT_MD = RESULTS_DIR / "ovisocr3-max-pixels-retry-20261224.md"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_source_result(source_pack: str, sh22_root: Path, sh22_rerun_root: Path, sample_page_id: str | None = None, sample_sha: str | None = None) -> Path:
    candidates = [
        sh22_rerun_root / source_pack / "ext" / KEY,
        sh22_root / source_pack / "ext" / KEY,
        ARTIFACTS / source_pack / "ext" / KEY,
    ]
    if sample_page_id and sample_sha:
        for cand in candidates:
            rp = cand / "results/ocr" / KEY / f"{sample_page_id}.json"
            if rp.is_file() and sha256_file(rp) == sample_sha:
                return cand
    for cand in candidates:
        if (cand / "status.json").is_file() and (sample_page_id is None or (cand / "results/ocr" / KEY / f"{sample_page_id}.json").is_file()):
            return cand
    raise FileNotFoundError(f"Cannot locate baseline OvisOCR3 results for {source_pack}")


def load_reply(cand_dir: Path, page_id: str, stratum: str | None = None, image_sha: str | None = None) -> dict:
    p = cand_dir / "results/ocr" / KEY / f"{page_id}.json"
    rec = read_json(p)
    if rec.get("id") != page_id or rec.get("status") not in TERMINAL:
        raise ValueError(f"Bad reply record: {p}")
    if stratum is not None and rec.get("stratum") != stratum:
        raise ValueError(f"Stratum mismatch in {p}: {rec.get('stratum')} != {stratum}")
    if image_sha is not None and rec.get("sha256") != image_sha:
        raise ValueError(f"Image SHA mismatch in {p}: {rec.get('sha256')} != {image_sha}")
    return rec


def score_page_records(records_with_truth: list[tuple[dict, str]]) -> dict:
    nes_vals, wf1_vals = [], []
    non_cap_nes, non_cap_wf1 = [], []
    with_text = 0
    cap_pages = 0
    error_pages = 0
    chars_read = 0
    truth_chars = 0
    for rec, truth in records_with_truth:
        raw = rec.get("raw") or ""
        status = rec["status"]
        sc = S.score(truth, raw, "extension-v1")
        nes_vals.append(sc["nes"])
        wf1_vals.append(sc["word_f1"])
        if raw.strip():
            with_text += 1
        if status == "cap":
            cap_pages += 1
        elif status == "error":
            error_pages += 1
        else:
            non_cap_nes.append(sc["nes"])
            non_cap_wf1.append(sc["word_f1"])
        chars_read += len(raw)
        truth_chars += len(truth)
    n = len(records_with_truth)
    return {
        "pages": n,
        "with_text": with_text,
        "nes": sum(nes_vals) / n,
        "word_f1": sum(wf1_vals) / n,
        "chars_read": chars_read,
        "truth_chars": truth_chars,
        "nes_ci95": ECS.bootstrap_ci(nes_vals),
        "word_f1_ci95": ECS.bootstrap_ci(wf1_vals),
        "median_nes": statistics.median(nes_vals),
        "cap_pages": cap_pages,
        "error_pages": error_pages,
        "non_cap_nes": (sum(non_cap_nes) / len(non_cap_nes)) if non_cap_nes else 0.0,
        "non_cap_word_f1": (sum(non_cap_wf1) / len(non_cap_wf1)) if non_cap_wf1 else 0.0,
    }


def summarize_pairs(pairs: list[tuple]) -> dict:
    deltas = [p[3] - p[2] for p in pairs]
    tok_deltas = [p[5] - p[4] for p in pairs if p[4] is not None and p[5] is not None]
    return {
        "pages": len(pairs),
        "baseline_counts": dict(Counter(p[0] for p in pairs)),
        "retry_counts": dict(Counter(p[1] for p in pairs)),
        "baseline_mean_nes": sum(p[2] for p in pairs) / len(pairs),
        "retry_mean_nes": sum(p[3] for p in pairs) / len(pairs),
        "delta_nes": sum(deltas) / len(deltas),
        "delta_ci95": ECS.bootstrap_ci(deltas),
        "baseline_mean_word_f1": sum(p[6] for p in pairs) / len(pairs),
        "retry_mean_word_f1": sum(p[7] for p in pairs) / len(pairs),
        "delta_word_f1": sum(p[7] - p[6] for p in pairs) / len(pairs),
        "prompt_tokens_paired": len(tok_deltas),
        "median_prompt_token_delta": statistics.median(tok_deltas) if tok_deltas else None,
    }


def build_report_markdown(report: dict) -> str:
    ov = report["paired_718"]["all"]
    err = report["paired_718"]["baseline_error"]
    cap = report["paired_718"]["baseline_cap"]
    lines = [
        "# OvisOCR3 Option-C `max_pixels=2880x2880` retry on errored/capped above-limit pages",
        "",
        "Owner decision (2026-12-24 walkthrough, Option C): keep the uncapped OvisOCR3 default, and retry "
        "only errored/capped above-limit pages (`width * height > 8,294,400 px`) with flat "
        "`mm_processor_kwargs.max_pixels=8294400`. Aggregate data: "
        "[`ovisocr3-max-pixels-retry-20261224.json`](ovisocr3-max-pixels-retry-20261224.json).",
        "",
        "## Paired summary on the 718 retried pages",
        "",
        "| Subset | Pages | Baseline status | Retry status | Baseline NES | Retry NES | Delta NES (95% CI) | Median prompt token delta |",
        "| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for label, d in (("All retried", ov), ("Baseline error", err), ("Baseline cap", cap)):
        bc = ", ".join(f"{k}: {v}" for k, v in sorted(d["baseline_counts"].items()))
        rc = ", ".join(f"{k}: {v}" for k, v in sorted(d["retry_counts"].items()))
        ci = d["delta_ci95"]
        mt = f"{d['median_prompt_token_delta']:+,.0f}" if d["median_prompt_token_delta"] is not None else "—"
        lines.append(
            f"| {label} | {d['pages']} | {bc} | {rc} | "
            f"{d['baseline_mean_nes']*100:.2f}% | {d['retry_mean_nes']*100:.2f}% | "
            f"**{d['delta_nes']*100:+.2f} pp** ({ci[0]*100:+.2f}–{ci[1]*100:+.2f}) | {mt} |"
        )
    lines.extend([
        "",
        "## Updated pack/stratum rows (41 rows across 26 reports / 40 strata)",
        "",
        "| Pack | Stratum | Pages | Retried | Cap (old→new) | Err (old→new) | Uncapped NES | Fallback NES | Delta NES |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for r in report["updated_rows"]:
        lines.append(
            f"| `{r['pack_name']}` | {r['stratum']} | {r['pages']} | {r['retried_pages']} | "
            f"{r['uncapped_cap_pages']}→{r['fallback_cap_pages']} | "
            f"{r['uncapped_error_pages']}→{r['fallback_error_pages']} | "
            f"{r['uncapped_nes']*100:.2f}% | **{r['fallback_nes']*100:.2f}%** | "
            f"{r['delta_nes']*100:+.2f} pp |"
        )
    lines.extend([
        "",
        "## Measurement card",
        "",
        f"- **Retry pack and batch:** `{report['retry_pack']}` (Sherlock batch `{report['batch']}`, L40S job `{report['job']}`), "
        f"model `{report['model']}` revision `{report['revision']}`, flat `chat_kwargs.mm_processor_kwargs.max_pixels={report['max_pixels']}`.",
        f"- **Runtime:** `load_s={report['timing']['load_s']}`, `wall_s={report['timing']['wall_s']}`, "
        f"terminal counts `{report['counts']}`, real API spend `$0`.",
        "- **Scoring:** `ocr_panel_score.score(..., 'extension-v1')` with 10,000-iteration page bootstrap CIs (seed 52). "
        "Each updated `ext-*.json` row preserves its original uncapped figures under `uncapped_baseline` and records "
        "`max_pixels_fallback` provenance.",
        "- **Note on minor baseline differences:** 23/26 source packs match `max_model_len=16384` and default greedy sampling "
        "identically; `b202d-ov-l59-20261220` and `mc44-ov-r300-20261221` used `max_model_len=32768`; "
        "`mc37e-ov-l65-n99-rp105-20261221` used `repetition_penalty=1.05`. Unretried pages retain their original baseline replies.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--freeze", type=Path, default=DEFAULT_FREEZE)
    ap.add_argument("--fetched", type=Path, default=DEFAULT_FETCHED)
    ap.add_argument("--sh22", type=Path, default=DEFAULT_SH22)
    ap.add_argument("--sh22-rerun", type=Path, default=DEFAULT_SH22_RERUN)
    ap.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    ap.add_argument("--apply", action="store_true", help="Write report files and update the 26 ext-*.json files in place.")
    args = ap.parse_args()

    freeze = read_json(args.freeze)
    pages = freeze["pages"]
    run_status = read_json(args.fetched / "run_status.json")
    if run_status.get("state") != "COMPLETED" or run_status.get("failed_candidates") or run_status.get("verified_images") != len(pages):
        raise SystemExit(f"Retry pack is not clean COMPLETED for {len(pages)} pages: {run_status}")

    retry_cand = args.fetched / "ext" / KEY
    retry_status = read_json(retry_cand / "status.json")
    if retry_status["settings"]["settings"].get("chat_kwargs") != TREATMENT:
        raise SystemExit(f"Unexpected chat_kwargs: {retry_status['settings']['settings'].get('chat_kwargs')}")

    # Load frozen benchmark manifest and locate ground truth texts.
    manifest_rows = [json.loads(line) for line in ECS.REPO_MANIFEST.read_text(encoding="utf-8").splitlines() if line.strip()]
    repo_by_slug = {B.slug(r): r for r in manifest_rows}
    by_stratum_sha = defaultdict(list)
    for r in manifest_rows:
        by_stratum_sha[(r["stratum"], r["image_sha256"])].append(r)

    wanted_names = set()
    for p in pages:
        wanted_names.add(p["id"])
        if p["id"] in repo_by_slug:
            wanted_names.add(repo_by_slug[p["id"]]["page_id"])
    # Also include all pages of the 41 affected (source_pack, stratum) pairs
    affected_pairs = sorted({(p["source_pack"], p["stratum"]) for p in pages})
    sample_by_pack = {}
    for p in pages:
        sample_by_pack.setdefault(p["source_pack"], p)
    source_cand_dirs = {
        sp: find_source_result(
            sp,
            args.sh22,
            args.sh22_rerun,
            sample_by_pack[sp]["id"],
            sample_by_pack[sp]["baseline_reply_sha256"],
        )
        for sp in sorted({sp for sp, _ in affected_pairs})
    }

    pack_stratum_files: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for sp, stratum in affected_pairs:
        ocr_dir = source_cand_dirs[sp] / "results/ocr" / KEY
        for jp in sorted(ocr_dir.glob("*.json")):
            rec = read_json(jp)
            if rec.get("stratum") != stratum:
                continue
            pack_stratum_files[(sp, stratum)].append(rec)
            matches = by_stratum_sha[(stratum, rec["sha256"])]
            exact = [m for m in matches if B.slug(m) == rec["id"]]
            ref = (exact or matches)[0]
            wanted_names.add(rec["id"])
            wanted_names.add(B.slug(ref))
            wanted_names.add(ref["page_id"])

    names = B.index_names(B.default_search(), wanted_names)
    truth_cache: dict[tuple[str, str, str], str] = {}

    def get_truth(stratum: str, page_id: str, image_sha: str) -> str:
        key = (stratum, page_id, image_sha)
        if key in truth_cache:
            return truth_cache[key]
        matches = by_stratum_sha[(stratum, image_sha)]
        exact = [m for m in matches if B.slug(m) == page_id]
        if len(exact or matches) != 1:
            raise ValueError(f"No unique manifest row for {(stratum, page_id, image_sha)}")
        frozen = (exact or matches)[0]
        cands = list(dict.fromkeys(
            names.get(page_id, []) + names.get(B.slug(frozen), []) + names.get(frozen["page_id"], [])
        ))
        _, text_path = B.locate(frozen, cands)
        txt = text_path.read_text(encoding="utf-8")
        truth_cache[key] = txt
        return txt

    # 1. Verify and score all 718 paired retried pages.
    paired_groups: dict[str, list[tuple]] = defaultdict(list)
    retry_lookup: dict[tuple[str, str], dict] = {}
    for p in pages:
        sp = p["source_pack"]
        src_cand = source_cand_dirs[sp]
        before_path = src_cand / "results/ocr" / KEY / f"{p['id']}.json"
        if sha256_file(before_path) != p["baseline_reply_sha256"]:
            raise ValueError(f"Baseline reply SHA mismatch for {p['id']} in {sp}")
        before = load_reply(src_cand, p["id"], p["stratum"], p["sha256"])
        if before["status"] != p["baseline_status"]:
            raise ValueError(f"Baseline status mismatch for {p['id']}: {before['status']} != {p['baseline_status']}")
        after = load_reply(retry_cand, p["id"], p["stratum"], p["sha256"])
        retry_lookup[(sp, p["id"])] = after

        truth = get_truth(p["stratum"], p["id"], p["sha256"])
        s0 = S.score(truth, before.get("raw") or "", "extension-v1")
        s1 = S.score(truth, after.get("raw") or "", "extension-v1")
        t0 = (before.get("usage") or {}).get("prompt_tokens")
        t1 = (after.get("usage") or {}).get("prompt_tokens")
        tup = (before["status"], after["status"], s0["nes"], s1["nes"], t0, t1, s0["word_f1"], s1["word_f1"])
        paired_groups["all"].append(tup)
        paired_groups[f"baseline_{before['status']}"].append(tup)

    # 2. Locate the 26 ext-*.json files.
    source_packs = sorted(source_cand_dirs.keys())
    pack_to_json: dict[str, Path] = {}
    for jp in sorted(args.results_dir.glob("ext-*.json")):
        d = read_json(jp)
        if not isinstance(d, dict):
            continue
        pn = d.get("pack_name")
        if d.get("candidate") == KEY and pn in source_packs:
            if any(r.get("stratum") in {s for p, s in affected_pairs if p == pn} for r in d.get("rows", [])):
                if pn in pack_to_json:
                    raise ValueError(f"Multiple ext-*.json files for affected pack {pn}: {pack_to_json[pn]} and {jp}")
                pack_to_json[pn] = jp
    missing = set(source_packs) - set(pack_to_json)
    if missing:
        raise SystemExit(f"Missing ext-*.json for packs: {sorted(missing)}")

    # 3. Score each of the 41 (source_pack, stratum) pairs (baseline sanity check + fallback).
    updated_rows = []
    json_docs: dict[Path, dict] = {}
    baseline_mismatches = []
    for sp, stratum in affected_pairs:
        jp = pack_to_json[sp]
        if jp not in json_docs:
            json_docs[jp] = read_json(jp)
        doc = json_docs[jp]
        row = next(r for r in doc["rows"] if r["stratum"] == stratum)

        base_recs = pack_stratum_files[(sp, stratum)]
        if len(base_recs) != row["pages"]:
            raise ValueError(f"Page count mismatch for {(sp, stratum)}: {len(base_recs)} vs row {row['pages']}")

        base_pairs = []
        merged_pairs = []
        retried_count = 0
        for rec in base_recs:
            truth = get_truth(stratum, rec["id"], rec["sha256"])
            base_pairs.append((rec, truth))
            repl = retry_lookup.get((sp, rec["id"]))
            if repl is not None:
                merged_pairs.append((repl, truth))
                retried_count += 1
            else:
                merged_pairs.append((rec, truth))

        base_scored = score_page_records(base_pairs)
        merged_scored = score_page_records(merged_pairs)
        if abs(base_scored["nes"] - row["nes"]) > 1e-6 or base_scored["cap_pages"] != row["cap_pages"] or base_scored["error_pages"] != row["error_pages"]:
            baseline_mismatches.append((sp, stratum, row["nes"], base_scored["nes"], row["cap_pages"], base_scored["cap_pages"], row["error_pages"], base_scored["error_pages"]))

        updated_rows.append({
            "pack_name": sp,
            "report_file": jp.name,
            "stratum": stratum,
            "pages": row["pages"],
            "retried_pages": retried_count,
            "uncapped_nes": row["nes"],
            "uncapped_word_f1": row["word_f1"],
            "uncapped_cap_pages": row["cap_pages"],
            "uncapped_error_pages": row["error_pages"],
            "uncapped_with_text": row["with_text"],
            "fallback_nes": merged_scored["nes"],
            "fallback_word_f1": merged_scored["word_f1"],
            "fallback_cap_pages": merged_scored["cap_pages"],
            "fallback_error_pages": merged_scored["error_pages"],
            "fallback_with_text": merged_scored["with_text"],
            "delta_nes": merged_scored["nes"] - row["nes"],
            "delta_word_f1": merged_scored["word_f1"] - row["word_f1"],
        })

        if args.apply:
            if "uncapped_baseline" not in row:
                row["uncapped_baseline"] = {
                    k: row[k]
                    for k in ("with_text", "nes", "word_f1", "chars_read", "truth_chars",
                              "nes_ci95", "word_f1_ci95", "median_nes", "cap_pages",
                              "error_pages", "non_cap_nes", "non_cap_word_f1")
                    if k in row
                }
            for k in ("with_text", "nes", "word_f1", "chars_read", "truth_chars",
                      "nes_ci95", "word_f1_ci95", "median_nes", "cap_pages",
                      "error_pages", "non_cap_nes", "non_cap_word_f1"):
                row[k] = merged_scored[k]
            row["max_pixels_fallback"] = {
                "applied": True,
                "max_pixels": MAX_PIXELS,
                "retried_pages": retried_count,
                "batch": "20261224-233558",
                "job": retry_status["job"],
                "pack": "ovisocr3-max-pixels-retry-20261224",
                "report": "bench-corpus/ovisocr3-max-pixels-retry-20261224.md",
            }

    if baseline_mismatches:
        print("WARNING: baseline mismatches detected:", file=sys.stderr)
        for m in baseline_mismatches:
            print(" ", m, file=sys.stderr)
        raise SystemExit(1)

    report = {
        "item": "W52.ovis-max-pixels-retry-capped",
        "policy": "Option C (owner, 2026-12-24): keep uncapped OvisOCR3 default; retry only errored/capped above-limit pages (>8,294,400 px) with flat mm_processor_kwargs.max_pixels=8294400.",
        "retry_pack": "ovisocr3-max-pixels-retry-20261224",
        "batch": "20261224-233558",
        "job": retry_status["job"],
        "model": retry_status["settings"]["model"],
        "revision": retry_status["settings"]["revision"],
        "max_pixels": MAX_PIXELS,
        "treatment": TREATMENT,
        "counts": retry_status["counts"],
        "timing": {"load_s": retry_status["load_s"], "wall_s": retry_status["wall_s"]},
        "real_spend_usd": 0,
        "paired_718": {name: summarize_pairs(pairs) for name, pairs in sorted(paired_groups.items())},
        "updated_pack_count": len(source_packs),
        "updated_stratum_count": len({r["stratum"] for r in updated_rows}),
        "updated_row_count": len(updated_rows),
        "updated_rows": updated_rows,
    }

    print(json.dumps({
        "paired_718": report["paired_718"],
        "updated_pack_count": report["updated_pack_count"],
        "updated_stratum_count": report["updated_stratum_count"],
        "updated_row_count": report["updated_row_count"],
        "baseline_mismatches": len(baseline_mismatches),
    }, indent=2))

    if args.apply:
        for jp, doc in sorted(json_docs.items()):
            jp.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        (args.results_dir / REPORT_JSON.name).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (args.results_dir / REPORT_MD.name).write_text(build_report_markdown(report), encoding="utf-8")
        print(f"Wrote {len(json_docs)} updated ext-*.json files, {REPORT_JSON.name}, and {REPORT_MD.name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
