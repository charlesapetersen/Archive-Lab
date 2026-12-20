#!/usr/bin/env python3
"""W46.p25-newspaper-false-pos-and-box-4turn — measure a non-Vision app reader (LightOnOCR-3-4B MLX 8-bit)
on the 24 region-read pages from W46.p24-newspaper-shape-false-positives (whole page vs PP-DocLayoutV3 regions).

Usage:
  python3 ops/autonomous/heavy-run.py run -- \
      ~/.local/share/visionocr-ocrlab/venv/bin/python3 \
      ArchiveProcessor/scripts/segbench/newspaper_shape_reads_local.py collect [--limit N]

  ~/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python3 \
      ArchiveProcessor/scripts/segbench/newspaper_shape_reads_local.py report

Reads the frozen whole pages and exact PP-DocLayoutV3 region crops from
~/Library/Caches/ArchiveSuiteRehearsal/W46.p24-newspaper-shape-false-positives/ (read-only).
Writes per-page outputs to
~/Library/Caches/ArchiveSuiteRehearsal/W46.p25-newspaper-false-pos-and-box-4turn/newspaper-lightonocr/.
No network, $0 API spend, 0 Colab CU. Resumable per page.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REHEARSAL = Path.home() / "Library/Caches/ArchiveSuiteRehearsal"
P24_WORK = REHEARSAL / "W46.p24-newspaper-shape-false-positives"
OUT_DIR = REHEARSAL / "W46.p25-newspaper-false-pos-and-box-4turn" / "newspaper-lightonocr"
TRUTH = REHEARSAL / "ocr-truth/truth"
RESULTS = HERE.parents[1] / "segbench-results"

LIGHTON_REPO = (
    REHEARSAL
    / "mlx-hf/hub/models--prithivMLmods--LightOnOCR-3-4B-MLX/snapshots"
    / "e93084acf44a380776866b23b122f48fe47cab7f/8bit"
)
MAX_SIDE = 2048
MAX_TOKENS = 4096
LOOP_WINDOW = 512


def read_tsv(path: Path) -> list[list[str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return [r for r in csv.reader((l for l in f if not l.startswith("#")), delimiter="\t") if r]


def loop_period(ids: list[int], window: int = LOOP_WINDOW) -> int | None:
    if len(ids) < window + 1:
        return None
    tail = ids[-window:]
    for p in range(1, 257):
        if len(ids) >= window + p and ids[-window - p : -p] == tail:
            return p
    return None


def load_region_pages() -> list[dict]:
    pages_meta = {r[0]: r for r in read_tsv(P24_WORK / "pages.tsv")}
    rows = []
    for pid, img, pdir in read_tsv(P24_WORK / "read-list.tsv"):
        plan_path = Path(pdir) / "plan.json"
        plan = json.loads(plan_path.read_text())
        images = plan.get("images") or []
        if not (plan.get("uses_regions") and images and not plan.get("fallback")):
            continue
        meta = pages_meta[pid]
        rows.append(
            {
                "id": pid,
                "image": Path(img),
                "plan_dir": Path(pdir),
                "plan": plan,
                "images": images,
                "set": meta[2],
                "truth": meta[3],
                "photographed": meta[4] == "1",
                "lines": int(meta[5]),
                "wide": float(meta[6]),
            }
        )
    return rows


def run_one(model, processor, chat, image_path: Path, tmp_dir: Path) -> dict:
    import mlx.core as mx
    from mlx_vlm import stream_generate
    from PIL import Image

    im = Image.open(image_path)
    w, h = im.size
    if max(w, h) > MAX_SIDE:
        im = im.copy()
        im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        tmp_img = tmp_dir / f"{image_path.stem}-{time.time_ns()}.png"
        im.save(tmp_img)
        use_path = tmp_img
    else:
        use_path = image_path

    mx.reset_peak_memory()
    t0 = time.time()
    parts: list[str] = []
    ids: list[int] = []
    last = None
    looped = None
    try:
        for r in stream_generate(
            model,
            processor,
            chat,
            image=[str(use_path)],
            max_tokens=MAX_TOKENS,
            temperature=0.0,
        ):
            parts.append(r.text)
            last = r
            if r.token is not None:
                ids.append(int(r.token))
                if len(ids) % 32 == 0:
                    lp = loop_period(ids)
                    if lp is not None:
                        looped = lp
                        break
    finally:
        if use_path != image_path and use_path.exists():
            use_path.unlink()

    wall = time.time() - t0
    raw = "".join(parts).strip()
    gen_tok = getattr(last, "generation_tokens", len(ids)) if last is not None else 0
    prompt_tok = getattr(last, "prompt_tokens", 0) if last is not None else 0
    finish = "loop" if looped else ("length" if gen_tok >= MAX_TOKENS else "stop")
    peak_gb = round(mx.get_peak_memory() / 2**30, 2)
    return {
        "text": "" if looped else raw,
        "raw_len": len(raw),
        "seconds": round(wall, 3),
        "prompt_tokens": int(prompt_tok),
        "completion_tokens": int(gen_tok),
        "finish": finish,
        "loop_period": looped,
        "mlx_peak_gb": peak_gb,
        "w": w,
        "h": h,
    }


def cmd_collect(limit: int | None) -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    if not (LIGHTON_REPO / "config.json").exists():
        raise SystemExit(f"Missing LightOnOCR-3-4B-MLX weights: {LIGHTON_REPO}")

    import mlx.core as mx
    import mlx_vlm
    from mlx_vlm import load
    from mlx_vlm.prompt_utils import apply_chat_template

    pages = load_region_pages()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    todo = [p for p in pages if not (OUT_DIR / p["id"] / "reads.json").exists()]
    if limit:
        todo = todo[:limit]
    print(f"lightonocr-3-4b-mlx8: {len(todo)}/{len(pages)} region-read pages to run", flush=True)
    if not todo:
        return

    mx.set_cache_limit(256 * 2**20)
    t_load = time.time()
    model, processor = load(str(LIGHTON_REPO), trust_remote_code=True)
    load_s = round(time.time() - t_load, 2)
    chat = apply_chat_template(processor, model.config, "", num_images=1)
    print(f"Loaded LightOnOCR-3-4B-MLX 8-bit (mlx_vlm {mlx_vlm.__version__}) in {load_s}s", flush=True)

    with tempfile.TemporaryDirectory(prefix="news-local-") as tmp:
        tmp_dir = Path(tmp)
        for idx, page in enumerate(todo, 1):
            pid = page["id"]
            dest = OUT_DIR / pid
            dest.mkdir(parents=True, exist_ok=True)

            whole_res = run_one(model, processor, chat, page["image"], tmp_dir)
            (dest / "whole.txt").write_text(whole_res["text"], encoding="utf-8")

            crop_results = []
            crop_texts = []
            t_reg = time.time()
            for img_name in page["images"]:
                cpath = page["plan_dir"] / img_name
                cres = run_one(model, processor, chat, cpath, tmp_dir)
                crop_texts.append(cres["text"])
                crop_results.append(
                    {
                        "image": img_name,
                        "seconds": cres["seconds"],
                        "prompt_tokens": cres["prompt_tokens"],
                        "completion_tokens": cres["completion_tokens"],
                        "chars": len(cres["text"]),
                        "finish": cres["finish"],
                        "loop_period": cres["loop_period"],
                        "w": cres["w"],
                        "h": cres["h"],
                    }
                )
            reg_wall = round(time.time() - t_reg, 3)
            combined = "\n\n".join(t for t in crop_texts if t)
            (dest / "regions.txt").write_text(combined, encoding="utf-8")

            rec = {
                "id": pid,
                "model": "prithivMLmods/LightOnOCR-3-4B-MLX/8bit",
                "runtime": f"mlx-vlm {mlx_vlm.__version__}",
                "load_s": load_s,
                "requests": len(crop_results),
                "whole_seconds": whole_res["seconds"],
                "whole_prompt_tokens": whole_res["prompt_tokens"],
                "whole_completion_tokens": whole_res["completion_tokens"],
                "whole_finish": whole_res["finish"],
                "whole_peak_gb": whole_res["mlx_peak_gb"],
                "regions_seconds": reg_wall,
                "regions_prompt_tokens": sum(c["prompt_tokens"] for c in crop_results),
                "regions_completion_tokens": sum(c["completion_tokens"] for c in crop_results),
                "empty_crops": sum(1 for c in crop_results if c["chars"] == 0),
                "loop_crops": sum(1 for c in crop_results if c["finish"] == "loop"),
                "length_crops": sum(1 for c in crop_results if c["finish"] == "length"),
                "per_crop": crop_results,
            }
            (dest / "reads.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            ratio_s = reg_wall / max(0.01, whole_res["seconds"])
            ratio_tok = (rec["regions_prompt_tokens"] + rec["regions_completion_tokens"]) / max(
                1, rec["whole_prompt_tokens"] + rec["whole_completion_tokens"]
            )
            print(
                f"[{idx}/{len(todo)}] {pid} ({rec['requests']} crops): "
                f"whole {whole_res['seconds']}s ({whole_res['prompt_tokens']}+{whole_res['completion_tokens']} tok, {whole_res['finish']}) | "
                f"regions {reg_wall}s ({rec['regions_prompt_tokens']}+{rec['regions_completion_tokens']} tok, "
                f"empty={rec['empty_crops']} loop={rec['loop_crops']} len={rec['length_crops']}) | "
                f"time {ratio_s:.2f}x tok {ratio_tok:.2f}x",
                flush=True,
            )


def cmd_report() -> None:
    sys.path.insert(0, str(HERE))
    import newspaper_shape_reads as nsr

    pages = load_region_pages()
    rows = []
    for p in pages:
        pid = p["id"]
        rdir = OUT_DIR / pid
        if not (rdir / "reads.json").exists():
            raise SystemExit(f"Missing result for {pid}: run collect first")
        rec = json.loads((rdir / "reads.json").read_text())
        whole = (rdir / "whole.txt").read_text()
        regions = (rdir / "regions.txt").read_text()
        prepare_s = round(p["plan"].get("prepare_seconds", 0.0), 2)
        w_tok = rec["whole_prompt_tokens"] + rec["whole_completion_tokens"]
        r_tok = rec["regions_prompt_tokens"] + rec["regions_completion_tokens"]
        row = {
            "id": pid,
            "truth": p["truth"],
            "requests": rec["requests"],
            "prepare_seconds": prepare_s,
            "whole_seconds": round(rec["whole_seconds"], 2),
            "regions_seconds": round(rec["regions_seconds"], 2),
            "total_regions_seconds": round(rec["regions_seconds"] + prepare_s, 2),
            "time_ratio_read_only": round(rec["regions_seconds"] / max(0.01, rec["whole_seconds"]), 2),
            "time_ratio_with_detect": round((rec["regions_seconds"] + prepare_s) / max(0.01, rec["whole_seconds"]), 2),
            "whole_prompt_tokens": rec["whole_prompt_tokens"],
            "whole_completion_tokens": rec["whole_completion_tokens"],
            "regions_prompt_tokens": rec["regions_prompt_tokens"],
            "regions_completion_tokens": rec["regions_completion_tokens"],
            "prompt_token_ratio": round(rec["regions_prompt_tokens"] / max(1, rec["whole_prompt_tokens"]), 2),
            "total_token_ratio": round(r_tok / max(1, w_tok), 2),
            "whole_finish": rec["whole_finish"],
            "empty_crops": rec["empty_crops"],
            "loop_crops": rec["loop_crops"],
            "length_crops": rec["length_crops"],
            "whole_chars": len(nsr.norm(whole)),
            "regions_chars": len(nsr.norm(regions)),
            "char_delta_pct": round(100.0 * (len(nsr.norm(regions)) - len(nsr.norm(whole))) / max(1, len(nsr.norm(whole))), 1),
            "similarity": round(nsr.similarity(whole, regions), 1),
            "word_f1_between": round(nsr.word_f1(regions, whole), 1),
            "hyphen_joins_whole": nsr.hyphen_joins(whole),
            "hyphen_joins_regions": nsr.hyphen_joins(regions),
        }
        matched, moved = nsr.order(regions, whole)
        row["lines_matched"], row["lines_out_of_order"] = matched, moved
        tpath = TRUTH / f"{pid}.txt"
        if tpath.exists():
            ref = tpath.read_text()
            row["cer_whole"] = round(nsr.cer(whole, ref), 1)
            row["cer_regions"] = round(nsr.cer(regions, ref), 1)
            row["wf1_whole"] = round(nsr.word_f1(whole, ref), 1)
            row["wf1_regions"] = round(nsr.word_f1(regions, ref), 1)
            _, row["truth_out_of_order_whole"] = nsr.order(whole, ref)
            _, row["truth_out_of_order_regions"] = nsr.order(regions, ref)
        rows.append(row)

    def med(k):
        return round(statistics.median(r[k] for r in rows), 2)

    summary = {
        "n_pages": len(rows),
        "total_requests": sum(r["requests"] for r in rows),
        "median_requests": med("requests"),
        "median_whole_seconds": med("whole_seconds"),
        "median_regions_seconds": med("regions_seconds"),
        "median_total_regions_seconds": med("total_regions_seconds"),
        "median_time_ratio_read_only": med("time_ratio_read_only"),
        "median_time_ratio_with_detect": med("time_ratio_with_detect"),
        "median_whole_prompt_tokens": med("whole_prompt_tokens"),
        "median_regions_prompt_tokens": med("regions_prompt_tokens"),
        "median_prompt_token_ratio": med("prompt_token_ratio"),
        "median_total_token_ratio": med("total_token_ratio"),
        "median_similarity": med("similarity"),
        "median_word_f1_between": med("word_f1_between"),
        "pages_with_empty_crops": sum(1 for r in rows if r["empty_crops"] > 0),
        "pages_with_loop_crops": sum(1 for r in rows if r["loop_crops"] > 0),
        "pages_with_length_crops": sum(1 for r in rows if r["length_crops"] > 0),
        "total_empty_crops": sum(r["empty_crops"] for r in rows),
        "total_loop_crops": sum(r["loop_crops"] for r in rows),
        "total_length_crops": sum(r["length_crops"] for r in rows),
        "hyphen_joins_whole": [
            sum(r["hyphen_joins_whole"][0] for r in rows),
            sum(r["hyphen_joins_whole"][1] for r in rows),
        ],
        "hyphen_joins_regions": [
            sum(r["hyphen_joins_regions"][0] for r in rows),
            sum(r["hyphen_joins_regions"][1] for r in rows),
        ],
    }
    out_json = {
        "measured": "W46.p25-newspaper-false-pos-and-box-4turn, 2026-12-19, LightOnOCR-3-4B-MLX 8-bit, M3 Pro 18 GB",
        "summary": summary,
        "pages": rows,
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(out_json, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("\nPer-page:")
    for r in rows:
        extra = ""
        if "cer_whole" in r:
            extra = f" | TRUTH CER {r['cer_whole']}%->{r['cer_regions']}% WF1 {r['wf1_whole']}->{r['wf1_regions']}"
        print(
            f"  {r['id']:5s} ({r['truth']:9s}) req={r['requests']:2d} "
            f"t={r['whole_seconds']:5.1f}s->{r['regions_seconds']:5.1f}s(+{r['prepare_seconds']:.1f}s) "
            f"({r['time_ratio_with_detect']:.2f}x) "
            f"ptok={r['prompt_token_ratio']:.2f}x ttok={r['total_token_ratio']:.2f}x "
            f"sim={r['similarity']:5.1f} wf1={r['word_f1_between']:5.1f} dchar={r['char_delta_pct']:+5.1f}% "
            f"emp={r['empty_crops']} lp={r['loop_crops']} len={r['length_crops']}{extra}"
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--limit", type=int, default=None)
    sub.add_parser("report")
    args = ap.parse_args()
    if args.cmd == "collect":
        cmd_collect(args.limit)
    else:
        cmd_report()


if __name__ == "__main__":
    main()
