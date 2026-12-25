# W52.bench-lang-script-expand — Score `ext-lo-73strata-20261224` (Sherlock `LightOnOCR-3-4B`, 73 strata / 1,520 pages)

- **Source run:** Sherlock L40S job `56953962` (`lightonai/LightOnOCR-3-4B`, rev `b71010f095dc3735de7ee6b9969bff8f8f50b39a`, `vLLM 0.31.0+cu129`, `torch 2.13.0+cu129`, `transformers 5.17.0`, `load_s=168.6`, `wall_s=4610.6`, `$0` real API spend).
- **Result counts:** 1,520/1,520 terminal replies (`ok=1297`, `cap=223`, `error=0`). All 1,520 manifest rows, image SHA-256, truth SHA-256, and result SHA-256 hashes verified offline via `ext_colab_score.py` against a temporary subset of `manifest-ext-v1.jsonl` (0 missing).
- **Impact:** `ext_colab_batch.py plan` `3+` local-reader strata jumped **218 → 277 (+59)** (`2-local` 167 → 109, `1-local` 34 → 33); `L149` cleared `0-local` (96.45% NES / 79.36% WF1, 40/40, 0 cap).
- **Highlights:** `N150` 99.41% NES, `L129` 98.98%, `N197` 98.62%, `L132` 98.38%, `L99` 97.98%, `L143` 96.85%, `L125` 96.80%, `N185` 96.71%, `N190` 96.65%, `L149` 96.45%, `N205` 96.34%.
- **Validation:** `ArchiveOCRBench/build.py --validate` passed for 440 strata.
- **Files:** `ArchiveProcessor/segbench-results/bench-corpus/ext-lo-73strata-20261224-sherlock.json` and `.md`.
- **Queue note:** `dc2573` (`mc146` QARI) is still running (`99/165`, `L155` at `20/40`). `551eb9` (`mc151` Paddle) is retrying T4 allocation (attempt 22). Dropped `mc143` remainder is already requeued as `e35a19`.
