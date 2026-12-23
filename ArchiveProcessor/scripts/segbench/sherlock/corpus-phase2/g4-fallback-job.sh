#!/bin/bash
# W52.colab-sherlock-g4-a100-fallback: run one bundled vllm-seg fallback pack on a 48GB+/80GB Sherlock GPU.
#   sbatch ... g4-fallback-job.sh ROOT SH_DIR PACK_NAME
# Iterates over every candidate in $ROOT/g4-fallback/$PACK_NAME/pack-type.json, serves it via vLLM on an
# isolated free port, runs cluster_seg.py run (resumable: skips answered windows), records <key>-metrics.json,
# and rsyncs results into $GROUP_HOME/$USER/archive-suite/sherlock-results/$(basename "$ROOT")/g4-fallback/$PACK_NAME/
# on exit (propagating a failed final transfer).
set -euo pipefail
ROOT="$1"; SH_DIR="$2"; PACK_NAME="$3"
: "${SLURM_JOB_ID:?must run as a Slurm job}"
[[ "$PACK_NAME" =~ ^[A-Za-z0-9._-]+$ && "$PACK_NAME" != "." && "$PACK_NAME" != ".." ]] || {
  echo "unsafe PACK_NAME: $PACK_NAME"; exit 2; }
source "$SH_DIR/sh.env"
export HF_HOME HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
FB_ROOT="$ROOT/g4-fallback"
PACK_DIR="$FB_ROOT/$PACK_NAME"
OUT="$ROOT/out-g4-fallback/$PACK_NAME"
SAVED="$GROUP_HOME/$USER/archive-suite/sherlock-results/$(basename "$ROOT")/g4-fallback/$PACK_NAME"
[ -f "$PACK_DIR/pack-type.json" ] || { echo "missing $PACK_DIR/pack-type.json"; exit 2; }
mkdir -p "$OUT" "$ROOT/logs" "$FB_ROOT/runpacks/$PACK_NAME"

sync_out() {
  mkdir -p "$SAVED" && rsync -a "$OUT/" "$SAVED/"
}
server=""
finish() {
  rc=$?; trap - EXIT
  if [ -n "$server" ]; then
    kill "$server" 2>/dev/null || true
    wait "$server" 2>/dev/null || true
  fi
  if ! sync_out; then
    echo "ERROR: final rsync to $SAVED failed (prior job rc=$rc)" >&2
    exit 1
  fi
  exit "$rc"
}
trap finish EXIT

cands_raw=$("$FS_PY" - "$PACK_DIR/pack-type.json" <<'PY'
import json, re, sys
SAFE = re.compile(r"^[A-Za-z0-9._-]+$")
cfg = json.load(open(sys.argv[1]))
cands = cfg.get("candidates") or []
if not cands:
    raise SystemExit("pack-type.json contains no candidates")
seen = set()
for c in cands:
    key = c["key"]
    if not SAFE.fullmatch(key) or key in (".", ".."):
        raise SystemExit(f"unsafe candidate key: {key!r}")
    if key in seen:
        raise SystemExit(f"duplicate candidate key: {key!r}")
    seen.add(key)
    has_adapter = "1" if c.get("adapter_rel") else "0"
    print("\t".join([key, c["model"], str(c.get("max_model_len", 32768)),
                     str(c.get("concurrency", 8)), has_adapter, json.dumps([str(a) for a in c.get("args", [])])]))
PY
)
[ -n "$cands_raw" ] || { echo "no candidates parsed from $PACK_DIR/pack-type.json"; exit 2; }
mapfile -t cands <<< "$cands_raw"

pick_free_port() {
  "$FS_PY" -c 'import socket
s = socket.socket()
s.bind(("127.0.0.1", 0))
print(s.getsockname()[1])
s.close()'
}

CS="$PACK_DIR/segbench/institutional-compute/cluster_seg.py"
count_answers() {
  local f="$OUT/$1/answers.jsonl"
  if [ -f "$f" ]; then wc -l < "$f" | tr -d ' '; else echo 0; fi
}

requeue_needed=0
failed=0
for row in "${cands[@]}"; do
  IFS=$'\t' read -r key model max_len concurrency has_adapter args_json <<< "$row"
  args_raw=$("$FS_PY" -c 'import json,sys
for a in json.loads(sys.argv[1]): print(a)' "$args_json")
  extra_args=()
  if [ -n "$args_raw" ]; then
    mapfile -t extra_args <<< "$args_raw"
  fi
  echo "=== Fallback candidate $PACK_NAME/$key ($model) ==="
  if [ -f "$OUT/$key-metrics.json" ] && "$FS_PY" -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get("status") == "ok" else 1)' "$OUT/$key-metrics.json" 2>/dev/null; then
    echo "skipping $PACK_NAME/$key: already completed (status=ok in $OUT/$key-metrics.json)"
    continue
  fi
  has_max_num_seqs=0
  for a in "${extra_args[@]}"; do
    case "$a" in
      --max-num-seqs|--max-num-seqs=*) has_max_num_seqs=1; break ;;
    esac
  done
  if [ "$has_max_num_seqs" -eq 0 ]; then
    extra_args+=(--max-num-seqs 64)
  fi
  if [ "$has_adapter" = "1" ]; then
    served_path="$FB_ROOT/merged/$PACK_NAME/$key"
  else
    cache="$HF_HOME/hub/models--${model//\//--}"
    if [ -f "$cache/refs/main" ]; then
      served_path="$cache/snapshots/$(cat "$cache/refs/main")"
    else
      snaps=("$cache"/snapshots/*)
      [ "${#snaps[@]}" -eq 1 ] || { echo "ambiguous snapshot for $model"; failed=1; continue; }
      served_path="${snaps[0]}"
    fi
  fi
  [ -f "$served_path/config.json" ] || { echo "model incomplete: $served_path"; failed=1; continue; }

  PORT=$(pick_free_port)
  URL="http://127.0.0.1:$PORT"
  LOG="$OUT/$key-vllm.log"
  "$FS_VLLM" serve "$served_path" --served-model-name "$model" --host 127.0.0.1 --port "$PORT" \
    --max-model-len "$max_len" --limit-mm-per-prompt '{"image":8}' "${extra_args[@]}" >> "$LOG" 2>&1 &
  server=$!

  t_load=$(date +%s)
  healthy=0
  for _ in $(seq 1 360); do
    kill -0 "$server" 2>/dev/null || { echo "vLLM exited during startup for $key"; tail -50 "$LOG"; break; }
    if curl -sf "$URL/health" >/dev/null; then
      kill -0 "$server" 2>/dev/null && { healthy=1; break; }
    fi
    sleep 5
  done
  load_s=$(( $(date +%s) - t_load ))
  if [ "$healthy" -ne 1 ]; then
    kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; server=""
    "$FS_PY" - "$OUT/$key-metrics.json" "$key" "$model" "$served_path" "$load_s" "$SLURM_JOB_ID" <<'PY'
import json, sys
path, key, model, served, load_s, job_id = sys.argv[1:7]
json.dump({"key": key, "model": model, "served_path": served, "load_s": int(load_s),
           "job_id": job_id, "status": "server_failed"}, open(path, "w"), indent=2)
PY
    failed=1
    sync_out || echo "WARNING: intermediate rsync failed for $key" >&2
    continue
  fi

  local_pack="$FB_ROOT/runpacks/$PACK_NAME/$key"
  rm -rf "$local_pack"
  mkdir -p "$local_pack"
  cp "$PACK_DIR/$key/windows.jsonl" "$PACK_DIR/$key/pack.json" "$local_pack/"
  ln -s "$PACK_DIR/images" "$local_pack/images"

  before=$(count_answers "$key")
  t_run=$(date +%s)
  set +e
  IC_SEG_KEY="$key" PYTHONPATH="$PACK_DIR/segbench" "$FS_PY" "$CS" run \
    --pack "$local_pack" --out "$OUT" --label "$key" --model "$model" \
    --url "$URL" --concurrency "$concurrency" --gpus 1 --warmup
  rc=$?
  set -e
  run_s=$(( $(date +%s) - t_run ))
  after=$(count_answers "$key")

  kill "$server" 2>/dev/null || true
  wait "$server" 2>/dev/null || true
  server=""
  for _ in $(seq 1 60); do
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -n 1 | tr -d ' ' || echo 0)
    [ "${used:-0}" -le 2048 ] && break
    sleep 5
  done

  "$FS_PY" - "$OUT/$key-metrics.json" "$key" "$model" "$served_path" "$load_s" "$run_s" "$rc" "$before" "$after" "$SLURM_JOB_ID" <<'PY'
import json, os, sys
path, key, model, served, load_s, run_s, rc, before, after, job_id = sys.argv[1:11]
gpu = os.popen("nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null").read().strip().splitlines()
json.dump({"key": key, "model": model, "served_path": served, "gpu": gpu[0] if gpu else "unknown",
           "load_s": int(load_s), "run_s": int(run_s), "rc": int(rc),
           "answers_before": int(before), "answers_after": int(after),
           "job_id": job_id, "status": "ok" if int(rc) == 0 else "run_failed"},
          open(path, "w"), indent=2)
PY
  sync_out || echo "WARNING: intermediate rsync failed for $key" >&2
  if [ "$rc" -eq 75 ] && [ "$after" -gt "$before" ]; then
    requeue_needed=1
  elif [ "$rc" -ne 0 ]; then
    failed=1
  fi
done

if [ "$requeue_needed" -eq 1 ]; then
  if [ "${SLURM_RESTART_COUNT:-0}" -lt 4 ]; then
    echo "fallback pack $PACK_NAME made progress and returned 75: requeue (${SLURM_RESTART_COUNT:-0})"
    scontrol requeue "$SLURM_JOB_ID" || { echo 'requeue refused'; exit 75; }
    exit 0
  fi
  echo "fallback pack $PACK_NAME exhausted requeue limit (${SLURM_RESTART_COUNT:-0}); output incomplete" >&2
  exit 75
fi
exit "$failed"
