#!/usr/bin/env python3
"""Extend the compact whole-page MLX pilot to the frozen owner-96 and public-895.

Run under heavy-run.py with MLX-VLM 0.8.5 and ocr-panel-requirements.txt,
plus lxml and markdown-it-py.
Use a checksum-verified local snapshot. Write only metrics to a private
output directory. Rerunning with that directory resumes unfinished pages.
"""

import argparse
from collections import Counter, defaultdict
import fcntl
from hashlib import file_digest
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import resource
from statistics import median, quantiles
import sys
from time import perf_counter

from PIL import Image, ImageDraw, ImageFont

import ocr_bhl_mlx as pilot
from ocr_mac_local import LOOP_WINDOW

sys.path.append(str(Path(__file__).resolve().parent / "corpus"))
import routes as corpus

P, S = pilot.scorer.P, pilot.scorer
IMAGE_SIDE = 2048
MINICPM_REVISION = "e25a68a1434d6696b2ed98b4c6ef6746e1c7b405"
MINICPM_WEIGHTS_SHA256 = "a8a8a3cfc3fc1ef2eebe5ceb456cbfe45d9b04bbb6395ab7f64f375fcf0520ff"
DATASETS = Path.home() / "Library/Application Support/Archive Suite/ArchiveSuite-Colab/datasets"


def panel_pages(panel, datasets=DATASETS):
    if panel == "owner96":
        owner = {row["page"]: row for row in P.rows() if row["page"] not in P.AGREEMENT}
        manifest = json.loads((P.CACHE / "manifest.json").read_text())
        jobs = {
            job["page"]: job for job in manifest["jobs"]
            if job["scale"] == "original" and job["page"] not in P.AGREEMENT
        }
        if jobs.keys() != owner.keys() or len(jobs) != 96:
            raise ValueError("owner images and scored references must cover the same 96 pages")
        return [
            dict(id=pid, stratum="S0", group=owner[pid]["kind"], sha256=job["sha256"],
                 image=P.CACHE / "images" / (job["id"] + ".jpg"),
                 truth=(P.TRUTH / "truth" / (pid + ".txt")).read_bytes())
            for pid, job in sorted(jobs.items())
        ]
    jobs = {corpus.job_id(row): row for row in corpus.frozen(corpus.RESULTS / "manifest.jsonl")}
    staged = datasets / "public895"
    images = corpus.C.read_jsonl(staged / "public895.jsonl")
    if len(images) != 895 or len(jobs) != 895 or {row["id"] for row in images} != jobs.keys():
        raise ValueError("expected exactly one staged image per frozen public page")
    if any(row["stratum"] != jobs[row["id"]]["stratum"] for row in images):
        raise ValueError("staged public strata differ from the frozen reference")
    return corpus.run_order([
        dict(id=row["id"], stratum=row["stratum"], group=row["stratum"], sha256=row["sha256"],
             image=staged / "images" / Path(row["image"]).name,
             truth=Path(jobs[row["id"]]["truth"]).read_bytes())
        for row in images
    ])


def control_pages(out):
    """Generated blanks and sparse text, independent of the owner draw's word threshold."""
    images = out / "control-images"
    images.mkdir(parents=True, exist_ok=True)
    jobs = []
    tones = (255, 240, 210)
    for tone in tones:
        for layout in ("plain", "ruled", "borders", "speckled"):
            image = Image.new("L", (1000, 1400), tone)
            draw = ImageDraw.Draw(image)
            if layout == "ruled":
                for y in range(140, 1300, 35):
                    draw.line((100, y, 900, y), fill=tone - 28)
            elif layout == "borders":
                draw.rectangle((0, 0, 999, 1399), outline=50, width=20)
            elif layout == "speckled":
                for i in range(70):
                    x, y = (i * 373) % 1000, (i * 179) % 1400
                    draw.ellipse((x, y, x + 2, y + 3), fill=tone - 67)
            for label, text in (("blank", ""), ("sparse", "Box 17")):
                tile = image.copy()
                if text:
                    ImageDraw.Draw(tile).text((130, 110), text, fill=40, font=ImageFont.load_default(size=20))
                key = f"{label}-{tone}-{layout}"
                path = images / f"{key}.png"
                tile.save(path)
                jobs.append(dict(id=key, stratum="S0", group=label, sha256=P.digest(path.read_bytes()),
                                 image=path, truth=text.encode()))
    return jobs


def summarize(rows):
    seconds = [row["seconds"] for row in rows]
    return {
        **S.aggregate(rows),
        "outcomes": dict(Counter(row["status"] for row in rows)),
        "median_s": median(seconds),
        "p95_s": quantiles(seconds, n=20, method="inclusive")[-1] if len(seconds) > 1 else seconds[0],
        "total_s": sum(seconds),
        "peak_mlx_gib": max(row["mlx_gib"] for row in rows),
        "peak_process_rss_gib": max(row["rss_gib"] for row in rows),
    }


def collect(args, jobs):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import mlx.core as mx
    from mlx_vlm import load
    from mlx_vlm.prompt_utils import apply_chat_template

    prompt, repo = pilot.ROUTES["minicpm"]
    runtime = version("mlx-vlm")
    if runtime != "0.8.5" or args.snapshot.name != MINICPM_REVISION:
        raise ValueError("use the measured MiniCPM snapshot and MLX-VLM 0.8.5")
    settings = {
        "panel": args.panel, "repo": repo, "revision": MINICPM_REVISION,
        "mlx_vlm": runtime, "mlx": version("mlx"), "pillow": version("pillow"),
        "prompt": prompt, "long_side": IMAGE_SIDE, "max_tokens": pilot.MAX_TOKENS,
        "temperature": 0, "loop_window": LOOP_WINDOW,
        "inputs": {job["id"]: [job["sha256"], P.digest(job["truth"]), job["group"]] for job in jobs},
    }
    contract = args.out / "run.json"
    if contract.exists() and json.loads(contract.read_text()) != settings:
        raise ValueError("saved run uses different inputs or inference settings")
    P.save(contract, settings)
    pages = args.out / "pages"
    pending = [job for job in jobs if not (pages / (job["id"] + ".json")).exists()][:args.limit]
    if pending:
        with (args.snapshot / "model.safetensors").open("rb") as weights:
            if file_digest(weights, "sha256").hexdigest() != MINICPM_WEIGHTS_SHA256:
                raise ValueError("MiniCPM weights differ from the measured snapshot")
        mx.set_cache_limit(256 * 2**20)
        start = perf_counter()
        model, processor = load(str(args.snapshot), trust_remote_code=False)
        chat = apply_chat_template(processor, model.config, prompt, num_images=1, enable_thinking=False)
        print(f"Loaded in {perf_counter() - start:.2f} s", flush=True)
        for index, job in enumerate(pending):
            if index and args.minutes and perf_counter() - start >= args.minutes * 60:
                break
            data = job["image"].read_bytes()
            if P.digest(data) != job["sha256"]:
                raise ValueError("image digest differs from frozen manifest")
            with Image.open(io.BytesIO(data)) as source:
                image = source.convert("RGB")
            image.thumbnail((IMAGE_SIDE, IMAGE_SIDE), Image.Resampling.LANCZOS)
            mx.reset_peak_memory()
            page_start = perf_counter()
            try:
                text, status = pilot.read(model, processor, chat, image, "minicpm")
            except Exception as exc:
                text, status = "", f"error:{type(exc).__name__}"
            result = {
                "status": status, "ok": status == "ok", "seconds": perf_counter() - page_start,
                "mlx_gib": mx.get_peak_memory() / 2**30,
                "rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30,
                **S.score(job["truth"].decode(), text, job["stratum"]),
            }
            P.save(pages / (job["id"] + ".json"), result)
            print(f"{index + 1}/{len(pending)} {status} {result['seconds']:.1f} s", flush=True)

    groups = defaultdict(list)
    complete = []
    for job in jobs:
        receipt = pages / (job["id"] + ".json")
        if receipt.is_file():
            row = json.loads(receipt.read_text())
            groups[job["group"]].append(row)
            complete.append(row)
    if complete:
        P.save(args.out / "summary.json", {
            "expected": len(jobs), "score": summarize(complete),
            "groups": {group: summarize(rows) for group, rows in groups.items()},
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=("owner96", "public895", "controls"))
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--minutes", type=float)
    parser.add_argument("--datasets", type=Path, default=DATASETS)
    parser.add_argument("--audit-inputs", action="store_true")
    args = parser.parse_args()
    if (args.limit is not None and args.limit < 1) or (args.minutes is not None and args.minutes <= 0):
        parser.error("limit and minutes must be positive")
    if args.audit_inputs:
        if args.panel == "controls":
            parser.error("controls are generated at collection time")
        jobs = panel_pages(args.panel, args.datasets)
        if any(P.digest(job["image"].read_bytes()) != job["sha256"] for job in jobs):
            raise ValueError("image digest differs from frozen manifest")
        print(f"{args.panel}: {len(jobs)} images and references available")
        return
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        jobs = control_pages(args.out) if args.panel == "controls" else panel_pages(args.panel, args.datasets)
        collect(args, jobs)


if __name__ == "__main__":
    main()
