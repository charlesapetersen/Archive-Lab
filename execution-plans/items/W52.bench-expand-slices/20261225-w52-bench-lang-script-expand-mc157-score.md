# 2026-12-25 — Score completed `mc157` (`indic-ocr-09b`, 6 strata, 137p)

Scored **137 verified replies across 6 strata** offline via `ext_colab_score.py` (all frozen manifest rows, image SHA-256, truth SHA-256, and result SHA-256 verified; real API spend `$0`).

| Pack | Reader | Stratum | OCR replies | Cap | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `mc157` (`bfddcc`) | IndicOCR-0.9B (Colab T4) | `N271` | 30/30 | 1 | **70.36%** (61.74%–77.94%) | **45.28%** (36.01%–53.88%) | 72.76% | Tier 1 |
| `mc157` (`bfddcc`) | IndicOCR-0.9B (Colab T4) | `N274` | 30/30 | 0 | **87.65%** (83.61%–91.09%) | **67.17%** (59.21%–74.40%) | 87.65% | Tier 1 |
| `mc157` (`bfddcc`) | IndicOCR-0.9B (Colab T4) | `N275` | 30/30 | 1 | **91.00%** (83.43%–95.60%) | **81.10%** (73.14%–87.07%) | 94.12% | Tier 1 |
| `mc157` (`bfddcc`) | IndicOCR-0.9B (Colab T4) | `N276` | 19/19 | 0 | **86.36%** (84.59%–87.81%) | **66.39%** (62.53%–69.64%) | 86.36% | Tier 2 |
| `mc157` (`bfddcc`) | IndicOCR-0.9B (Colab T4) | `N277` | 13/13 | 9 | **16.58%** (5.26%–29.63%) | **4.72%** (0.47%–9.53%) | 50.34% | Tier 2 |
| `mc157` (`bfddcc`) | IndicOCR-0.9B (Colab T4) | `N279` | 15/15 | 0 | **92.18%** (90.23%–93.93%) | **75.97%** (70.46%–80.63%) | 92.18% | Tier 2 |

- **Measurement card:** [mc157 (N271, N274–N277, N279)](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc157-indic-ocr-09b-r200-20261224.md) (`input_manifest_sha256: d99625b0bc24b390972d1f28a3ab30ac6a202acb574966be35ab79625bcf475b`; `load 136.2 s`, `wall 399.2 s`, `ok 126`, `cap 11`, `error 0`).
- **Comparison vs. `PaddleOCR-VL-1.6` (`mc153`, `mc158`):** `N274` **87.65%** vs 62.93% (**+24.72 pp**), `N275` **91.00%** vs 67.12% (**+23.88 pp**), `N276` **86.36%** vs 85.63% (**+0.73 pp**), `N277` **16.58%** (9/13 cap, non-cap 50.34%) vs 1.24% (11/13 cap), `N279` **92.18%** vs 91.42% (**+0.76 pp**). `N271` first reader scored (**70.36%** NES).
- **Notes:** `mc157` (`bfddcc`) completed cleanly on warm T4 (`warm-t4-standard-a6420d`) with `rc=0` and 145 new files fetched. Also verified `N293` (`eac6807be`) mirror parity on both `~/Models` and `/Volumes/Archive Test/Models` (25 files each, `12/12 ready` in `ext_colab_batch.py scan`). Real API spend `$0`.
