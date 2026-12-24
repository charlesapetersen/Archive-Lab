#!/usr/bin/env python3
"""Freeze the W52 OvisOCR3 subset locally, or score its fetched Sherlock replies."""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from statistics import mean, median

import weekly_vllm as W

SOURCE_PACKS = ("mc54-ov-r400-20261221", "l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222")
KEY = "ovisocr3"
MAX_PIXELS = 2880 ** 2
# OvisOCR3 uses Qwen3VLProcessor / Qwen2VLImageProcessorFast in vLLM 0.31.0,
# which reads flat mm_processor_kwargs["max_pixels"] (nested images_kwargs was ignored in job 56919015).
TREATMENT = {"mm_processor_kwargs": {"max_pixels": MAX_PIXELS}}
TERMINAL = ("ok", "cap", "error")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def candidate_result(pack_result):
    return pack_result / "ext" / KEY


def contract(candidate):
    settings = read(candidate / "status.json")["settings"]
    # Only the location of the same pinned snapshot can differ.
    settings["settings"]["engine"].pop("model")
    return settings


def reply(candidate, page):
    record = read(candidate / "results" / "ocr" / KEY / (page["id"] + ".json"))
    if any(record[k] != page[k] for k in ("id", "stratum", "sha256")) or record["status"] not in TERMINAL:
        raise ValueError("reply does not match its frozen page: " + page["id"])
    return record


def round_robin(pages, count):
    by_stratum = defaultdict(list)
    for page in sorted(pages, key=lambda p: (p["sha256"], p["id"])):
        by_stratum[page["stratum"]].append(page)
    return [page for index in range(max(map(len, by_stratum.values()))) for s in sorted(by_stratum)
            for page in by_stratum[s][index:index + 1]][:count]


def freeze(source, rerun, output):
    from PIL import Image

    if output.exists():
        raise FileExistsError(output)

    sys.path.insert(0, str(W.HERE.parents[1] / "colab"))
    from run_pack_remote import validate_vllm_ocr_ext_pack

    candidates = [candidate_result(rerun / name) for name in SOURCE_PACKS]
    configs = [read(where / "prepared.json") for where in candidates]
    source_config = read(source / SOURCE_PACKS[0] / "candidates.json")[0]
    baseline = contract(candidates[0])
    if any(contract(c) != baseline for c in candidates[1:]):
        raise ValueError("baseline settings differ")
    if baseline["settings"]["chat_kwargs"] is not None:
        raise ValueError("expected uncapped baseline chat settings")
    tuned = dict(source_config, pilot_min_ok=0, chat_kwargs=TREATMENT)
    support = source / SOURCE_PACKS[0] / "colab_support"
    for script, digest in (
        ("boxes_run.py", baseline["runner_sha256"]),
        ("boxes_parse.py", baseline["parser_sha256"]),
        ("family_run.py", baseline["settings"]["family_run_sha256"]),
        ("family_parse.py", baseline["settings"]["family_parse_sha256"]),
    ):
        if sha(support / script) != digest:
            raise ValueError("baseline runner or parser differs: " + script)

    by_status = defaultdict(list)
    counts = Counter()
    ids = set()
    for name, candidate, config in zip(SOURCE_PACKS, candidates, configs):
        pack = source / name
        if any(config[k] != value for k, value in dict(source_config, pilot_min_ok=0).items()):
            raise ValueError("baseline candidate differs: " + name)
        for row in W.rows(pack / "ext_manifest.jsonl"):
            if row["id"] in ids:
                raise ValueError("duplicate baseline page: " + row["id"])
            ids.add(row["id"])
            status = reply(candidate, row)["status"]
            with Image.open(pack / row["image"]) as image:
                width, height = image.size
            large = width * height > MAX_PIXELS
            counts[f"{'above' if large else 'at_or_below'}_{status}"] += 1
            if large:
                reply_path = candidate / "results" / "ocr" / KEY / (row["id"] + ".json")
                by_status[status].append(dict(row, width=width, height=height, source_pack=name,
                                              baseline_status=status, baseline_reply_sha256=sha(reply_path)))
    errors = sorted(by_status["error"], key=lambda p: (p["stratum"], p["sha256"]))
    problem = errors + round_robin(by_status["cap"], 40 - len(errors))
    normal = round_robin(by_status["ok"], 20)
    if len(problem) != 40 or len(normal) != 20 or len({p["stratum"] for p in problem}) < 6:
        raise ValueError("requested paired sample is unavailable")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=f".{output.name}-") as staging:
        stage = Path(staging)
        (stage / "images").mkdir()
        first = source / SOURCE_PACKS[0]
        shutil.copytree(support, stage / "colab_support", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy2(first / "pack-type.json", stage)
        save(stage / "candidates.json", [tuned])
        picked = problem + normal
        for page in picked:
            W.clone(source / page["source_pack"] / page["image"], stage / page["image"])
        rows = [json.dumps({k: p[k] for k in ("id", "image", "stratum", "sha256")}) + "\n" for p in picked]
        (stage / "ext_manifest.jsonl").write_text("".join(rows), encoding="utf-8")
        (stage / "pilot3.jsonl").write_text("".join(rows[:3]), encoding="utf-8")
        save(stage / "probe-freeze.json", {"baseline": baseline, "max_pixels": MAX_PIXELS,
                                          "scope_counts": dict(counts), "pages": picked})
        validated = validate_vllm_ocr_ext_pack(stage)
        stage.rename(output)
    print(validated)
    print(dict(counts))


def summarize(pairs, bootstrap_ci):
    token_deltas = [p[5] - p[4] for p in pairs if p[4] is not None and p[5] is not None]
    return {
        "pages": len(pairs),
        "baseline_counts": dict(Counter(p[0] for p in pairs)),
        "limited_counts": dict(Counter(p[1] for p in pairs)),
        "baseline_mean_nes": mean(p[2] for p in pairs),
        "limited_mean_nes": mean(p[3] for p in pairs),
        "delta_nes": mean(p[3] - p[2] for p in pairs),
        "delta_ci95": bootstrap_ci([p[3] - p[2] for p in pairs]),
        "prompt_tokens_paired": len(token_deltas),
        "median_prompt_token_delta": median(token_deltas) if token_deltas else None,
    }


def score(freeze_path, rerun, fetched):
    sys.path.insert(0, str(W.HERE.parents[1] / "colab"))
    from ext_colab_score import B, REPO_MANIFEST, S, bootstrap_ci

    freeze = read(freeze_path)
    pages = freeze["pages"]
    baseline = freeze["baseline"]
    expected = deepcopy(baseline)
    expected["settings"]["chat_kwargs"] = TREATMENT
    probe = candidate_result(fetched)
    if W.run_state(fetched) != "COMPLETED" or contract(probe) != expected:
        raise ValueError("probe is incomplete or its settings differ beyond the prescribed limit")
    repo = {B.slug(r): r for r in W.rows(REPO_MANIFEST)}
    wanted = {key for page in pages for key in (page["id"], repo[page["id"]]["page_id"])}
    names = B.index_names(B.default_search(), wanted)

    groups = defaultdict(list)
    for page in pages:
        frozen = repo[page["id"]]
        if frozen["stratum"] != page["stratum"] or frozen["image_sha256"] != page["sha256"]:
            raise ValueError("page no longer matches the frozen benchmark: " + page["id"])
        candidates = list(dict.fromkeys(names.get(page["id"], []) + names.get(frozen["page_id"], [])))
        _, text_path = B.locate(frozen, candidates)
        truth = text_path.read_text(encoding="utf-8")
        old = candidate_result(rerun / page["source_pack"])
        if contract(old) != baseline:
            raise ValueError("baseline settings changed since the freeze")
        reply_path = old / "results" / "ocr" / KEY / (page["id"] + ".json")
        if sha(reply_path) != page["baseline_reply_sha256"]:
            raise ValueError("baseline reply changed since the freeze: " + page["id"])
        before, after = reply(old, page), reply(probe, page)
        if before["status"] != page["baseline_status"]:
            raise ValueError("baseline status changed since the freeze: " + page["id"])
        n0, n1 = [S.score(truth, rec.get("raw") or "", "extension-v1")["nes"] for rec in (before, after)]
        tokens = [(rec.get("usage") or {}).get("prompt_tokens") for rec in (before, after)]
        pair = (before["status"], after["status"], n0, n1, *tokens)
        groups["all"].append(pair)
        groups["baseline_normal" if before["status"] == "ok" else "baseline_cap_or_error"].append(pair)
    result = {name: summarize(pairs, bootstrap_ci) for name, pairs in groups.items()}
    result["scope_counts"] = freeze["scope_counts"]
    print(json.dumps(result, indent=2))


def audit(source, reports, colab):
    """Count image sizes over already scored extension pack/page runs, without rescoring."""
    from PIL import Image

    sys.path.insert(0, str(W.HERE.parents[1] / "corpus"))
    import ext_colab_batch as B

    refs = defaultdict(list)
    for row in W.rows(B.MANIFEST):
        refs[row["stratum"], row["image_sha256"]].append(row)
    totals = Counter()
    unique = {}
    dimensions = {}
    packs = 0
    for path in sorted(reports.glob("ext-*.json")):
        report = read(path)
        if not isinstance(report, dict) or report.get("candidate") != KEY:
            continue
        name = report["pack_name"]
        root = source / name
        if not (root / "ext_manifest.jsonl").is_file():
            root = colab / "packs" / name
        wanted = {row["stratum"]: row["pages"] for row in report["rows"]}
        matched = [r for r in W.rows(root / "ext_manifest.jsonl") if r["stratum"] in wanted]
        if Counter(row["stratum"] for row in matched) != wanted:
            raise ValueError("scored page counts differ from " + name)
        fingerprint = hashlib.sha256()
        for row in matched:
            image_key = row["sha256"]
            matching = refs[row["stratum"], image_key]
            # Some older packed pages have a shorter ID than the canonical frozen row.
            exact = [ref for ref in matching if B.slug(ref) == row["id"]]
            if len(exact or matching) != 1:
                raise ValueError("scored pack has no unique frozen manifest row: " + name)
            ref = (exact or matching)[0]
            fingerprint.update(f"{B.slug(ref)}:{image_key}:{ref['truth_sha256']}\n".encode())
            if image_key not in dimensions:
                path = root / row["image"]
                if sha(path) != image_key:
                    raise ValueError("staged image digest differs: " + row["id"])
                with Image.open(path) as image:
                    dimensions[image_key] = image.width * image.height
            large = dimensions[image_key] > MAX_PIXELS
            unique[B.slug(ref)] = large
            totals["scored"] += 1
            totals["above"] += large
        if fingerprint.hexdigest() != report["input_manifest_sha256"]:
            raise ValueError("scored manifest fingerprint differs: " + name)
        packs += 1
    print(json.dumps(dict(totals, scored_packs=packs, distinct_pages=len(unique),
                          distinct_above=sum(unique.values())), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    commands = {"freeze": (freeze, ("source", "rerun", "output")),
                "score": (score, ("freeze_path", "rerun", "fetched")),
                "audit": (audit, ("source", "reports", "colab"))}
    for name, (_, args) in commands.items():
        command = sub.add_parser(name)
        for arg in args:
            command.add_argument(arg, type=Path)
    args = vars(parser.parse_args())
    action = args.pop("action")
    commands[action][0](**args)


if __name__ == "__main__":
    main()
