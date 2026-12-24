#!/bin/bash
# W52.sherlock-weekly-vllm-batch: the week's queued vLLM packs in up to three jobs: a CPU prepare job, then one GPU job for
# the LightOnOCR-3 packs (at most 12 h) and one for the OvisOCR3 and bandit-ocr packs (at most 8 h). Both skip completed packs
# and resume page by page, so a timed-out job is finished by submitting again (move jobs.tsv aside first).
#   bash <pack>/support/sherlock/weekly-vllm/submit.sh <pack> [--dry-run]
# Owner-started Sherlock sessions only; --dry-run (the engine's only mode) checks the pack and prints the sbatch lines.
set -euo pipefail
PACK="${1:?PACK required}"; DRY="${2:-}"
[ -z "$DRY" ] || [ "$DRY" = --dry-run ] || { echo 'expected --dry-run'; exit 2; }
if [ "${ARCHIVE_UNATTENDED:-0}" = 1 ] && [ "$DRY" != --dry-run ]; then
  echo 'Sherlock needs an owner-attended session; engine sessions may only dry-run'; exit 2
fi
PACK="$(cd "$PACK" && pwd)"; NAME="$(basename "$PACK")"; SH_DIR="$PACK/support/sherlock"
for f in sh.env bin/py weekly-vllm/job.sh weekly-vllm/weekly_vllm.py weekly-vllm/run_pack_remote.py; do
  [ -s "$SH_DIR/$f" ] || { echo "pack is missing support/sherlock/$f"; exit 2; }
done
[ -s "$PACK/bundle.json" ] || { echo 'pack is missing bundle.json'; exit 2; }
if [ "$DRY" = --dry-run ]; then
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
J="$SH_DIR/weekly-vllm/job.sh"
setup=$(run sbatch --parsable --partition=normal --cpus-per-task=4 --mem=32G --time=02:00:00 --job-name=weekly-prepare \
  --output="$ROOT/logs/prepare-%j.out" "$J" "$PACK" prepare)
record prepare "$setup"
# One card type (L40S, 48 GB), so a resumed run has the same engine settings as the run it resumes.
for group in lighton:12 ovis:08; do
  hours="${group#*:}"; group="${group%:*}"
  # A group with no pack in this bundle gets no job: it would hold a GPU to do nothing.
  grep -q "\"group\": \"$group\"" "$PACK/bundle.json" || continue
  id=$(run sbatch --parsable --partition=gpu -G 1 -C GPU_MEM:48GB --cpus-per-task=8 --mem=64G --time="$hours:00:00" \
    --dependency="afterok:$setup" --job-name="weekly-$group" --output="$ROOT/logs/$group-%j.out" "$J" "$PACK" run "$group")
  record "$group" "$id"
done
echo "submitted; results: \$GROUP_HOME/\$USER/archive-suite/sherlock-results/$NAME"
