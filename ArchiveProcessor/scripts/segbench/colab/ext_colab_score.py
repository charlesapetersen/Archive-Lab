#!/usr/bin/env python3
"""Offline scorer for fetched `vllm-ocr-ext` batch results (W52.bench-lang-script-expand).

Verifies every page's frozen manifest row, image SHA-256, truth SHA-256, and result SHA-256,
then scores `raw` against the frozen reference using `ocr_panel_score.score(..., 'extension-v1')`
and 10,000-iteration page bootstrap CIs (seed 52). Writes aggregate JSON only (no private text).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "corpus"))
import ext_colab_batch as B  # noqa: E402
import ocr_panel_score as S  # noqa: E402

REPO = HERE.parents[3]
REPO_MANIFEST = REPO / "ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl"
GT_REVIEW_PATH = HERE.parent / "corpus/gt_review.json"
ARTIFACTS = Path.home() / ".local/state/archive-autonomous/artifacts"


def gt_tier_for_strata(strata: list[str], gt_review_path: Path = GT_REVIEW_PATH) -> dict[str, str]:
    """Return {stratum: gt_origin} for strata recorded in gt_review.json."""
    if not gt_review_path.exists():
        return {}
    try:
        doc = json.loads(gt_review_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    entries = doc.get("strata") or {}
    return {
        s: str(entries[s]["gt_origin"])
        for s in strata
        if isinstance(entries.get(s), dict) and entries[s].get("gt_origin")
    }


def render_markdown_card(out_obj: dict, json_name: str, gt_review_path: Path = GT_REVIEW_PATH) -> str:
    """Render a deterministic Markdown report with `## Measurement card` and Tier-2 GT disclosures."""
    rows = out_obj.get("rows") or []
    strata = [r["stratum"] for r in rows]
    origins = gt_tier_for_strata(strata, gt_review_path)
    tier2 = [s for s in strata if origins.get(s) == "external-human-unreviewed"]
    tier1 = [s for s in strata if origins.get(s) == "external-human-verified"]
    settings = out_obj.get("settings") or {}
    timing = out_obj.get("timing") or {}
    boot = out_obj.get("bootstrap") or {}
    lines = [
        f"# {out_obj.get('model')} on extension pack `{out_obj.get('pack_name')}` ({', '.join(strata)})",
        "",
        f"Reader: `{rows[0]['reader'] if rows else out_obj.get('candidate')}` · "
        f"Runtime: `{out_obj.get('runtime')}` · [Aggregate data]({json_name}).",
        "",
        "| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for r in rows:
        sid = r["stratum"]
        origin = origins.get(sid)
        tier_label = (
            "Tier 2" if origin == "external-human-unreviewed"
            else ("Tier 1" if origin == "external-human-verified" else "—")
        )
        nes_ci = r.get("nes_ci95") or [0.0, 0.0]
        wf1_ci = r.get("word_f1_ci95") or [0.0, 0.0]
        lines.append(
            f"| {sid} | {r['pages']} | {r['with_text']}/{r['pages']} | {r['cap_pages']} | {r['error_pages']} | "
            f"**{r['nes']*100:.2f}%** ({nes_ci[0]*100:.2f}%–{nes_ci[1]*100:.2f}%) | "
            f"**{r['word_f1']*100:.2f}%** ({wf1_ci[0]*100:.2f}%–{wf1_ci[1]*100:.2f}%) | "
            f"{r['non_cap_nes']*100:.2f}% | {tier_label} |"
        )
    lines.extend([
        "",
        "## Measurement card",
        "",
        f"- **Truth and selection:** {sum(r['pages'] for r in rows)} frozen pages across {len(rows)} extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: {out_obj.get('input_manifest_sha256')}`).",
        f"- **Reader and settings:** `{out_obj.get('model')}` (revision `{out_obj.get('revision')}`), " + (
            f"adapter `{settings.get('adapter')}`, greedy `{settings.get('greedy')}`, `max_new_tokens={settings.get('max_new_tokens')}`, `max_model_len={settings.get('max_model_len')}`, `reduce={settings.get('reduce')}`, `prompt_sha256: {settings.get('prompt_sha256')}`."
            if "greedy" in settings else ", ".join(f"{k} `{v}`" for k, v in settings.items()) + "."
        ),
        f"- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use {boot.get('iterations', 10000):,} {boot.get('unit', 'page')}-level bootstrap samples (seed {boot.get('seed', 52)}).",
        f"- **Runtime and spend:** {out_obj.get('runtime')}; load `{timing.get('load_seconds')}` s, wall `{timing.get('wall_seconds')}` s; real API spend `${out_obj.get('real_spend_usd', 0)}`.",
    ])
    if tier2:
        lines.append(
            f"- **Tier-2 GT disclosure:** {', '.join(tier2)} use `external-human-unreviewed` "
            f"(Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata."
        )
    if tier1:
        lines.append(f"- **Tier-1 GT strata:** {', '.join(tier1)} (`external-human-verified`).")
    lines.append("")
    return "\n".join(lines)


def load_calamari(art_root: Path, candidate: str, pack_dir: Path) -> tuple[Path, dict, dict[str, str]]:
    """Calamari runners write flat replies with no image hash: bind each to the hash-verified staged pack."""
    res_dir = art_root / candidate
    status_path = res_dir / "status.json"
    if not status_path.exists():
        raise SystemExit(f"Missing fetched results under {res_dir}")
    image_sha = {}
    for line in (pack_dir / "ext_manifest.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if hashlib.sha256((pack_dir / row["image"]).read_bytes()).hexdigest() != row["sha256"]:
            raise SystemExit(f"Staged image SHA-256 mismatch on {row['id']}")
        image_sha[row["id"]] = row["sha256"]
    return res_dir, json.loads(status_path.read_text(encoding="utf-8")), image_sha


def bootstrap_ci(values: list[float], seed: int = 52, iters: int = 10000) -> list[float]:
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return [means[int(0.025 * iters)], means[int(0.975 * iters)]]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pack_name", help="Colab pack name, e.g. b1b-ch-20261216")
    ap.add_argument("--candidate", required=True, help="Candidate key under ext/, e.g. churro-3b")
    ap.add_argument("--reader", required=True, help="Display reader name, e.g. 'CHURRO-3B (Colab L4)'")
    ap.add_argument("--setting", required=True, help="Short setting label")
    ap.add_argument("--platform", choices=("Google Colab", "Sherlock"), default="Google Colab",
                    help="Where the OCR actually ran, regardless of where results were imported")
    ap.add_argument("--gpu", help="GPU the job ran on (defaults to L4 for Google Colab)")
    ap.add_argument("--report", required=True, help="Relative report path under segbench-results/, e.g. bench-corpus/ext-....md")
    ap.add_argument("--out", type=Path, required=True, help="Output aggregate JSON path")
    ap.add_argument("--report-md", type=Path, default=None, help="Optional Markdown report path to write with ## Measurement card and Tier-2 disclosures")
    ap.add_argument("--artifact-dir", type=Path, default=None, help="Override fetched artifact directory")
    ap.add_argument("--work-dir", type=Path, default=None, help="Override staged batch work directory")
    ap.add_argument("--calamari-pack", type=Path, default=None, help="Staged pack directory; reads a calamari-ocr-ext result layout")
    args = ap.parse_args(argv)
    if args.gpu is None and args.platform != "Google Colab":
        ap.error("--gpu is required for Sherlock results")
    runtime = f"{args.platform} {args.gpu or 'L4'}"

    art_root = args.artifact_dir or (ARTIFACTS / args.pack_name)
    cand_root = art_root / "ext" / args.candidate
    res_dir = cand_root / "results" / "ocr" / args.candidate
    status_path = cand_root / "status.json"
    staged_sha: dict[str, str] = {}
    if args.calamari_pack is not None:
        res_dir, status, staged_sha = load_calamari(art_root, args.candidate, args.calamari_pack)
    elif res_dir.is_dir() and status_path.exists():
        status = json.loads(status_path.read_text(encoding="utf-8"))
    else:
        raise SystemExit(f"Missing fetched results under {cand_root}")

    work_dir = args.work_dir or (B.CACHE / f"W52.bench-lang-script-expand-{args.pack_name}")
    batch_manifest_path = work_dir / "manifest-ext-v1.jsonl"
    if not batch_manifest_path.exists():
        raise SystemExit(f"Missing staged batch manifest {batch_manifest_path}")

    repo_rows = {
        B.slug(r): r
        for r in (json.loads(l) for l in REPO_MANIFEST.read_bytes().splitlines() if l.strip())
    }
    manifest_rows = [json.loads(l) for l in batch_manifest_path.read_bytes().splitlines() if l.strip()]
    plan = json.loads((REPO / "ArchiveOCRBench/data/bench_coverage_plan.json").read_text(encoding="utf-8"))
    withdrawn = set(plan["policy"]["exclusions"]["withdrawn_strata"])
    manifest_rows = [r for r in manifest_rows if r["stratum"] not in withdrawn]
    for r in manifest_rows:
        sl = B.slug(r)
        if sl not in repo_rows or repo_rows[sl] != r:
            raise SystemExit(f"Manifest mismatch against repo frozen manifest for {sl}")

    dirs = B.default_search()
    names = B.index_names(dirs, {r["page_id"] for r in manifest_rows} | {B.slug(r) for r in manifest_rows})

    by_stratum: dict[str, list[tuple[dict, Path, dict]]] = collections.defaultdict(list)
    input_hasher = hashlib.sha256()
    for r in manifest_rows:
        sl = B.slug(r)
        files = list(dict.fromkeys(names.get(sl, []) + names.get(r["page_id"], [])))
        _, txt = B.locate(r, files)
        res_path = res_dir / f"{sl}.json"
        if not res_path.exists():
            raise SystemExit(f"Missing result JSON {res_path}")
        res = json.loads(res_path.read_text(encoding="utf-8"))
        if (staged_sha.get(sl) if args.calamari_pack else res.get("sha256")) != r["image_sha256"]:
            raise SystemExit(f"Result image SHA-256 mismatch on {sl}")
        if res.get("stratum") != r["stratum"]:
            raise SystemExit(f"Result stratum mismatch on {sl}")
        input_hasher.update(f"{sl}:{r['image_sha256']}:{r['truth_sha256']}\n".encode())
        by_stratum[r["stratum"]].append((r, txt, res))

    rows_out = []
    for s in sorted(by_stratum):
        entries = by_stratum[s]
        scored = []
        caps = errs = 0
        truth_chars = 0
        wall_sum = 0.0
        for r, txt, res in entries:
            truth_text = txt.read_text(encoding="utf-8")
            # Count the reference the way `chars` counts the output (whitespace removed). The manifest's
            # `truth_chars` is not comparable: most freeze scripts counted it with spaces, and L34 has none.
            truth_chars += len("".join(truth_text.split()))
            raw = res.get("raw") or ""
            st = res.get("status")
            if st == "cap":
                caps += 1
            elif st == "error":
                errs += 1
            wall_sum += float(res.get("wall_s") or res.get("seconds") or 0.0)
            joined = "".join(raw.split())
            sc = S.score(truth_text, raw, "extension-v1")
            scored.append({
                "page": r["page_id"],
                "ok": bool(joined),
                "chars": len(joined),
                "status": st,
                **sc,
            })
        agg = S.aggregate(scored)
        nes_ci = bootstrap_ci([p["nes"] for p in scored], seed=52, iters=10000)
        wf1_ci = bootstrap_ci([p["word_f1"] for p in scored], seed=52, iters=10000)
        non_cap = [p for p in scored if p["status"] == "ok"]
        non_cap_nes = sum(p["nes"] for p in non_cap) / len(non_cap) if non_cap else 0.0
        non_cap_wf1 = sum(p["word_f1"] for p in non_cap) / len(non_cap) if non_cap else 0.0
        med_nes = sorted(p["nes"] for p in scored)[len(scored) // 2]
        rows_out.append({
            "stratum": s,
            "reader": args.reader,
            "setting": args.setting,
            "pages": agg["n"],
            "with_text": agg["ok"],
            "nes": agg["nes"],
            "word_f1": agg["word_f1"],
            "chars_read": sum(p["chars"] for p in scored),
            "truth_chars": truth_chars,
            "terms_found": 0,
            "terms": 0,
            "nes_ci95": nes_ci,
            "word_f1_ci95": wf1_ci,
            "median_nes": med_nes,
            "cap_pages": caps,
            "error_pages": errs,
            "non_cap_nes": non_cap_nes,
            "non_cap_word_f1": non_cap_wf1,
            "wall_seconds": round(wall_sum, 2),
            "report": args.report,
        })

    if args.calamari_pack is not None:
        out_obj = {
            "report": args.report,
            "pack_name": args.pack_name,
            "candidate": args.candidate,
            "model": status["model"],
            "revision": status["resolved_revision"],
            "versions": status["versions"],
            "runtime": f"{runtime}, Calamari line ensemble",
            "settings": {"adapter": status["adapter"], "reduce": status["reduce"]},
            "input_manifest_sha256": input_hasher.hexdigest(),
            "timing": {
                "pages": sum(r["pages"] for r in rows_out),
                "load_seconds": status["load_seconds"],
                "wall_seconds": status["wall_seconds"],
                "counts": status["counts"],
            },
            "bootstrap": {"unit": "page", "iterations": 10000, "seed": 52},
            "real_spend_usd": 0,
            "rows": rows_out,
        }
    else:
        out_obj = {
            "report": args.report,
            "pack_name": args.pack_name,
            "candidate": args.candidate,
            "model": status["settings"]["model"],
            "revision": status["settings"]["revision"],
            "versions": status["settings"]["versions"],
            "runtime": f"{runtime}, vLLM {status['settings']['versions'].get('vllm')}, torch {status['settings']['versions'].get('torch')}, transformers {status['settings']['versions'].get('transformers')}",
            "settings": {
                "adapter": status["settings"]["adapter"],
                "greedy": status["settings"]["greedy"],
                "max_new_tokens": status["settings"]["max_new_tokens"],
                "max_model_len": status["settings"]["settings"]["engine"]["max_model_len"],
                "reduce": status["settings"]["settings"]["reduce"],
                "prompt_sha256": status["settings"]["prompt_sha256"],
            },
            "input_manifest_sha256": input_hasher.hexdigest(),
            # A pack stopped at the runner limit leaves a non-terminal status.json; its timing then comes
            # from the scored pages only (--work-dir holds the subset manifest of fully read strata).
            "timing": {
                "pages": status["terminal"],
                "load_seconds": status["load_s"],
                "wall_seconds": status["wall_s"],
                "counts": status["counts"],
            } if "terminal" in status else {
                "pages": sum(r["pages"] for r in rows_out),
                "load_seconds": status.get("load_s"),
                "wall_seconds": round(sum(r["wall_seconds"] for r in rows_out), 2),
                "counts": dict(collections.Counter(
                    e[2].get("status") for entries in by_stratum.values() for e in entries)),
                "partial_pack": status.get("state"),
            },
            "bootstrap": {"unit": "page", "iterations": 10000, "seed": 52},
            "real_spend_usd": 0,
            "rows": rows_out,
        }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.report_md is not None:
        args.report_md.parent.mkdir(parents=True, exist_ok=True)
        args.report_md.write_text(render_markdown_card(out_obj, args.out.name), encoding="utf-8")
        print(f"Wrote {args.report_md}")
    print(f"Wrote {args.out} ({len(rows_out)} strata, {sum(r['pages'] for r in rows_out)} pages)")
    for r in rows_out:
        print(
            f"  {r['stratum']:4s}: txt {r['with_text']:2d}/{r['pages']} (cap {r['cap_pages']:2d}) | "
            f"NES {100*r['nes']:6.2f}% ({100*r['nes_ci95'][0]:.2f}-{100*r['nes_ci95'][1]:.2f}%) | "
            f"WF1 {100*r['word_f1']:6.2f}% | non-cap NES {100*r['non_cap_nes']:6.2f}%"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
