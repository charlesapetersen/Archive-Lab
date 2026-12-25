# 2026-12-25 — Score completed `mc153` (`paddle-vl16`, 8 strata, 155p)

Scored **155 verified replies across 8 strata** offline via `ext_colab_score.py` (all frozen manifest rows, image SHA-256, truth SHA-256, and result SHA-256 verified; real API spend `$0`).

| Pack | Reader | Stratum | OCR replies | Cap | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `mc153` (`1ceb90`) | PaddleOCR-VL-1.6 (Colab T4) | `L164` | 16/16 | 0 | **65.94%** (51.53%–79.79%) | **94.29%** (91.43%–96.60%) | 65.94% | Tier 2 |
| `mc153` (`1ceb90`) | PaddleOCR-VL-1.6 (Colab T4) | `N272` | 14/14 | 0 | **60.96%** (59.36%–62.40%) | **23.14%** (21.62%–24.76%) | 60.96% | Tier 1 |
| `mc153` (`1ceb90`) | PaddleOCR-VL-1.6 (Colab T4) | `N273` | 18/18 | 13 | **7.55%** (3.90%–11.69%) | **0.00%** (0.00%–0.00%) | 20.85% | Tier 1 |
| `mc153` (`1ceb90`) | PaddleOCR-VL-1.6 (Colab T4) | `N274` | 30/30 | 2 | **62.93%** (52.82%–71.97%) | **30.60%** (23.17%–37.84%) | 67.36% | Tier 1 |
| `mc153` (`1ceb90`) | PaddleOCR-VL-1.6 (Colab T4) | `N275` | 30/30 | 4 | **67.12%** (55.17%–77.73%) | **45.58%** (35.48%–54.84%) | 77.25% | Tier 1 |
| `mc153` (`1ceb90`) | PaddleOCR-VL-1.6 (Colab T4) | `N276` | 19/19 | 0 | **85.63%** (84.55%–86.62%) | **66.82%** (64.43%–69.00%) | 85.63% | Tier 2 |
| `mc153` (`1ceb90`) | PaddleOCR-VL-1.6 (Colab T4) | `N277` | 13/13 | 11 | **1.24%** (0.76%–1.75%) | **0.00%** (0.00%–0.00%) | 0.46% | Tier 2 |
| `mc153` (`1ceb90`) | PaddleOCR-VL-1.6 (Colab T4) | `N278` | 15/15 | 15 | **0.19%** (0.05%–0.35%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |

- **Measurement card:** [mc153 (L164, N272–N278)](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc153-paddle-r100-auto-20261224.md) (`input_manifest_sha256: 97032ba6308136dbcce113ba66a9e4145c362bde07558d76c6d2c784934c7903`; `load 81.9 s`, `wall 1359.3 s`, `ok 110`, `cap 45`, `error 0`).
- **Live Colab status:** `1 running` (`f72f9f` `mc158` `r100`), `6 queued` (`e35a19` `r100` requeue; `326a8b`, `330f96`, `5f4b41`, `c1d1d0`, `bfddcc` `r200`). `consolidate` has no eligible merges; `autoqueue` dry-run waits on `r100` (`N286,N258,N283,L170,L172,L173,L174`, `85p`, `123.4 MB`), `r300` (`N284,N285,L171,N271,N282`, `85p`, `21.3 MB`), and `r400` (`L149`, `40p`, `40.8 MB`).
- **Notes:** `1ceb90` completed all 155 pages and wrote `rc=0` (cleanup step logged a transient `Connection was lost.` after the final snapshot saved all 163 files). Real API spend `$0`.
