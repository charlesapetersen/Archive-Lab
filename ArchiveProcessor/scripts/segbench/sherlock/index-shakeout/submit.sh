#!/bin/bash
# W52.bench-index-vllm-shakeout: fast config-shakeout of untested ECI-linked open-weight VLMs in $SH_IMG.
# Submits 1 CPU prepare job + 3 GPU jobs (1x L40S, 1x H100, 4x H100; 8.25 GPU-h ceiling total).
#   bash <pack>/support/sherlock/index-shakeout/submit.sh <pack> [--dry-run]
# Owner-started Sherlock sessions only; --dry-run (the engine's only mode) checks the pack and prints sbatch lines.
# SKIP_PREPARE=1 submits the three GPU jobs alone, when the snapshots are already in $HF_HOME.
set -euo pipefail
PACK="${1:?PACK required}"; DRY="${2:-}"
[ -z "$DRY" ] || [ "$DRY" = --dry-run ] || { echo 'expected --dry-run'; exit 2; }
if [ "${ARCHIVE_UNATTENDED:-0}" = 1 ] && [ "$DRY" != --dry-run ]; then
  echo 'Sherlock needs an owner-attended session; engine sessions may only dry-run'; exit 2
fi
PACK="$(cd "$PACK" && pwd)"; NAME="$(basename "$PACK")"; SH_DIR="$PACK/support/sherlock"
for f in sh.env bin/py index-shakeout/job.sh index-shakeout/shakeout.py; do
  [ -s "$SH_DIR/$f" ] || { echo "pack is missing support/sherlock/$f"; exit 2; }
done
[ -s "$PACK/shakeout.json" ] || { echo 'pack is missing shakeout.json'; exit 2; }
if [ "$DRY" = --dry-run ]; then
  # On the Mac only: Sherlock's own python3 is 3.6 and cannot parse shakeout.py. There the prepare job and each GPU
  # job make the same check inside the image.
  python3 "$SH_DIR/index-shakeout/shakeout.py" check "$PACK"
  ROOT="/scratch/users/cp1/fs-ocr/$NAME"
else
  source "$SH_DIR/sh.env"
  ROOT="$FS_ROOT/$NAME"
  mkdir -p "$ROOT/logs"
  (set -o noclobber; : > "$ROOT/jobs.tsv") || { echo 'jobs.tsv exists: inspect existing submissions'; exit 2; }
fi
run() { if [ "$DRY" = --dry-run ]; then printf '%q ' "$@" >&2; printf '\n' >&2; echo 0; else "$@"; fi; }
record() {
  [[ "$2" =~ ^[0-9]+$ ]] || { echo 'invalid job id'; exit 2; }
  if [ "$DRY" = --dry-run ]; then printf '%s\t%s\n' "$1" "$2" >&2; else printf '%s\t%s\n' "$1" "$2" >> "$ROOT/jobs.tsv"; fi
}
J="$SH_DIR/index-shakeout/job.sh"
dep=()
if [ "${SKIP_PREPARE:-0}" != 1 ]; then
  setup=$(run sbatch --parsable --partition=normal --cpus-per-task=4 --mem=32G --time=02:00:00 --job-name=idx-shake-prep \
    --output="$ROOT/logs/prepare-%j.out" "$J" "$PACK" prepare)
  record prepare "$setup"
  dep=(--dependency="afterok:$setup")
fi

l40s=$(run sbatch --parsable --partition=gpu -G 1 -C GPU_MEM:48GB --cpus-per-task=8 --mem=64G --time=00:45:00 \
  ${dep[@]+"${dep[@]}"} --job-name=idx-shake-l40s --output="$ROOT/logs/l40s-1x-%j.out" "$J" "$PACK" run l40s-1x)
record l40s-1x "$l40s"

h100_1=$(run sbatch --parsable --partition=gpu -G 1 -C GPU_MEM:80GB --cpus-per-task=8 --mem=64G --time=01:30:00 \
  ${dep[@]+"${dep[@]}"} --job-name=idx-shake-h100-1 --output="$ROOT/logs/h100-1x-%j.out" "$J" "$PACK" run h100-1x)
record h100-1x "$h100_1"

h100_4=$(run sbatch --parsable --partition=gpu -N 1 -G 4 -C GPU_MEM:80GB --cpus-per-task=16 --mem=220G --time=01:30:00 \
  ${dep[@]+"${dep[@]}"} --job-name=idx-shake-h100-4 --output="$ROOT/logs/h100-4x-%j.out" "$J" "$PACK" run h100-4x)
record h100-4x "$h100_4"

echo "submitted; results: \$GROUP_HOME/\$USER/archive-suite/sherlock-results/$NAME"
