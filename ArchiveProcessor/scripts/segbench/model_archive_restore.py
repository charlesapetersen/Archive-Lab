#!/usr/bin/env python3
"""W52.colab-dec27-archive-close: prove that the December 2026 model archive restores by itself.

    LAB=~/.local/share/visionocr-ocrlab/venv/bin/python        # mlx 0.32.3, mlx-vlm 0.7.4, as the kept builds were made
    python3 ops/autonomous/heavy-run.py run -- $LAB model_archive_restore.py smoke  --archive DIR --work SCRATCH
    python3 ops/autonomous/heavy-run.py run -- $LAB model_archive_restore.py worker --archive DIR --work SCRATCH
    python3 ops/autonomous/heavy-run.py run -- $LAB model_archive_restore.py merge  --archive DIR --work SCRATCH \
        --torch "$(torch-env.sh)"

`smoke` loads every kept MLX build from the archive and answers three archived strips or windows with the script that
made the archived predictions, then compares the raw text. `worker` does the same through the app's
LocalModelWorker.py, from a snapshot folder. `merge` builds MLX weights again from the archived adapter and base and
compares them, tensor by tensor, with the archived build.

THE ISOLATION. Each step runs in its own process under `sandbox-exec`, with empty HF_HOME, HF hub, MLX_HOME and
XDG_CACHE_HOME folders, the offline flags set, the network denied (loopback allowed, for the worker) and reads denied
to every other place these weights are kept: the Hugging Face caches, ~/Models and the old Archive Test folders. A
step that needs a file the archive lacks therefore fails. The empty cache folders are checked to be empty afterwards.

Writes only SCRATCH: one receipt a step (receipts/*.json, with no page text) and the rebuilt weights.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request

HERE = Path(__file__).resolve().parent
WORKER = HERE.parents[1] / "macOS/Sources/ArchiveProcessor/LocalModels/LocalModelWorker.py"
HOME = Path.home()
VOLUME = Path("/Volumes/Archive Test")
DENIED = [HOME / ".cache/huggingface", HOME / "Library/Caches/ArchiveSuiteRehearsal/mlx-hf", HOME / "Models",
          HOME / ".local/share/visionocr-ocrlab/hf", HOME / ".local/share/visionocr-ocrlab/mlx",
          HOME / "Library/Caches/ArchiveSuiteRehearsal/W52.proc-note-link-vlm-localize",
          VOLUME / "ArchiveSuite-W52-hf", VOLUME / "ArchiveSuite-W52-mlx", VOLUME / "ArchiveSuiteRehearsal-offload"]
VAL = "1A-1/receipts/mac-bitwidth/v3-1a1-val400-{}.json"
V2 = "1A-1/receipts/width-and-model-2.0/v2-{}-val400.json"
# build, kind, the archived predictions it must repeat (None: no archived predictions for that build)
BUILDS = [
    ("note-link-v2-frozen/mlx-4bit-local", "strip-v2", V2.format("4bit")),
    ("note-link-v2-frozen/train-full-ep3/mlx-4bit", "strip-v2", V2.format("4bit")),
    ("note-link-v2-frozen/train-full-ep3/mlx-8bit", "strip-v2", V2.format("8bit")),
    ("1A-1/mlx/mlx-4bit", "strip-v3", "1A-1/receipts/mac/v3-1a1-gate3-4-bit-val400.json"),
    ("1A-1/mlx/mlx-8bit", "strip-v3", VAL.format("8bit")),
    ("1A-1/mlx-bitwidth/mlx-6bit", "strip-v3", VAL.format("6bit")),
    ("1A-1/mlx-bitwidth/mlx-mixed-4-8attn", "strip-v3", VAL.format("mixed-4-8attn")),
    ("1A-1/mlx-bitwidth/mlx-mixed-4-8edge", "strip-v3", VAL.format("mixed-4-8edge")),
    ("1B-1/mlx/mlx-4bit", "note", "1B-1/mlx-4bit-predictions.jsonl"),
    ("1B-1/mlx/mlx-8bit", "note", "1B-1/mlx-8bit-predictions.jsonl"),
    ("1B-2/mlx/mlx-4bit", "note-dual", "1B-2/eval/mlx-4bit-preds.jsonl"),
    ("1B-2/mlx/mlx-8bit", "note-dual", "1B-2/eval/mlx-8bit-preds.jsonl"),
    ("1B-3/mlx/mlx-4bit", "note", "1B-3/mlx-4bit-predictions.jsonl"),
    ("1B-3/mlx/mlx-8bit", "note", "1B-3/mlx-8bit-predictions.jsonl"),
    ("seg-shipped-c1-mlx8", "window", "seg-1c1-arm-a-two-run-gate/shipped-c1"),
    ("seg-1c1-arm-a-mlx8-bf16/seed-41", "window", "seg-1c1-arm-a-two-run-gate/arm-a-41"),
    ("seg-1c1-arm-a-mlx8-bf16/seed-47", "window", "seg-1c1-arm-a-two-run-gate/arm-a-47"),
    ("seg-1c1-arm-a-mlx8/seed-41/mlx-8bit", "window", None),
    ("seg-1c1-arm-a-mlx8/seed-47/mlx-8bit", "window", None),
]
WORKER_BUILDS = ("note-link-v2-frozen/mlx-4bit-local", "1A-1/mlx/mlx-4bit", "1A-1/mlx/mlx-8bit",
                 "1B-1/mlx/mlx-4bit", "1B-3/mlx/mlx-4bit", "seg-shipped-c1-mlx8")


def rows_of(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def slug(name):
    return name.replace("/", "__")


def profile(archive):
    deny = "".join(f'(deny file-read* (subpath "{os.path.realpath(p)}"))' for p in DENIED if p.exists())
    if not str(archive).startswith(str(VOLUME)):       # a restored copy: the archive itself is out of reach too
        deny += f'(deny file-read* (subpath "{VOLUME}"))(allow file-read* (subpath "{os.path.realpath(archive)}"))'
    return ('(version 1)(allow default)(deny network*)(allow network* (local ip "localhost:*"))'
            '(allow network-outbound (remote ip "localhost:*"))' + deny)


class Isolated:
    """Empty caches for one step; `leftovers` after it says whether anything was fetched or cached in them."""

    def __init__(self, archive, work, name):
        self.archive, self.root = archive, work / "isolated" / f"{slug(name)}-{secrets.token_hex(3)}"
        for d in ("hf/hub", "mlx", "xdg"):
            (self.root / d).mkdir(parents=True)
        path = os.pathsep.join(map(str, (HERE, HERE / "colab", HERE / "institutional-compute")))
        self.env = {"HOME": str(HOME), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "TMPDIR": os.environ.get("TMPDIR", "/tmp"),
                    "LANG": "en_US.UTF-8", "HF_HOME": str(self.root / "hf"), "HF_HUB_CACHE": str(self.root / "hf/hub"),
                    "HUGGINGFACE_HUB_CACHE": str(self.root / "hf/hub"), "ARCHIVE_MODEL_HF_HOME": str(self.root / "hf"),
                    "MLX_HOME": str(self.root / "mlx"), "XDG_CACHE_HOME": str(self.root / "xdg"), "HF_HUB_OFFLINE": "1",
                    "TRANSFORMERS_OFFLINE": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": path}

    def command(self, argv):
        return ["/usr/bin/sandbox-exec", "-p", profile(self.archive), *map(str, argv)]

    def run(self, argv, log, extra_path=()):
        env = dict(self.env, PYTHONPATH=os.pathsep.join([*map(str, extra_path), self.env["PYTHONPATH"]]))
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("w") as fh:
            return subprocess.run(self.command(argv), env=env, stdout=fh, stderr=subprocess.STDOUT).returncode

    def leftovers(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")
                      if p.is_file() and p.name not in ("CACHEDIR.TAG", ".gitignore"))


def receipt(work, name, data):
    path = work / "receipts" / f"{slug(name)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1) + "\n")
    print(json.dumps({"step": name, **{k: v for k, v in data.items() if not isinstance(v, (list, dict))}}), flush=True)


# --- the three archived inputs each build answers ------------------------------------------------------------------

def strip_pack(archive, work):
    """Three validation strips on which the archived v2 and v3 answers all name a marker."""
    pack = work / "packs/strips"
    if (pack / "val.jsonl").is_file():
        return pack
    source = archive / "1A-1/pack"
    refs = {r["strip_id"] for r in json.loads((archive / V2.format("4bit")).read_text())["receipts"] if r["raw_text"] != "[]"}
    rows = [r for r in rows_of(source / "val.jsonl") if r["strip_id"] in refs][:3]
    images = {r.get("image_rel") or r["image"] for r in rows}
    pack.mkdir(parents=True, exist_ok=True)
    with tarfile.open(source / "images.tar") as tar:
        tar.extractall(pack, members=[m for m in tar.getmembers() if m.name in images], filter="data")
    shutil.copy(source / "colab-pack.json", pack)
    write_rows(pack / "val.jsonl", rows)
    return pack


def window_pack(archive, work):
    """gate_replay.py's folder, cut to one Lincoln window and two validation windows."""
    pack = work / "packs/windows"
    source = archive / "seg-1c1-arm-a-gate-inputs-and-dev"
    for name, file, n in (("gate-anchor", "gate-windows.jsonl", 1), ("gate-validation", "windows.jsonl", 2)):
        if not (pack / name / file).is_file():
            rows = rows_of(source / name / file)[:n]
            for r in rows:
                for page in r["window"]:
                    rel = Path("images") / r["box"] / f"{page}.jpg"
                    (pack / name / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(source / name / rel, pack / name / rel)
            write_rows(pack / name / file, rows)
    return pack


def answers(archive, work, build, kind, box):
    """Ask the build; return {input id: raw text} in this run, the archived texts' reader, and the exit code."""
    model, out, log = archive / build, work / "runs" / slug(build), work / "logs" / f"{slug(build)}.log"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    if kind.startswith("strip"):
        pack = strip_pack(archive, work)
        tool = HERE / "note_link_vlm_mlx_eval.py" if kind == "strip-v2" else archive / "1A-1/receipts/mac-bitwidth/mac_eval.py"
        code = box.run([sys.executable, "-u", tool, "eval", "--model", model, "--pack", pack, "--jsonl", "val.jsonl", "--out",
                        out / "out.json", "--require-manifest", "--max-tokens", 512, "--min-pixels", 3136, "--max-pixels", 500192,
                        "--no-enable-thinking"], log)
        got = json.loads((out / "out.json").read_text())["receipts"] if (out / "out.json").is_file() else []
        return {r["strip_id"]: (r["raw_text"], r["image_grid_thw"]) for r in got}, code
    if kind.startswith("note"):
        run = build.split("/")[0]
        tool = archive / "eval-scripts" / ("eval_1b2_mlx.py" if kind == "note-dual" else "eval_1b1_mlx.py")
        code = box.run([sys.executable, "-u", tool, "--model", model, "--pack", archive / run / "pack", "--out", out / "out.jsonl",
                        "--summary-out", out / "summary.json", "--limit", 3], log, extra_path=[archive / run / "pack"])
        got = rows_of(out / "out.jsonl") if (out / "out.jsonl").is_file() else []
        return {f"{r['id']}|{r['task_id']}": (r["raw"], r["grid"]) for r in got}, code
    code = box.run([sys.executable, "-u", archive / "seg-1c1-arm-a-gate-inputs-and-dev/gate_replay.py", window_replay(archive, work, out),
                    "arm", model], log)
    return window_texts(out / "gate/arm"), code


def window_replay(archive, work, out):
    for name in ("gate-anchor", "gate-validation"):
        (out / name).symlink_to(window_pack(archive, work) / name)
    return out


def window_texts(folder):
    return {f"{name}|{r['collection']}|{r['window']}": (r["result"], r["status"]) for name in ("gate-anchor", "gate-validation")
            if (folder / name / "answers.jsonl").is_file() for r in rows_of(folder / name / "answers.jsonl")}


def archived(archive, kind, ref):
    if kind.startswith("strip"):
        return {r["strip_id"]: (r["raw_text"], r["image_grid_thw"]) for r in json.loads((archive / ref).read_text())["receipts"]}
    if kind.startswith("note"):
        return {f"{r['id']}|{r['task_id']}": (r["raw"], r["grid"]) for r in rows_of(archive / ref)}
    return window_texts(archive / ref)


def decisions(text):
    """What the app keeps of a segmentation answer: the decision at each gap."""
    try:
        body = json.loads(text)
        return [(tuple(b["between"]), b["decision"]) for b in body["boundaries"]]
    except (ValueError, KeyError, TypeError):
        return None


def compare(kind, got, want):
    out = []
    for key, (text, shape) in got.items():
        ref = want.get(key)
        row = {"input": hashlib.sha256(key.encode()).hexdigest()[:12], "grid_or_status": shape}
        if ref is not None:
            row.update(text_equal=text == ref[0], shape_equal=shape == ref[1])
            if kind == "window":
                row["decisions_equal"] = decisions(text) is not None and decisions(text) == decisions(ref[0])
        else:
            row["parsed"] = shape == "ok"
        out.append(row)
    return out


def cmd_smoke(a):
    bad = 0
    for build, kind, ref in BUILDS:
        done = a.work / "receipts" / f"smoke__{slug(build)}.json"
        if (a.only and a.only not in build) or (done.is_file() and json.loads(done.read_text())["passed"]):
            continue
        t0, box = time.time(), Isolated(a.archive, a.work, build)
        got, code = answers(a.archive, a.work, build, kind, box)
        rows = compare(kind, got, archived(a.archive, kind, ref) if ref else {})
        ok = code == 0 and len(rows) >= 3 and not box.leftovers() and all(
            r["text_equal"] and r["shape_equal"] if ref else r["parsed"] for r in rows)
        bad += not ok
        receipt(a.work, f"smoke/{build}", {
            "passed": ok, "exit": code, "inputs": len(rows), "reference": ref or "none archived: answers only checked to parse",
            "text_equal": sum(bool(r.get("text_equal")) for r in rows), "seconds": round(time.time() - t0, 1), "cached_files": box.leftovers(), "rows": rows})
    return bool(bad)


# --- the app's worker ----------------------------------------------------------------------------------------------

def cmd_worker(a):
    bad = 0
    for build, kind, ref in BUILDS:
        if build not in WORKER_BUILDS or (a.only and a.only not in build):
            continue
        t0, box = time.time(), Isolated(a.archive, a.work, "worker-" + build)
        repo, revision = "archive-suite/" + slug(build).replace("__", "-"), hashlib.sha1(build.encode()).hexdigest()
        snapshot = box.root / "hf/hub" / ("models--" + repo.replace("/", "--")) / "snapshots" / revision
        snapshot.parent.mkdir(parents=True)
        subprocess.run(["/bin/cp", "-Rc", str(a.archive / build), str(snapshot)], check=True)
        files = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)} for p in sorted(snapshot.iterdir())
                 if p.suffix in (".json", ".jinja", ".safetensors", ".txt", ".model")}
        secret = secrets.token_hex(16)
        env = dict(box.env, ARCHIVE_MODEL_REPO=repo, ARCHIVE_MODEL_REVISION=revision, ARCHIVE_MODEL_SECRET=secret,
                   ARCHIVE_MODEL_FILES=json.dumps(files))
        log = (a.work / "logs" / f"worker-{slug(build)}.log")
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("w") as err:
            p = subprocess.Popen(box.command([sys.executable, "-u", WORKER, "serve"]), env=env, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=err, text=True)
            port = next((line.split()[1] for line in p.stdout if line.startswith("ARCHIVE_MODEL_PORT")), None)
            got = {}
            for key, prompt, images, shape in requests(a.archive, a.work, build, kind) if port else ():
                content = [{"type": "image_url", "image_url": {"url": "data:image/png;base64," +
                            base64.b64encode(Path(i).read_bytes()).decode()}} for i in images] + [{"type": "text", "text": prompt}]
                body = {"messages": [{"role": "user", "content": content}], "max_tokens": 1500, "temperature": 0.0,
                        "enable_thinking": False}
                req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", json.dumps(body).encode(),
                                             {"Content-Type": "application/json", "Authorization": secret})
                with urllib.request.urlopen(req, timeout=600) as reply:
                    text = json.load(reply)["choices"][0]["message"]["content"]
                got[key] = (text, shape)
            p.stdin.close()
            code = p.wait(timeout=60)
        rows = compare(kind, got, archived(a.archive, kind, ref))
        ok = len(rows) == 3 and all(r["text_equal"] for r in rows)
        bad += not ok
        for row in rows:                  # the worker reports no grid; the archived shape was only carried through
            row.pop("shape_equal"), row.pop("grid_or_status")
        receipt(a.work, f"worker/{build}", {"passed": ok, "exit": code, "inputs": len(rows), "files_hashed": len(files),
                                            "text_equal": sum(r["text_equal"] for r in rows),
                                            "seconds": round(time.time() - t0, 1), "rows": rows})
        shutil.rmtree(snapshot)
    return bool(bad)


def requests(archive, work, build, kind):
    want = archived(archive, kind, next(ref for b, _, ref in BUILDS if b == build))
    if kind.startswith("strip"):
        import note_link_vlm_common as common
        pack = strip_pack(archive, work)
        for r in rows_of(pack / "val.jsonl"):
            yield r["strip_id"], common.build_prompt(coord_mode="qwen3_norm1000"), [pack / (r.get("image_rel") or r["image"])], want[r["strip_id"]][1]
    elif kind.startswith("note"):
        pack = archive / build.split("/")[0] / "pack"
        sys.path.insert(0, str(pack))
        import note_def_contract as task
        import note_def_pack as tools
        for r in rows_of(pack / "val.jsonl")[:3]:
            key = f"{r['id']}|{task.TASK}"
            yield key, task.PROMPTS[task.TASK], [tools.resolve_image(pack, r)], want[key][1]
    else:
        pack = window_pack(archive, work)
        for name, file in (("gate-anchor", "gate-windows.jsonl"), ("gate-validation", "windows.jsonl")):
            for r in rows_of(pack / name / file):
                key = f"{name}|{r['box']}|{r['window']}"
                yield key, r["prompt"], [pack / name / "images" / r["box"] / f"{n}.jpg" for n in r["window"]], want[key][1]


# --- building the weights again ------------------------------------------------------------------------------------

def tensor_diff(new, old):
    """Tensors that differ between two builds, by bytes; None when the names differ."""
    def table(folder):
        out = {}
        for f in sorted(Path(folder).glob("*.safetensors")):
            with f.open("rb") as fh:
                size = int.from_bytes(fh.read(8), "little")
                for name, t in json.loads(fh.read(size)).items():
                    if name != "__metadata__":
                        out[name] = (f, 8 + size + t["data_offsets"][0], t["data_offsets"][1] - t["data_offsets"][0], t["dtype"], t["shape"])
        return out

    def digest(entry):
        with entry[0].open("rb") as fh:
            fh.seek(entry[1])
            return hashlib.sha256(fh.read(entry[2])).hexdigest(), entry[3], entry[4]
    a, b = table(new), table(old)
    if a.keys() != b.keys():
        return len(a), None
    return len(a), sum(digest(a[k]) != digest(b[k]) for k in a)


def hub_layout(root, repo, revision, source):
    """The archived base as a hub snapshot, so the unchanged scripts find it by name."""
    folder = root / "hub" / ("models--" + repo.replace("/", "--"))
    (folder / "refs").mkdir(parents=True)
    (folder / "refs/main").write_text(revision)
    (folder / "snapshots").mkdir()
    subprocess.run(["/bin/cp", "-Rc", str(source), str(folder / "snapshots" / revision)], check=True)


def cmd_merge(a):
    bad = 0
    bases = a.archive / "bases"
    vl = ("Qwen/Qwen3-VL-4B-Instruct", "ebb281ec70b05090aa6165b016eac8ec08e71b17", bases / "Qwen3-VL-4B-Instruct-ebb281ec70b0")
    seg = ("Qwen/Qwen3.5-2B", "15852e8c16360a2fea060d615a32b45270f8a8fc", bases / "Qwen3.5-2B-15852e8c1636")
    # 1A-1 was quantized on the GPU, 1B-1 and 1B-3 on the CPU: mx.quantize rounds some scales differently on each
    for run, adapter, device in (("1A-1", "best_adapter", "gpu"), ("1B-1", "adapter", "cpu"), ("1B-3", "adapter", "cpu")):
        name = f"merge/{run}"
        if (a.only and a.only not in name) or passed(a.work, name):
            continue
        t0, box, out = time.time(), Isolated(a.archive, a.work, name), a.work / "rebuilt" / run
        hub_layout(box.root / "hf", *vl)
        shutil.rmtree(out, ignore_errors=True)
        code = 0
        for bits in (4, 8):
            code = box.run([sys.executable, "-u", HERE / "note_link_vlm_mlx_eval.py", "merge-convert", "--adapter", a.archive / run / adapter,
                            "--out", out, "--direct-mlx-merge", "--bits", bits, "--mlx-device", device, "--min-pixels", 3136, "--max-pixels", 500192],
                           a.work / "logs" / f"{slug(name)}-{bits}bit.log")
            if code != 0:
                break
        bad += finish(a, name, t0, code, {b: (out / b, a.archive / run / "mlx" / b) for b in ("mlx-4bit", "mlx-8bit")})
    for seed in ("41", "47"):
        name = f"merge/1C-1-seed-{seed}"
        if (a.only and a.only not in name) or passed(a.work, name):
            continue
        found = sorted((a.archive / f"1C-1-adapters/seg-1c1-arm-a-seed{seed}").rglob("adapter_model.safetensors"))
        bad += segmenter(a, name, found[0].parent, "float32", seg,
                         {"merged": a.archive / f"seg-1c1-arm-a-mlx8/seed-{seed}/merged-parent",
                          "mlx-8bit": a.archive / f"seg-1c1-arm-a-mlx8/seed-{seed}/mlx-8bit"})
    name = "merge/1C-2-seed-41"
    if not ((a.only and a.only not in name) or passed(a.work, name)):
        bad += segmenter(a, name, a.archive / "1C-2/seed-41/adapter", "bfloat16", None, {"mlx-8bit": None})
    return bool(bad)


def passed(work, name):
    path = work / "receipts" / f"{slug(name)}.json"
    return path.is_file() and json.loads(path.read_text())["passed"]


def segmenter(a, name, adapter, dtype, base, wanted):
    """train_seg.py merge, then mac --bits 8. With no base, the parent is the archived merged one: a copy of the run's
    train.json names it, since the original names the training machine's folder."""
    t0, box, out = time.time(), Isolated(a.archive, a.work, name), a.work / "rebuilt" / slug(name)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    if base:
        hub_layout(box.root / "hf", *base)
        source = adapter
    else:
        source = out / "run/adapter"
        shutil.copytree(adapter, source)
        config = json.loads((adapter.parent / "train.json").read_text())
        config.update(model=str(a.archive / "1C-2/seg-2b-merged"))
        config.pop("revision", None)
        (out / "run/train.json").write_text(json.dumps(config, indent=1))
    tool, logs = HERE / "institutional-compute/train_seg.py", a.work / "logs"
    code = box.run([a.torch, "-u", tool, "merge", "--adapter", source, "--out", out / "merged", "--dtype", dtype], logs / f"{slug(name)}-merge.log")
    if code == 0:
        code = box.run([sys.executable, "-u", tool, "mac", "--merged", out / "merged", "--out", out / "mlx-8bit", "--bits", 8, "--windows", 2,
                        "--pack", a.archive / "seg-1c1-arm-a-gate-inputs-and-dev/gate-anchor"], logs / f"{slug(name)}-mac.log")
    return finish(a, name, t0, code, {k: (out / k, v) for k, v in wanted.items()})


def finish(a, name, t0, code, pairs):
    sys.path.insert(0, str(HERE / "institutional-compute"))
    from train_seg import sha256_of
    builds, ok = {}, code == 0
    for key, (new, old) in pairs.items() if code == 0 else ():
        row = {"weights_sha256": sha256_of(new)}
        if old is not None:
            n, changed = tensor_diff(new, old)
            row.update(archived_sha256=sha256_of(old), tensors=n, tensors_changed=changed)
            ok = ok and changed == 0
        else:                             # 1C-2's 8-bit build was not kept; its digest was recorded when it was scored
            want = json.loads((a.archive / "1C-2/seed-41-eval/runs/s41-anchor-1/meta.json").read_text())["weights_sha256"]
            row.update(recorded_sha256=want)
            ok = ok and row["weights_sha256"] == want
        builds[key] = row
    receipt(a.work, name, {"passed": ok, "exit": code, "seconds": round(time.time() - t0, 1), "builds": builds})
    return not ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("smoke", "worker", "merge"))
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--torch", help="a python with torch, transformers and peft, for `merge`")
    ap.add_argument("--only", help="only the builds whose name holds this")
    a = ap.parse_args(argv)
    sys.path[:0] = [str(HERE), str(HERE / "colab"), str(HERE / "institutional-compute")]
    a.archive, a.work = a.archive.resolve(), a.work.resolve()
    return {"smoke": cmd_smoke, "worker": cmd_worker, "merge": cmd_merge}[a.step](a)


if __name__ == "__main__":
    raise SystemExit(main())
