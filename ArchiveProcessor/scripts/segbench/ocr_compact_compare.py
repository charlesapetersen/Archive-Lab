#!/usr/bin/env python3
"""Compare complete OCR panels or strata on frozen inputs. Aggregate output only."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

from ocr_compact_panels import DATASETS, P, S, panel_pages, summarize

OWNER_CONTROLS = ("apple-vision", "lightonocr-3-4b-mlx8", "qwen3-vl-8b-mlx4", "qwen3.5-9b-mlx4")
PUBLIC_CONTROLS = {("lightonocr3-4b", "FarmShare native"), ("paddleocr-vl1.6", "Sherlock native")}


def saved_rows(root, jobs, inputs, score_row, group=None):
    expected = {job["id"]: job["sha256"] for job in jobs}
    if inputs != expected:
        raise ValueError(f"{root.name}: inputs do not match the frozen panel")
    rows = {}
    for job in jobs:
        if group is not None and job["group"] != group:
            continue
        path = root / "pages" / (job["id"] + ".json")
        if not path.is_file():
            raise ValueError(f"{root.name}: missing attempted page {job['id']}")
        rows[job["id"]] = score_row(job, json.loads(path.read_text()))
    return rows


def kraken_score(job, reading):
    if (reading["id"], reading["sha256"]) != (job["id"], job["sha256"]):
        raise ValueError("Kraken receipt has the wrong page or image digest")
    ok = reading["status"] == "ok"
    return {
        **S.score(job["truth"].decode(), reading["text"] if ok else "", job["stratum"]),
        "ok": ok, "status": reading["status"], "seconds": reading["seconds"],
    }


def kraken_results(roots, jobs, group):
    """Join disjoint Colab slices only when their full inference settings agree."""
    settings = [json.loads((root / "settings.json").read_text()) for root in roots]
    if any(contract != settings[0] for contract in settings[1:]):
        raise ValueError("Kraken slices use different inputs or inference settings")
    if settings[0]["jobs"] != {job["id"]: job["sha256"] for job in jobs}:
        raise ValueError("Kraken settings do not match the frozen panel")
    result = {}
    for job in jobs:
        if group is not None and job["group"] != group:
            continue
        paths = [root / "pages" / (job["id"] + ".json") for root in roots]
        found = [path for path in paths if path.is_file()]
        if len(found) != 1:
            raise ValueError(f"expected one Kraken receipt for {job['id']}, found {len(found)}")
        result[job["id"]] = kraken_score(job, json.loads(found[0].read_text()))
    return result


def owner_control(route, job):
    stem = job["id"] + "-original"
    if route == "apple-vision":
        text = (P.CACHE / "vision" / (stem + ".txt")).read_text()
    else:
        data = json.loads((P.CACHE / "local" / route / (stem + ".json")).read_text())
        meta = data["meta"]
        if meta["job"] != stem:
            raise ValueError("saved managed control has the wrong page ID")
        text = (data.get("parsed") or {}).get("text", "") if meta["status"] == "ok" else ""
    return S.score(job["truth"].decode(), text)["nes"]


def controls(panel, jobs):
    if panel == "owner96":
        return {route: {job["id"]: owner_control(route, job) for job in jobs} for route in OWNER_CONTROLS}
    result = defaultdict(dict)
    with (P.RESULTS / "ocr-scorers-pages.csv").open() as source:
        for row in csv.DictReader(source):
            if row["set"] == panel and (row["route"], row["family"]) in PUBLIC_CONTROLS:
                result[row["route"]][row["page"]] = float(row["nes"])
    if any(rows.keys() != {job["id"] for job in jobs} for rows in result.values()):
        raise ValueError("saved public control coverage differs from the frozen panel")
    if result.keys() != {route for route, _ in PUBLIC_CONTROLS}:
        raise ValueError("missing a historical public comparator")
    return result


def compare(panel, datasets, minicpm, kraken, group=None):
    jobs = panel_pages(panel, datasets)
    if group is not None and all(job["group"] != group for job in jobs):
        raise ValueError(f"{panel}: unknown group {group}")
    settings = json.loads((minicpm / "run.json").read_text())
    if settings["panel"] != panel or settings["inputs"] != {
        job["id"]: [job["sha256"], P.digest(job["truth"]), job["group"]] for job in jobs
    }:
        raise ValueError("MiniCPM receipts were scored on different references or inputs")
    reads = saved_rows(minicpm, jobs, {k: v[0] for k, v in settings["inputs"].items()}, lambda _, row: row, group)
    baselines = controls(panel, jobs)
    companion = None
    if kraken:
        companion = kraken_results(kraken, jobs, group)
        baselines["kraken-ppocrv6-medium"] = {pid: row["nes"] for pid, row in companion.items()}

    groups = defaultdict(list)
    for job in jobs:
        if job["id"] in reads:
            groups[job["group"]].append(job["id"])
    if group is None:
        groups["all"] = list(reads)
    result = {}
    for name, ids in groups.items():
        arm = [reads[pid] for pid in ids]
        comparison = {
            "minicpm": summarize(arm),
            "paired_nes_page_bootstrap": {
                route: S.paired([row["nes"] for row in arm], [baseline[pid] for pid in ids], rounds=1600)
                for route, baseline in baselines.items()
            },
        }
        if companion:
            comparison["kraken"] = S.aggregate([companion[pid] for pid in ids])
            comparison["kraken_outcomes"] = {
                status: sum(companion[pid]["status"] == status for pid in ids)
                for status in ("ok", "blank", "error")
            }
        result[name] = comparison
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=("owner96", "public895"))
    parser.add_argument("minicpm", type=Path)
    parser.add_argument("--kraken", type=Path, action="append",
                        help="Kraken results directory. Repeat for separate slices.")
    parser.add_argument("--group", help="score one complete frozen group, such as public895 L8")
    parser.add_argument("--datasets", type=Path, default=DATASETS)
    args = parser.parse_args()
    print(json.dumps(compare(args.panel, args.datasets, args.minicpm, args.kraken, args.group), indent=2))


if __name__ == "__main__":
    main()
