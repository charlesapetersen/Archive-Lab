#!/bin/bash
# W52.sherlock-weekly-vllm-batch: one job inside the vLLM image.
#   sbatch ... job.sh PACK prepare            (CPU: pinned snapshots and checks; needs the network)
#   sbatch ... job.sh PACK run lighton|ovis   (GPU, offline)
set -euo pipefail
PACK="$1"; MODE="$2"; source "$PACK/support/sherlock/sh.env"
NAME="$(basename "$PACK")"; ROOT="$FS_ROOT/$NAME"; RES="$GROUP_HOME/$USER/archive-suite/sherlock-results/$NAME"
W="$PACK/support/sherlock/weekly-vllm/weekly_vllm.py"
mkdir -p "$ROOT" "$RES" "$HF_HOME" "$SH_SHIM"
if [ "$MODE" = prepare ]; then
  apptainer -s exec --bind "$SCRATCH,$GROUP_HOME" --env HF_HOME="$HF_HOME" --env PYTHONPATH="$SH_SHIM" \
    "$SH_IMG" python3 "$W" prepare "$PACK" "$ROOT" lighton ovis
else
  apptainer -s exec --nv --bind "$SCRATCH,$GROUP_HOME" --env HF_HOME="$HF_HOME" --env HF_HUB_OFFLINE=1 \
    --env TOKENIZERS_PARALLELISM=false --env PYTHONPATH="$SH_SHIM" \
    "$SH_IMG" python3 "$W" run "$PACK" "$ROOT" "$RES" "$3"
fi
