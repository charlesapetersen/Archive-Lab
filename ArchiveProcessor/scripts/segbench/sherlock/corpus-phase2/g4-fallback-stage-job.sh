#!/bin/bash
#SBATCH --job-name=w52-g4fb-stage
#SBATCH --partition=normal
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=02:00:00
# W52.colab-sherlock-g4-a100-fallback: CPU staging for the bundled G4/A100-only packs
# (`W46.seg-scale-96win-probe` and `2C-2` in `W52.colab-jan15-p2-surplus`).
#   sbatch ... g4-fallback-stage-job.sh ROOT SH_DIR
# Hashes the exact tar that will be extracted, validates safe member names before extraction,
# fetches any missing HF models (Qwen3.6-27B-FP8, pinned Qwen3.5-2B; Qwen3.5-9B is already fetched by stage-job.sh),
# and merges LoRA adapters in bf16 on CPU using an isolated, version-pinned peft overlay per required version.
set -euo pipefail
ROOT="$1"; SH_DIR="$2"
: "${SLURM_JOB_ID:?must run as a Slurm job}"
source "$SH_DIR/sh.env"
KIT="$ROOT/kit/g4-fallback"
MANIFEST="$KIT/g4-fallback.json"
[ -s "$MANIFEST" ] || { echo "missing $MANIFEST"; exit 2; }
FB_ROOT="$ROOT/g4-fallback"
mkdir -p "$FB_ROOT/merged" "$HF_HOME" "$SH_SHIM" "$SCRATCH/cache/pip"
run() { apptainer -s exec --bind "$SCRATCH,$GROUP_HOME" --env PIP_CACHE_DIR="$SCRATCH/cache/pip" \
  --env PYTHONPATH="$SH_SHIM" --env HF_HOME="$HF_HOME" "$SH_IMG" "$@"; }

# Verify exact tar bytes directly against manifest AND safely extract into $FB_ROOT/<name>/
"$FS_PY" - "$MANIFEST" "$KIT" "$FB_ROOT" <<'PY'
import hashlib, json, os, re, shutil, sys, tarfile
from pathlib import Path

manifest_path, kit_dir, fb_root = map(Path, sys.argv[1:4])
SAFE_RE = re.compile(r"^[A-Za-z0-9._-]+$")

def safe_component(value: str, label: str) -> str:
    if not isinstance(value, str) or not value or value in (".", "..") or not SAFE_RE.fullmatch(value):
        raise SystemExit(f"unsafe {label}: {value!r}")
    return value

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def safe_extract(tar_path: Path, dest: Path) -> None:
    dest_r = dest.resolve()
    with tarfile.open(tar_path, mode="r") as tf:
        members = tf.getmembers()
        for m in members:
            if m.islnk() or m.issym() or m.isdev() or m.isfifo():
                raise SystemExit(f"refusing non-regular tar member {m.name!r} in {tar_path.name}")
            if os.path.isabs(m.name):
                raise SystemExit(f"refusing absolute tar member {m.name!r} in {tar_path.name}")
            target = (dest_r / m.name).resolve()
            try:
                target.relative_to(dest_r)
            except ValueError:
                raise SystemExit(f"refusing escaping tar member {m.name!r} in {tar_path.name}")
        tf.extractall(dest_r, members=members)

manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
packs = manifest.get("packs") or []
if not packs:
    raise SystemExit("g4-fallback.json lists no packs")

for p in packs:
    name = safe_component(p["name"], "pack name")
    tar_name = safe_component(p["tar"], "tar name")
    if tar_name != f"{name}.tar":
        raise SystemExit(f"unexpected tar name {tar_name!r} for pack {name!r}")
    tar_path = (kit_dir / tar_name).resolve()
    if tar_path.parent != kit_dir.resolve() or not tar_path.is_file():
        raise SystemExit(f"missing or escaping tar: {tar_name}")
    sha_path = kit_dir / f"{tar_name}.sha256"
    if sha_path.is_file():
        parts = sha_path.read_text(encoding="utf-8").strip().split()
        if len(parts) < 2 or parts[1] != tar_name or parts[0] != p["sha256"]:
            raise SystemExit(f"{tar_name}.sha256 does not match manifest")
    got = sha256_file(tar_path)
    if got != p["sha256"]:
        raise SystemExit(f"{tar_name}: sha256 mismatch ({got} != {p['sha256']})")
    dest = fb_root / name
    dest.mkdir(parents=True, exist_ok=True)
    safe_extract(tar_path, dest)
    print(f"verified and unpacked {name} -> {dest}", flush=True)
PY

models_raw=$("$FS_PY" - "$MANIFEST" <<'PY'
import json, sys
for m in json.load(open(sys.argv[1]))["models"]:
    print(m["model"] + "\t" + (m.get("revision") or ""))
PY
)
if [ -n "$models_raw" ]; then
  while IFS=$'\t' read -r model rev; do
    [ -n "$model" ] || continue
    echo "download $model${rev:+@$rev}"
    if [ -n "$rev" ]; then
      apptainer -s exec --bind "$SCRATCH,$GROUP_HOME" --env HF_HOME="$HF_HOME" "$SH_IMG" \
        hf download "$model" --revision "$rev" --exclude '*.gguf' --exclude '*.pth' --exclude 'original/*' > /dev/null
    else
      apptainer -s exec --bind "$SCRATCH,$GROUP_HOME" --env HF_HOME="$HF_HOME" "$SH_IMG" \
        hf download "$model" --exclude '*.gguf' --exclude '*.pth' --exclude 'original/*' > /dev/null
    fi
  done <<< "$models_raw"
fi

merges_raw=$("$FS_PY" - "$MANIFEST" <<'PY'
import json, re, sys
SAFE = re.compile(r"^[A-Za-z0-9._-]+$")
for p in json.load(open(sys.argv[1]))["packs"]:
    pname = p["name"]
    assert SAFE.fullmatch(pname) and pname not in (".", "..")
    for c in p["candidates"]:
        if c.get("adapter_rel"):
            key = c["key"]
            assert SAFE.fullmatch(key) and key not in (".", "..")
            print("\t".join([pname, key, c["adapter_rel"], c["base_model"], c.get("base_revision") or ""]))
PY
)

if [ -n "$merges_raw" ]; then
  while IFS=$'\t' read -r pname key adapter_rel base_model base_rev; do
    [ -n "$pname" ] || continue
    adapter="$FB_ROOT/$pname/$adapter_rel"
    out="$FB_ROOT/merged/$pname/$key"
    mkdir -p "$FB_ROOT/merged/$pname"
    adapter_cfg_sha=$("$FS_PY" -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$adapter/adapter_config.json")
    if [ -f "$out/config.json" ] && [ -f "$out/.merge-receipt.json" ]; then
      if "$FS_PY" -c 'import json,sys
r=json.load(open(sys.argv[1]))
assert r["pack"]==sys.argv[2] and r["key"]==sys.argv[3] and r["base_model"]==sys.argv[4] and r["base_revision"]==sys.argv[5] and r["adapter_config_sha256"]==sys.argv[6]' \
        "$out/.merge-receipt.json" "$pname" "$key" "$base_model" "$base_rev" "$adapter_cfg_sha" 2>/dev/null; then
        echo "merged model already verified at $out"
        continue
      fi
    fi

    peft_version=$(run python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("peft_version") or "")' \
      "$adapter/adapter_config.json")
    [[ -z "$peft_version" || "$peft_version" =~ ^[0-9]+(\.[0-9]+)*$ ]] || { echo "unpinnable peft_version $peft_version"; exit 2; }
    ENV_TAG="${peft_version:-unpinned}"
    ENV="$GROUP_HOME/$USER/envs/peft-overlay-$ENV_TAG"
    if [ ! -x "$ENV/bin/python" ]; then
      ENV_TMP="$ENV.tmp.$SLURM_JOB_ID"
      rm -rf "$ENV_TMP"
      mkdir -p "$(dirname "$ENV")"
      run python3 -m venv --system-site-packages "$ENV_TMP"
      run "$ENV_TMP/bin/python" -m pip install -q --disable-pip-version-check --no-deps "peft${peft_version:+==$peft_version}"
      run "$ENV_TMP/bin/python" -c 'import torch, transformers, peft
print("torch", torch.__version__, "transformers", transformers.__version__, "peft", peft.__version__)
assert torch.__version__.endswith("+cu129"), "the overlay replaced the image torch"'
      mv "$ENV_TMP" "$ENV" || { [ -x "$ENV/bin/python" ] || exit 1; rm -rf "$ENV_TMP"; }
    fi

    rm -rf "$out.tmp"
    run env HF_HUB_OFFLINE=1 "$ENV/bin/python" - "$base_model" "$base_rev" "$adapter" "$out.tmp" "$pname" "$key" "$adapter_cfg_sha" <<'PY'
import gc, json, sys
from pathlib import Path
import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoProcessor

base_model, base_rev, adapter_dir, out_dir, pname, key, cfg_sha = sys.argv[1:8]
rev = base_rev or None
out = Path(out_dir)
out.mkdir(parents=True, exist_ok=True)
base = AutoModelForImageTextToText.from_pretrained(base_model, revision=rev, dtype=torch.bfloat16)
peft_model = PeftModel.from_pretrained(base, adapter_dir)
merged = peft_model.merge_and_unload()
merged.save_pretrained(str(out), safe_serialization=True)
AutoProcessor.from_pretrained(base_model, revision=rev).save_pretrained(str(out))
(out / ".merge-receipt.json").write_text(json.dumps({
    "pack": pname,
    "key": key,
    "base_model": base_model,
    "base_revision": base_rev,
    "adapter_config_sha256": cfg_sha,
}, indent=2) + "\n", encoding="utf-8")
del merged, peft_model, base
gc.collect()
print(f"merged {pname}/{key} onto {base_model}@{rev} -> {out}")
PY
    rm -rf "$out"
    mv "$out.tmp" "$out"
  done <<< "$merges_raw"
fi
echo "g4-fallback staged at $FB_ROOT"
