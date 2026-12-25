# 2026-12-25 — Score completed `mc158` (`paddle-vl16`, 8 strata, 118p) & queue `N287` Qari specialist

Scored **118 verified replies across 8 strata** offline via `ext_colab_score.py` (all frozen manifest rows, image SHA-256, truth SHA-256, and result SHA-256 verified; real API spend `$0`).

| Pack | Reader | Stratum | OCR replies | Cap | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `mc158` (`f72f9f`) | PaddleOCR-VL-1.6 (Colab T4) | `L165` | 14/14 | 0 | **73.30%** (67.61%–78.54%) | **49.51%** (44.05%–55.32%) | 73.30% | Tier 1 |
| `mc158` (`f72f9f`) | PaddleOCR-VL-1.6 (Colab T4) | `L166` | 12/12 | 0 | **63.95%** (58.87%–68.04%) | **22.71%** (17.75%–27.79%) | 63.95% | Tier 1 |
| `mc158` (`f72f9f`) | PaddleOCR-VL-1.6 (Colab T4) | `L167` | 15/15 | 0 | **91.94%** (91.42%–92.43%) | **61.65%** (57.79%–65.33%) | 91.94% | Tier 1 |
| `mc158` (`f72f9f`) | PaddleOCR-VL-1.6 (Colab T4) | `L168` | 15/15 | 0 | **39.05%** (30.31%–50.31%) | **90.90%** (88.62%–92.89%) | 39.05% | Tier 2 |
| `mc158` (`f72f9f`) | PaddleOCR-VL-1.6 (Colab T4) | `L169` | 15/15 | 0 | **88.50%** (87.21%–89.64%) | **46.67%** (41.12%–51.71%) | 88.50% | Tier 1 |
| `mc158` (`f72f9f`) | PaddleOCR-VL-1.6 (Colab T4) | `N279` | 15/15 | 0 | **91.42%** (90.39%–92.33%) | **76.50%** (74.11%–78.96%) | 91.42% | Tier 2 |
| `mc158` (`f72f9f`) | PaddleOCR-VL-1.6 (Colab T4) | `N280` | 12/12 | 0 | **19.17%** (17.95%–20.63%) | **1.38%** (0.41%–2.60%) | 19.17% | Tier 1 |
| `mc158` (`f72f9f`) | PaddleOCR-VL-1.6 (Colab T4) | `N281` | 20/20 | 1 | **65.06%** (56.98%–71.37%) | **39.80%** (33.64%–45.20%) | 68.16% | Tier 1 |

- **Measurement card:** [mc158 (L165–L169, N279–N281)](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc158-paddle-r100-auto-20261224.md) (`input_manifest_sha256: c54ef5b5a47a72fb8e4773d2c582eb242c036ba577fe1a3d958e48d57a7818f0`; `load 80.9 s`, `wall 218.3 s`, `ok 117`, `cap 1`, `error 0`).
- **Specialist queued:** built and submitted `n287-qari-r200-20261225c` (`a6d93e`, `p3 r200`, `T4 --high-mem` fallback `L4`, `qari-ocr-v03-2b` on `N287` 5p Pashto Arab; `manifest_sha256: 1d0922f650d81545a46ca6834044dfde8e52da776b44985a034c9caf9a5279fb`). Confirmed `N286`, `N287`, `N288`, `N289` all `ready` in `ext_colab_batch.py scan`.
- **Site rebuild:** published `3f7be7d54` via `ArchiveOCRBench/rebuild_generated.py` (refreshing generated outputs after `fa6549155` / `a3970255d`); `ArchiveOCRBench/build.py --check` reported `up to date`.
- **Notes:** `mc158` (`f72f9f`) completed cleanly with `rc=0` and 126 files fetched. Real API spend `$0`.
