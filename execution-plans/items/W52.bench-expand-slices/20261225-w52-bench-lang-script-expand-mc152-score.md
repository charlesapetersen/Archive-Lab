# 2026-12-25 — Score completed `mc152` (`paddle-vl16`, 5 strata, 113p)

Scored **113 verified replies across 5 strata** offline via `ext_colab_score.py` (all frozen manifest rows, image SHA-256, truth SHA-256, and result SHA-256 verified; real API spend `$0`).

| Pack | Reader | Stratum | OCR replies | Cap | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `mc152` (`e35a19`) | PaddleOCR-VL-1.6 (Colab T4) | `N237` | 30/30 | 1 | **24.11%** (22.17%–25.50%) | **0.00%** (0.00%–0.00%) | 24.85% | Tier 1 |
| `mc152` (`e35a19`) | PaddleOCR-VL-1.6 (Colab T4) | `N240` | 19/19 | 0 | **28.33%** (21.58%–35.38%) | **42.59%** (36.74%–48.56%) | 28.33% | Tier 2 |
| `mc152` (`e35a19`) | PaddleOCR-VL-1.6 (Colab T4) | `N241` | 30/30 | 25 | **2.26%** (1.11%–3.66%) | **0.15%** (0.05%–0.27%) | 9.22% | Tier 1 |
| `mc152` (`e35a19`) | PaddleOCR-VL-1.6 (Colab T4) | `N242` | 20/20 | 9 | **49.01%** (39.07%–59.31%) | **26.82%** (18.86%–35.12%) | 65.92% | Tier 2 |
| `mc152` (`e35a19`) | PaddleOCR-VL-1.6 (Colab T4) | `N243` | 14/14 | 0 | **98.10%** (97.70%–98.46%) | **94.87%** (93.09%–96.56%) | 98.10% | Tier 1 |

- **Measurement card:** [mc152 (N237, N240–N243)](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc152-paddle-r100-requeue-20261224b.md) (`input_manifest_sha256: ddee48e20e5fab177f7b71074838faa875d608163e2f6311ad28276de0aaee6a`; `load 81.8 s`, `wall 1117.1 s`, `ok 78`, `cap 35`, `error 0`).
- **Live Colab queue at checkpoint:** `3 running` (`326a8b` L4 `b205d-urdu-n10`, `bfddcc` T4:standard `mc157-indic-ocr-09b`, `a6d93e` retrying T4 `--high-mem` for `n287-qari`), `4 queued` (`r200`). `autoqueue` left to upkeep per 2026-12-23 rule.
- **Notes:** `mc152` (`e35a19`) completed cleanly on warm T4 (`warm-t4-standard-a6420d`) with `rc=0` and 121 files fetched. Real API spend `$0`.
