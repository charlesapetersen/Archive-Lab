#!/usr/bin/env python3
"""W52.proc-local-cpu-shadow-evidence — Pre-registered held-out evaluation of CPU geometry/text
shadow evidence ahead of VLM segmentation and printed-note linking.

Evaluates:
1. Window segmentation on the sealed 3-box test shelf (`box-01`..`box-03`, 216 pages; dev `box-04`..`box-05`
   reported separately for context) using the exact `SegmentationShadowEvidence` rules in
   `ProcessorCore/Sources/ProcessorCore/CPUPageGeometryShadow.swift`:
     - All-fixed window skip (every gap in window beside confirmed box/folder label)
     - Dynamic redundant-overlap deferral (window deferred when every gap keeps >=1 primary window AND
       has CPU continuation shadow evidence; promoted if any non-fixed gap has 0 primary votes,
       a `.new` vote, or confidence <= approach threshold).
2. Printed note linking on the untouched 7-book test panel (`untouched-2026-12-20`, 1,745 pages,
   105 frozen reference links) using the exact `PrintedNoteLinkShadowRouter` rules:
     - Target-gated page routing (`unlinkedTargets` with non-empty CPU lines)
     - Empty-tile CPU line-box pruning (skip tiles whose padded `owner_box` intersects 0 cached CPU lines).

Outputs aggregate counts only (no photos, OCR text, or private labels).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from statistics import mean


SEG_PANEL_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W46.seg-general-eval-ship/panel"
NOTE_PANEL_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.proc-note-link-def-and-router/untouched-2026-12-20"
SEALED_BOXES = ("box-01", "box-02", "box-03")
DEV_BOXES = ("box-04", "box-05")
TERMINAL_PUNCT = set(".!?:;\"'”’)]")
CONT_PUNCT = set(",-–—")


def _parse_isolated_folio(text: str) -> int | None:
    stripped = text.strip("-–— \t")
    if stripped and stripped.isascii() and stripped.isdigit() and len(stripped) <= 4:
        n = int(stripped)
        if 1 <= n <= 2000:
            return n
    lower = text.lower()
    for prefix in ("page ", "p. ", "p "):
        if lower.startswith(prefix):
            rest = lower[len(prefix):].strip()
            if rest and rest.isascii() and rest.isdigit() and len(rest) <= 4:
                n = int(rest)
                if 1 <= n <= 2000:
                    return n
    return None


def _parse_header_folio(text: str) -> int | None:
    parts = [p.strip() for p in text.split("  ") if p.strip()]
    if len(parts) < 2:
        return None
    if parts[0].isascii() and parts[0].isdigit() and len(parts[0]) <= 4 and len(" ".join(parts[1:])) >= 4:
        n = int(parts[0])
        if 1 <= n <= 2000:
            return n
    if parts[-1].isascii() and parts[-1].isdigit() and len(parts[-1]) <= 4 and len(" ".join(parts[:-1])) >= 4:
        n = int(parts[-1])
        if 1 <= n <= 2000:
            return n
    return None


def _extract_margin_folios(lines: list[str]) -> list[tuple[bool, int]]:
    if not lines:
        return []
    n = len(lines)
    idxs = sorted(set(range(min(2, n))) | set(range(max(0, n - 2), n)))
    out: list[tuple[bool, int]] = []
    for idx in idxs:
        is_top = idx < 2
        s = lines[idx].strip()
        num = _parse_isolated_folio(s)
        if num is not None:
            out.append((is_top, num))
        elif is_top:
            hnum = _parse_header_folio(s)
            if hnum is not None:
                out.append((True, hnum))
    return out


def _normalize_header(text: str) -> str:
    return " ".join(re.findall(r"[a-z]+", text.lower()))


def _mid_sentence(lines_a: list[str], lines_b: list[str]) -> bool:
    body_a = [ln.strip() for ln in lines_a if len(ln.strip()) >= 15]
    body_b = [ln.strip() for ln in lines_b if len(ln.strip()) >= 15]
    if len(body_a) < 3 or len(body_b) < 3:
        return False
    last_a, first_b = body_a[-1], body_b[0]
    ends_open = last_a[-1] not in TERMINAL_PUNCT and (last_a[-1].isalpha() or last_a[-1] in CONT_PUNCT)
    return ends_open and first_b[0].islower()


def _load_cloud(route: str, cid: str) -> list[dict]:
    d = SEG_PANEL_DIR / "cloud" / route / cid
    out = []
    for f in sorted(d.glob("*.json")):
        obj = json.loads(f.read_text())
        ans = obj.get("answer") or obj
        if "boundaries" in ans:
            out.append(ans)
    return out


def _combine(recs: list[dict], kinds: list[str], thresh: float = 0.995) -> list[tuple[str | None, bool]]:
    votes: list[list[tuple[str, float]]] = [[] for _ in kinds[1:]]
    for r in recs:
        if r.get("status", "ok") != "ok":
            continue
        for g, v in r["boundaries"].items():
            w = v["confidence"] if v["decision"] == "new" else 1.0 - v["confidence"]
            votes[int(g) - 1].append((v["decision"], w))
    out = []
    for i, obs in enumerate(votes):
        l, r = kinds[i], kinds[i + 1]
        if r in ("box", "folder"):
            out.append((r, False))
            continue
        if l in ("box", "folder"):
            out.append(("new", False))
            continue
        if not obs:
            out.append((None, True))
            continue
        p = mean(w for _, w in obs)
        c = max(p, 1.0 - p)
        out.append(("new" if p >= 0.5 else "same", c <= thresh))
    return out


def _docs_from_gaps(labels: list[str | None]) -> list[tuple[int, int]]:
    docs: list[tuple[int, int]] = []
    start = 0
    for i, lbl in enumerate(labels):
        if lbl in ("new", "box", "folder"):
            docs.append((start, i))
            start = i + 1
    docs.append((start, len(labels)))
    return docs


def _score_box(truth: list[str], est: list[tuple[str | None, bool]]) -> dict:
    prop, flags = zip(*est)
    known_gaps = sum(1 for t in truth if t in ("same", "new"))
    ok_gaps = sum(1 for t, p in zip(truth, prop) if t in ("same", "new") and t == p)
    missed = sum(1 for t, p in zip(truth, prop) if t == "new" and p == "same")
    false_split = sum(1 for t, p in zip(truth, prop) if t == "same" and p == "new")
    none_cnt = sum(1 for t, p in zip(truth, prop) if t in ("same", "new") and p is None)

    # Exact-page grouping on spans without unsure boundaries
    corrected = [t if f and t != "unsure" else p for t, p, f in zip(truth, prop, flags)]
    raw_exact = _exact_page_rate(truth, list(prop))
    after_exact = _exact_page_rate(truth, corrected)
    return {
        "known_gaps": known_gaps,
        "ok_gaps": ok_gaps,
        "gap_acc": round(ok_gaps / known_gaps, 6) if known_gaps else 1.0,
        "missed_starts": missed,
        "false_splits": false_split,
        "missing_votes": none_cnt,
        "checks": sum(flags),
        "checks_per_100p": round(100.0 * sum(flags) / (len(truth) + 1), 2),
        "raw_exact_pages": raw_exact[0],
        "raw_scored_pages": raw_exact[1],
        "after_exact_pages": after_exact[0],
        "after_scored_pages": after_exact[1],
    }


def _exact_page_rate(truth: list[str], pred: list[str | None]) -> tuple[int, int]:
    # Compare document spans where neither boundary of the truth span is unsure
    # (matches seg_general_eval_score.tally semantics).
    n_pages = len(truth) + 1
    exact = 0
    scored = 0
    # Split into runs without unsure
    def spans(seq):
        out = {}
        start = 0
        for i, val in enumerate(seq):
            if val != "same":
                for p in range(start, i + 1):
                    out[p] = (start, i)
                start = i + 1
        for p in range(start, n_pages):
            out[p] = (start, n_pages - 1)
        return out

    t_spans = spans(truth)
    p_spans = spans(pred)
    for page in range(n_pages):
        lo, hi = t_spans[page]
        # Skip box/folder singletons or spans touching unsure
        left_unsure = lo > 0 and truth[lo - 1] == "unsure"
        right_unsure = hi < len(truth) and truth[hi] == "unsure"
        inside_unsure = any(truth[g] == "unsure" for g in range(lo, hi))
        if left_unsure or right_unsure or inside_unsure:
            continue
        if lo == hi and ((lo > 0 and truth[lo - 1] in ("box", "folder")) or (lo == 0 and truth[0] in ("box", "folder"))):
            continue
        scored += 1
        if p_spans[page] == (lo, hi):
            exact += 1
    return exact, scored


def eval_segmentation() -> dict:
    panel = json.loads((SEG_PANEL_DIR / "panel.json").read_text())
    shipped: dict[str, list[dict]] = {}
    for line in (SEG_PANEL_DIR / "shipped-c1.jsonl").read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        shipped.setdefault(r["collection"], []).append(r)

    rows = []
    for box in panel["boxes"]:
        cid = box["id"]
        split = "sealed_test" if cid in SEALED_BOXES else "dev"
        kinds = box["photo_kinds"]
        c_codex = _combine(_load_cloud("codex", cid), kinds)
        c_gemini = _combine(_load_cloud("gemini", cid), kinds)
        truth = [a if a is not None and a == g else "unsure" for (a, _), (g, _) in zip(c_codex, c_gemini)]
        recs = shipped[cid]
        base_est = _combine(recs, kinds)
        base_score = _score_box(truth, base_est)
        base_wall = sum(r["wall_s"] for r in recs)

        ocr_dir = SEG_PANEL_DIR / "cache/ocr" / cid
        page_lines = []
        for p in range(1, len(kinds) + 1):
            txt = (ocr_dir / f"{p}.txt").read_text() if (ocr_dir / f"{p}.txt").exists() else ""
            page_lines.append([ln for ln in txt.splitlines() if ln.strip()])

        fixed_gaps = [kinds[i] in ("box", "folder") or kinds[i + 1] in ("box", "folder") for i in range(len(kinds) - 1)]
        can_defer = []
        for i in range(len(kinds) - 1):
            if fixed_gaps[i]:
                can_defer.append(True)
                continue
            fa = _extract_margin_folios(page_lines[i])
            fb = _extract_margin_folios(page_lines[i + 1])
            consec_folio = any(ta == tb and nb == na + 1 for ta, na in fa for tb, nb in fb)
            ha = _normalize_header(page_lines[i][0]) if page_lines[i] else ""
            hb = _normalize_header(page_lines[i + 1][0]) if page_lines[i + 1] else ""
            same_hdr = len(ha) >= 8 and ha == hb
            ms = _mid_sentence(page_lines[i], page_lines[i + 1])
            can_defer.append(consec_folio or same_hdr or ms)

        # Step 1: skip all-fixed windows
        skipped_fixed = []
        active = []
        for idx, r in enumerate(recs):
            w_gaps = [p - 1 for p in r["window"][:-1]]
            if w_gaps and all(fixed_gaps[g] for g in w_gaps):
                skipped_fixed.append(idx)
            else:
                active.append(idx)

        # Step 2: greedily defer redundant overlapping windows
        primary = list(active)
        deferred = []
        for idx in active:
            w_gaps = [p - 1 for p in recs[idx]["window"][:-1]]
            if not (w_gaps and all(can_defer[g] for g in w_gaps)):
                continue
            non_fixed = [g for g in w_gaps if not fixed_gaps[g]]
            still_covered = all(
                any(other != idx and g in [p - 1 for p in recs[other]["window"][:-1]] for other in primary)
                for g in non_fixed
            )
            if still_covered:
                primary.remove(idx)
                deferred.append(idx)

        # Step 3: dynamic promotion safety gate
        run_ids = set(primary)
        ok_votes: dict[int, list[tuple[str, float]]] = {g: [] for g in range(len(kinds) - 1)}
        for idx in primary:
            r = recs[idx]
            if r.get("status") != "ok":
                continue
            for g_str, v in r["boundaries"].items():
                ok_votes[int(g_str) - 1].append((v["decision"], v["confidence"]))

        promoted = []
        for idx in deferred:
            w_gaps = [p - 1 for p in recs[idx]["window"][:-1]]
            need = False
            for g in w_gaps:
                if fixed_gaps[g]:
                    continue
                vs = ok_votes[g]
                if not vs or any(d != "continue" or c <= 0.995 for d, c in vs):
                    need = True
                    break
            if need:
                run_ids.add(idx)
                promoted.append(idx)

        gated_recs = [recs[i] for i in sorted(run_ids)]
        gated_est = _combine(gated_recs, kinds)
        gated_score = _score_box(truth, gated_est)
        gated_wall = sum(r["wall_s"] for r in gated_recs)

        rows.append({
            "box": cid,
            "split": split,
            "pages": len(kinds),
            "baseline_windows": len(recs),
            "gated_windows": len(gated_recs),
            "skipped_fixed_windows": len(skipped_fixed),
            "deferred_windows": len(deferred),
            "promoted_windows": len(promoted),
            "skipped_shadow_windows": len(deferred) - len(promoted),
            "windows_saved": len(recs) - len(gated_recs),
            "proposals_identical": base_est == gated_est,
            "baseline_wall_s": round(base_wall, 2),
            "gated_wall_s": round(gated_wall, 2),
            "wall_s_saved": round(base_wall - gated_wall, 2),
            "baseline": base_score,
            "gated": gated_score,
        })

    def aggregate(subset):
        b_win = sum(r["baseline_windows"] for r in subset)
        g_win = sum(r["gated_windows"] for r in subset)
        b_wall = round(sum(r["baseline_wall_s"] for r in subset), 2)
        g_wall = round(sum(r["gated_wall_s"] for r in subset), 2)
        b_ok = sum(r["baseline"]["ok_gaps"] for r in subset)
        g_ok = sum(r["gated"]["ok_gaps"] for r in subset)
        known = sum(r["baseline"]["known_gaps"] for r in subset)
        b_ex = sum(r["baseline"]["raw_exact_pages"] for r in subset)
        g_ex = sum(r["gated"]["raw_exact_pages"] for r in subset)
        sc_p = sum(r["baseline"]["raw_scored_pages"] for r in subset)
        return {
            "boxes": len(subset),
            "pages": sum(r["pages"] for r in subset),
            "baseline_windows": b_win,
            "gated_windows": g_win,
            "windows_saved": b_win - g_win,
            "windows_saved_pct": round(100.0 * (b_win - g_win) / b_win, 2) if b_win else 0.0,
            "skipped_fixed_windows": sum(r["skipped_fixed_windows"] for r in subset),
            "skipped_shadow_windows": sum(r["skipped_shadow_windows"] for r in subset),
            "all_proposals_identical": all(r["proposals_identical"] for r in subset),
            "baseline_wall_s": b_wall,
            "gated_wall_s": g_wall,
            "wall_s_saved": round(b_wall - g_wall, 2),
            "wall_s_saved_pct": round(100.0 * (b_wall - g_wall) / b_wall, 2) if b_wall else 0.0,
            "baseline_gap_acc": round(b_ok / known, 6) if known else 1.0,
            "gated_gap_acc": round(g_ok / known, 6) if known else 1.0,
            "baseline_missed_starts": sum(r["baseline"]["missed_starts"] for r in subset),
            "gated_missed_starts": sum(r["gated"]["missed_starts"] for r in subset),
            "baseline_false_splits": sum(r["baseline"]["false_splits"] for r in subset),
            "gated_false_splits": sum(r["gated"]["false_splits"] for r in subset),
            "baseline_checks": sum(r["baseline"]["checks"] for r in subset),
            "gated_checks": sum(r["gated"]["checks"] for r in subset),
            "baseline_raw_exact_pct": round(100.0 * b_ex / sc_p, 2) if sc_p else 100.0,
            "gated_raw_exact_pct": round(100.0 * g_ex / sc_p, 2) if sc_p else 100.0,
        }

    sealed = [r for r in rows if r["split"] == "sealed_test"]
    dev = [r for r in rows if r["split"] == "dev"]
    return {"sealed_test": aggregate(sealed), "dev_context": aggregate(dev), "boxes": rows}


def eval_note_linking() -> dict:
    summary = json.loads((NOTE_PANEL_DIR / "summary.json").read_text())
    slug_to_key = {}
    for row_file in sorted((NOTE_PANEL_DIR / "rows").glob("*.json")):
        obj = json.loads(row_file.read_text())
        res = obj.get("result", {})
        if "book" in res:
            slug_to_key[res["book"]] = row_file.stem

    pad = 0.005
    rows = []
    for row in summary["rows"]:
        slug = row["book"]
        key = slug_to_key.get(slug)
        if not key:
            continue
        fp = row["verified_fingerprint"]
        ev_path = NOTE_PANEL_DIR / "evidence" / f"{key}_evidence.json"
        rep_path = NOTE_PANEL_DIR / "scratch" / key / fp / "targets" / "report.json"
        ev = json.loads(ev_path.read_text())
        by_idx = {p["index"]: p for p in ev["pages"]}

        all_tiles = row["all"]["tiles"]
        all_infer_s = row["all"].get("inference_s", 0.0)
        tgt_tiles = row["targets"]["tiles"]
        tgt_infer_s = row["targets"].get("inference_s", 0.0)

        pruned_tiles = 0
        pruned_with_markers = 0
        pruned_infer_s = 0.0
        kept_tiles = 0
        if rep_path.exists():
            rep = json.loads(rep_path.read_text())
            for t in rep.get("tile_receipts", []):
                box = t.get("owner_box")
                pi = t["page_index"]
                lines = by_idx.get(pi, {}).get("lines", [])
                overlaps = False
                if box:
                    bx0, by0, bx1, by1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
                    for ln in lines:
                        lb = ln["box"]
                        lx0, ly0 = lb["x"], lb["y"]
                        lx1, ly1 = lx0 + lb["w"], ly0 + lb["h"]
                        if lx1 > bx0 and lx0 < bx1 and ly1 > by0 and ly0 < by1:
                            overlaps = True
                            break
                if overlaps:
                    kept_tiles += 1
                else:
                    pruned_tiles += 1
                    pruned_infer_s += float(t.get("elapsed_s", 0.0))
                    if t.get("accepted_markers"):
                        pruned_with_markers += 1

        rows.append({
            "book": slug,
            "pages": row["pages"],
            "refs": row["refs"],
            "all_tiles": all_tiles,
            "targets_tiles": tgt_tiles,
            "shadow_kept_tiles": kept_tiles if rep_path.exists() else tgt_tiles,
            "empty_tiles_pruned": pruned_tiles,
            "pruned_tiles_with_markers": pruned_with_markers,
            "tiles_saved_vs_all": all_tiles - (kept_tiles if rep_path.exists() else tgt_tiles),
            "all_infer_s": round(all_infer_s, 2),
            "targets_infer_s": round(tgt_infer_s, 2),
            "pruned_infer_s": round(pruned_infer_s, 2),
            "exact_all": row["all"].get("exact", 0),
            "exact_targets": row["targets"].get("exact", 0),
            "wrong_all": row["all"].get("wrong", 0),
            "wrong_targets": row["targets"].get("wrong", 0),
            "duplicates_targets": row["targets"].get("duplicates", 0),
            "control_fp_targets": row["targets"].get("control_fp", 0),
        })

    tot_all_tiles = sum(r["all_tiles"] for r in rows)
    tot_tgt_tiles = sum(r["targets_tiles"] for r in rows)
    tot_kept_tiles = sum(r["shadow_kept_tiles"] for r in rows)
    tot_pruned = sum(r["empty_tiles_pruned"] for r in rows)
    tot_pruned_m = sum(r["pruned_tiles_with_markers"] for r in rows)
    tot_all_s = round(sum(r["all_infer_s"] for r in rows), 2)
    tot_tgt_s = round(sum(r["targets_infer_s"] for r in rows), 2)
    tot_pruned_s = round(sum(r["pruned_infer_s"] for r in rows), 2)
    return {
        "untouched_7_books": {
            "books": len(rows),
            "pages": sum(r["pages"] for r in rows),
            "refs": sum(r["refs"] for r in rows),
            "all_tiles": tot_all_tiles,
            "targets_tiles": tot_tgt_tiles,
            "shadow_kept_tiles": tot_kept_tiles,
            "empty_tiles_pruned": tot_pruned,
            "pruned_tiles_with_markers": tot_pruned_m,
            "tiles_saved_vs_all": tot_all_tiles - tot_kept_tiles,
            "tiles_saved_vs_all_pct": round(100.0 * (tot_all_tiles - tot_kept_tiles) / tot_all_tiles, 2) if tot_all_tiles else 0.0,
            "all_infer_s": tot_all_s,
            "targets_infer_s": tot_tgt_s,
            "shadow_infer_s": round(tot_tgt_s - tot_pruned_s, 2),
            "infer_s_saved_vs_all": round(tot_all_s - (tot_tgt_s - tot_pruned_s), 2),
            "infer_s_saved_vs_targets": tot_pruned_s,
            "exact_all": sum(r["exact_all"] for r in rows),
            "exact_targets": sum(r["exact_targets"] for r in rows),
            "wrong_all": sum(r["wrong_all"] for r in rows),
            "wrong_targets": sum(r["wrong_targets"] for r in rows),
            "duplicates_targets": sum(r["duplicates_targets"] for r in rows),
            "control_fp_targets": sum(r["control_fp_targets"] for r in rows),
        },
        "books": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, help="Write aggregate JSON card to this path")
    args = ap.parse_args()

    result = {
        "item": "W52.proc-local-cpu-shadow-evidence",
        "segmentation": eval_segmentation(),
        "note_linking": eval_note_linking(),
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["segmentation"]["sealed_test"], indent=2))
    print("---")
    print(json.dumps(result["note_linking"]["untouched_7_books"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
