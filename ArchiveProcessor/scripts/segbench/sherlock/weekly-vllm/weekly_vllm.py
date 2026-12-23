#!/usr/bin/env python3
"""The weekly Sherlock bundle of queued vLLM Colab packs (W52.sherlock-weekly-vllm-batch).

    build BUNDLE                   Mac: copy every queued vLLM pack into BUNDLE with this kit
    presubmit BUNDLE               Mac, before `batch_mac.py send`: skip what Colab has finished or is running
    import BUNDLE                  Mac, after `batch_mac.py fetch`: move the results where Colab's would be
    prepare BUNDLE ROOT GROUP...   Sherlock CPU job: pinned snapshots and checks, in the vLLM image
    run BUNDLE ROOT RESULTS GROUP  Sherlock GPU job: each pack of GROUP, by Colab's own runner

build, presubmit and import take --colab DIR (the Colab folder) and --queue DIR (the queue).
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ITEM = "W52.bench-lang-script-expand"
# Candidate keys that go to Sherlock; every other queued pack (Kraken, PaddleOCR, QARI, transformers, T4 specialists)
# stays on Colab.
GROUPS = {"lightonocr3-4b": "lighton", "ovisocr3": "ovis", "bandit-ocr": "ovis"}
MAX_SEQS = 64
PACK_FILES = ("candidates.json", "pack-type.json", "ext_manifest.jsonl", "pilot3.jsonl", "colab_support", "images")
HOME = Path.home()
COLAB = HOME / "Library/Application Support/Archive Suite/ArchiveSuite-Colab"
QUEUE = HOME / ".local/state/agent-manager/colab/queue"


def rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def pack_group(pack):
    """The GPU group of a Colab pack, or None when it stays on Colab."""
    try:
        kind = json.loads((pack / "pack-type.json").read_text())
        cands = json.loads((pack / "candidates.json").read_text())
    except (OSError, ValueError):
        return None
    if kind.get("pack_type") != "vllm-ocr-ext" or kind.get("extra_pip") or not cands:
        return None
    groups = set()
    for c in cands:
        if c.get("adapter") != "vllm" or c.get("pip") or c.get("key") not in GROUPS:
            return None
        if int((c.get("vllm") or {}).get("max_num_seqs", 16)) > MAX_SEQS:
            return None
        groups.add(GROUPS[c["key"]])
    return groups.pop() if len(groups) == 1 else None


def queued(queue):
    """{pack name: queue job} for the bench-expansion jobs in one of Colab's queue folders."""
    out = {}
    for f in sorted(queue.glob("*.json")):
        job = json.loads(f.read_text())
        argv = job.get("argv", [])
        if job.get("item") == ITEM and "run" in argv[:-1]:
            out[argv[argv.index("run") + 1]] = job
    return out


def clone(src, dst):
    """An APFS clone on the Mac (no extra disk), a plain copy elsewhere."""
    if sys.platform != "darwin" or subprocess.call(["cp", "-c", str(src), str(dst)], stderr=subprocess.DEVNULL):
        shutil.copy2(src, dst)


def build(bundle, colab, queue):
    if bundle.exists():
        raise SystemExit("%s exists; a new week gets a new folder" % bundle)
    packs = []
    for name, job in sorted(queued(queue).items()):
        src = colab / "packs" / name
        group = pack_group(src)
        if group is None:
            continue
        dst = bundle / "packs" / name
        dst.mkdir(parents=True)
        for item in PACK_FILES:
            s = src / item
            if s.is_dir():
                shutil.copytree(s, dst / item, copy_function=clone, ignore=shutil.ignore_patterns("__pycache__"))
            elif s.is_file():
                clone(s, dst / item)
        packs.append({"pack": name, "job": job["id"], "group": group, "pages": len(rows(dst / "ext_manifest.jsonl")),
                      "keys": [c["key"] for c in json.loads((dst / "candidates.json").read_text())]})
    if not packs:
        raise SystemExit("no queued vLLM pack")
    sherlock = HERE.parent
    support = bundle / "support/sherlock"
    (support / "bin").mkdir(parents=True)
    (support / "weekly-vllm").mkdir()
    shutil.copy2(sherlock / "sh.env", support / "sh.env")
    shutil.copy2(sherlock / "bin/py", support / "bin/py")
    for f in ("weekly_vllm.py", "submit.sh", "job.sh"):
        shutil.copy2(HERE / f, support / "weekly-vllm" / f)
    shutil.copy2(sherlock.parent / "colab/run_pack_remote.py", support / "weekly-vllm/run_pack_remote.py")
    (bundle / "bundle.json").write_text(json.dumps({"packs": packs}, indent=1) + "\n")
    for g in sorted({p["group"] for p in packs}):
        mine = [p for p in packs if p["group"] == g]
        print("%s: %d packs, %d pages" % (g, len(mine), sum(p["pages"] for p in mine)))


def run_state(res):
    try:
        return json.loads((res / "run_status.json").read_text()).get("state")
    except (OSError, ValueError):
        return None


def presubmit(bundle, colab, queue):
    """Writes skip.txt (finished or running on Colab) and prints the queued jobs to cancel after submit."""
    live = queued(queue)
    running = queued(queue.parent / "running")
    skip, cancel = [], []
    for p in json.loads((bundle / "bundle.json").read_text())["packs"]:
        if run_state(colab / "results" / p["pack"]) == "COMPLETED" or p["pack"] in running:
            skip.append(p["pack"])
        elif p["pack"] in live:
            cancel.append(live[p["pack"]]["id"])
    (bundle / "skip.txt").write_text("".join(s + "\n" for s in skip))
    print("skipped on Sherlock (finished or running on Colab): %d %s" % (len(skip), " ".join(skip)))
    print("AFTER batch.sh submit (not before), cancel these %d queued Colab jobs:" % len(cancel))
    for job in cancel:
        print('  "$HOME/Claude/Agent Manager/bin/colab-job" cancel %s' % job)


def import_results(bundle, colab):
    """results/<pack> of the bundle into Colab's results folder; an older partial run is moved aside, not removed."""
    for src in sorted((bundle / "results").glob("*")):
        if run_state(src) != "COMPLETED":
            print("%s: not completed, left in the bundle" % src.name)
            continue
        dst = colab / "results" / src.name
        if run_state(dst) == "COMPLETED":
            print("%s: Colab already completed it, left in the bundle" % src.name)
            continue
        if dst.exists():
            aside = dst.with_name(dst.name + ".colab-partial")
            if aside.exists():
                print("%s: %s exists, left in the bundle" % (src.name, aside.name))
                continue
            dst.rename(aside)
        shutil.copytree(src, dst)
        print("%s: imported" % src.name)


def selected(bundle, groups):
    skip = bundle / "skip.txt"
    skipped = set(skip.read_text().split()) if skip.is_file() else set()
    return [p for p in json.loads((bundle / "bundle.json").read_text())["packs"]
            if p["group"] in groups and p["pack"] not in skipped]


def prepare(bundle, root, groups):
    """Every pinned snapshot downloaded and checked, per pack, by the pack's own colab_prepare.py. Exit 3: none ready."""
    ready = 0
    for p in selected(bundle, groups):
        pack = bundle / "packs" / p["pack"]
        ext = root / "results" / p["pack"] / "ext"
        ext.mkdir(parents=True, exist_ok=True)
        rc = subprocess.call([sys.executable, "-u", str(pack / "colab_support/colab_prepare.py"),
                              str(pack / "candidates.json"), str(ext)])
        ok = rc == 0 and all(json.loads((ext / k / "prepared.json").read_text())["state"] == "ready" for k in p["keys"])
        print("%s: %s" % (p["pack"], "ready" if ok else "NOT ready"), flush=True)
        ready += ok
    return 0 if ready else 3


def colab_runner(runners_root):
    """Colab's own vllm-ocr-ext runner. Importing it points HF_HOME at Colab's disk, so the job's value is restored."""
    keep = {k: os.environ.get(k) for k in ("HF_HOME", "XDG_CACHE_HOME")}
    sys.path.insert(0, str(HERE))
    from run_pack_remote import run_vllm_ocr_ext_pack
    for k, v in keep.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    os.environ["RUNNERS_ROOT"] = str(runners_root)
    return run_vllm_ocr_ext_pack


def run_group(bundle, root, results, group, runner=None):
    """Each pack in turn. A completed one is skipped, a failed one is recorded and the next goes on."""
    runner = runner or colab_runner(root / "runners" / group)
    failed = []
    for p in selected(bundle, [group]):
        res = root / "results" / p["pack"]
        if run_state(res) == "COMPLETED":
            print("%s: completed already" % p["pack"], flush=True)
        else:
            res.mkdir(parents=True, exist_ok=True)
            try:
                runner(bundle / "packs" / p["pack"], res)
            except Exception as exc:  # noqa: BLE001  one pack's failure does not cost the others
                print("%s: FAILED %s: %s" % (p["pack"], type(exc).__name__, exc), flush=True)
                failed.append(p["pack"])
        # After every pack, so a job that times out has its finished packs in $GROUP_HOME.
        shutil.copytree(res, results / "results" / p["pack"], dirs_exist_ok=True)
    print("group %s done; failed: %s" % (group, " ".join(failed) or "none"))
    return 1 if failed else 0


def main(argv):
    opts, args = {"--colab": COLAB, "--queue": QUEUE}, []
    it = iter(argv)
    for a in it:
        if a in opts:
            opts[a] = Path(next(it))
        else:
            args.append(a)
    cmd, rest = args[0], args[1:]
    if cmd == "build":
        build(Path(rest[0]), opts["--colab"], opts["--queue"])
    elif cmd == "presubmit":
        presubmit(Path(rest[0]), opts["--colab"], opts["--queue"])
    elif cmd == "import":
        import_results(Path(rest[0]), opts["--colab"])
    elif cmd == "prepare":
        return prepare(Path(rest[0]).resolve(), Path(rest[1]), rest[2:])
    elif cmd == "run":
        return run_group(Path(rest[0]).resolve(), Path(rest[1]), Path(rest[2]), rest[3])
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
