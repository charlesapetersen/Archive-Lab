#!/bin/bash
# Rerun named packs of a weekly bundle whose cause of failure is known: a CPU prepare job (failed records moved to
# failed/, processor patches applied), then one L40S job. `no-gate` reads every page whatever the pilot pages do.
#   bash <pack>/support/sherlock/weekly-vllm/rerun.sh <pack> [--dry-run] PACK[:no-gate]...
# Owner-started Sherlock sessions only.
set -euo pipefail
PACK="${1:?PACK required}"; shift; DRY=
if [ "${1:-}" = --dry-run ]; then DRY=1; shift; fi
[ $# -gt 0 ] || { echo 'name at least one pack'; exit 2; }
if [ "${ARCHIVE_UNATTENDED:-0}" = 1 ] && [ -z "$DRY" ]; then
  echo 'Sherlock needs an owner-attended session; engine sessions may only dry-run'; exit 2
fi
PACK="$(cd "$PACK" && pwd)"; NAME="$(basename "$PACK")"; SH_DIR="$PACK/support/sherlock"
for spec in "$@"; do [ -s "$PACK/packs/${spec%%:*}/candidates.json" ] || { echo "no pack ${spec%%:*}"; exit 2; }; done
run() { if [ -n "$DRY" ]; then printf '%q ' "$@" >&2; printf '\n' >&2; echo 0; else "$@"; fi; }
if [ -n "$DRY" ]; then ROOT="/scratch/users/cp1/fs-ocr/$NAME"; else source "$SH_DIR/sh.env"; ROOT="$FS_ROOT/$NAME"; mkdir -p "$ROOT/logs"; fi
J="$SH_DIR/weekly-vllm/job.sh"
setup=$(run sbatch --parsable --partition=normal --cpus-per-task=4 --mem=32G --time=01:00:00 --job-name=weekly-rerun-prep \
  --output="$ROOT/logs/rerun-prepare-%j.out" "$J" "$PACK" rerun-prepare "$@")
[ -n "$DRY" ] || printf 'rerun-prepare\t%s\n' "$setup" >> "$ROOT/jobs.tsv"
id=$(run sbatch --parsable --partition=gpu -G 1 -C GPU_MEM:48GB --cpus-per-task=8 --mem=64G --time=04:00:00 \
  --dependency="afterok:$setup" --job-name=weekly-rerun --output="$ROOT/logs/rerun-%j.out" "$J" "$PACK" rerun "$@")
[ -n "$DRY" ] || printf 'rerun\t%s\n' "$id" >> "$ROOT/jobs.tsv"
echo "submitted rerun: prepare $setup, gpu $id"
