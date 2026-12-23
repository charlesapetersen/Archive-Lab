#!/bin/bash
# W52.bench-index-vllm-shakeout: one job inside the vLLM image.
#   sbatch ... job.sh PACK prepare                     (CPU: download HF snapshots; needs network)
#   sbatch ... job.sh PACK run l40s-1x|h100-1x|h100-4x (GPU, offline)
set -euo pipefail
PACK="$1"; MODE="$2"; source "$PACK/support/sherlock/sh.env"
NAME="$(basename "$PACK")"; ROOT="$FS_ROOT/$NAME"; RES="$GROUP_HOME/$USER/archive-suite/sherlock-results/$NAME"
S="$PACK/support/sherlock/index-shakeout/shakeout.py"
mkdir -p "$ROOT" "$RES" "$HF_HOME" "$SH_SHIM"
if [ "$MODE" = prepare ]; then
  apptainer -s exec --bind "$SCRATCH,$GROUP_HOME" --env HF_HOME="$HF_HOME" --env PYTHONPATH="$SH_SHIM" \
    "$SH_IMG" python3 "$S" prepare "$PACK" "$ROOT" l40s-1x h100-1x h100-4x
else
  apptainer -s exec --nv --bind "$SCRATCH,$GROUP_HOME" --env HF_HOME="$HF_HOME" --env HF_HUB_OFFLINE=1 \
    --env TOKENIZERS_PARALLELISM=false --env PYTHONPATH="$SH_SHIM" \
    "$SH_IMG" python3 "$S" run "$PACK" "$ROOT" "$RES" "$3"
fi
