#!/bin/bash
#SBATCH --job-name=w52-g4fb-results
#SBATCH --partition=normal
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=01:00:00
# W52.colab-sherlock-g4-a100-fallback: archive finished G4/A100 fallback outputs after both fallback GPU jobs finish.
#   sbatch ... g4-fallback-results-job.sh ROOT SH_DIR
set -euo pipefail
ROOT="$1"; SH_DIR="$2"
: "${SLURM_JOB_ID:?must run as a Slurm job}"
source "$SH_DIR/sh.env"
saved="$GROUP_HOME/$USER/archive-suite/sherlock-results/$(basename "$ROOT")"
mkdir -p "$saved"
if [ ! -d "$ROOT/out-g4-fallback" ]; then
  echo "no out-g4-fallback directory to archive"
  exit 1
fi
tar -cf "$saved/out-g4-fallback.tar.partial" -C "$ROOT" out-g4-fallback
mv "$saved/out-g4-fallback.tar.partial" "$saved/out-g4-fallback.tar"
(cd "$saved" && sha256sum out-g4-fallback.tar > out-g4-fallback.tar.sha256)
echo "out-g4-fallback: $(find "$ROOT/out-g4-fallback" -name 'answers.jsonl' | wc -l) answer files"
