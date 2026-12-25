#!/bin/bash
# W52.bench-index-eval-sherlock-wave1: open-weight VLM evaluation keyed by (image_sha256, prompt_sha256).
#   bash <pack>/support/sherlock/index-eval/submit.sh <pack> [--dry-run]
# Owner-started Sherlock sessions only; --dry-run (the engine's only mode) checks the pack and prints sbatch lines.
set -euo pipefail
PACK="${1:?PACK required}"; DRY="${2:-}"
[ -z "$DRY" ] || [ "$DRY" = --dry-run ] || { echo 'expected --dry-run'; exit 2; }
if [ "${ARCHIVE_UNATTENDED:-0}" = 1 ] && [ "$DRY" != --dry-run ]; then
  echo 'Sherlock needs an owner-attended session; engine sessions may only dry-run'; exit 2
fi
PACK="$(cd "$PACK" && pwd)"; NAME="$(basename "$PACK")"; SH_DIR="$PACK/support/sherlock"
for f in sh.env bin/py index-eval/job.sh index-eval/index_eval.py; do
  [ -s "$SH_DIR/$f" ] || { echo "pack is missing support/sherlock/$f"; exit 2; }
done
[ -s "$PACK/eval_manifest.json" ] || { echo 'pack is missing eval_manifest.json'; exit 2; }
if [ "$DRY" = --dry-run ]; then
  python3 "$SH_DIR/index-eval/index_eval.py" check "$PACK"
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
J="$SH_DIR/index-eval/job.sh"
EVAL_GROUPS=()
for g in l40s-1x h100-1x h100-4x; do
  grep -q "\"group\": \"$g\"" "$PACK/eval_manifest.json" && EVAL_GROUPS+=("$g")
done
[ "${#EVAL_GROUPS[@]}" -gt 0 ] || { echo 'no candidate groups in eval_manifest.json'; exit 2; }

dep=()
if [ "${SKIP_PREPARE:-0}" != 1 ]; then
  setup=$(run sbatch --parsable --partition=normal --cpus-per-task=4 --mem=32G --time=02:00:00 --job-name=idx-ev-prep \
    --output="$ROOT/logs/prepare-%j.out" "$J" "$PACK" prepare "${EVAL_GROUPS[@]}")
  record prepare "$setup"
  dep=(--dependency="afterok:$setup")
fi

for g in "${EVAL_GROUPS[@]}"; do
  case "$g" in
    l40s-1x)
      id=$(run sbatch --parsable --partition=gpu -G 1 -C GPU_MEM:48GB --cpus-per-task=8 --mem=64G --time=10:00:00 \
        ${dep[@]+"${dep[@]}"} --job-name=idx-ev-l40s --output="$ROOT/logs/l40s-1x-%j.out" "$J" "$PACK" run l40s-1x)
      ;;
    h100-1x)
      id=$(run sbatch --parsable --partition=gpu -G 1 -C GPU_MEM:80GB --cpus-per-task=8 --mem=64G --time=08:00:00 \
        ${dep[@]+"${dep[@]}"} --job-name=idx-ev-h100-1 --output="$ROOT/logs/h100-1x-%j.out" "$J" "$PACK" run h100-1x)
      ;;
    h100-4x)
      id=$(run sbatch --parsable --partition=gpu -N 1 -G 4 -C GPU_MEM:80GB --cpus-per-task=16 --mem=220G --time=06:00:00 \
        ${dep[@]+"${dep[@]}"} --job-name=idx-ev-h100-4 --output="$ROOT/logs/h100-4x-%j.out" "$J" "$PACK" run h100-4x)
      ;;
  esac
  record "$g" "$id"
done
echo "submitted; results: \$GROUP_HOME/\$USER/archive-suite/sherlock-results/$NAME"
