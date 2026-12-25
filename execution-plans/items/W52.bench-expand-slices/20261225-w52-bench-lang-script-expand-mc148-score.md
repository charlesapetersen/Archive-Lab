# 2026-12-25 — Score completed `mc148` (`paddle-vl16`, 8 strata, 163p)

Scored **163 verified replies across 8 strata** offline via `ext_colab_score.py` (all frozen manifest rows, image SHA-256, truth SHA-256, and result SHA-256 verified; real API spend `$0`).

| Pack | Reader | Stratum | OCR replies | Cap | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `mc148` (`8415ec`) | PaddleOCR-VL-1.6 (Colab T4) | `L159` | 12/12 | 0 | **54.76%** (48.75%–60.55%) | **71.52%** (68.25%–75.00%) | 54.76% | Tier 2 |
| `mc148` (`8415ec`) | PaddleOCR-VL-1.6 (Colab T4) | `L160` | 13/13 | 0 | **95.43%** (94.95%–95.89%) | **86.02%** (84.87%–87.24%) | 95.43% | Tier 1 |
| `mc148` (`8415ec`) | PaddleOCR-VL-1.6 (Colab T4) | `L161` | 30/30 | 0 | **96.04%** (95.66%–96.33%) | **87.28%** (86.43%–88.06%) | 96.04% | Tier 1 |
| `mc148` (`8415ec`) | PaddleOCR-VL-1.6 (Colab T4) | `L162` | 15/15 | 0 | **92.32%** (90.92%–93.35%) | **69.70%** (67.79%–71.61%) | 92.32% | Tier 1 |
| `mc148` (`8415ec`) | PaddleOCR-VL-1.6 (Colab T4) | `L163` | 20/20 | 0 | **93.48%** (92.93%–93.99%) | **75.88%** (74.27%–77.43%) | 93.48% | Tier 1 |
| `mc148` (`8415ec`) | PaddleOCR-VL-1.6 (Colab T4) | `N260` | 30/30 | 28 | **2.25%** (1.16%–3.68%) | **0.12%** (0.00%–0.26%) | 14.67% | Tier 1 |
| `mc148` (`8415ec`) | PaddleOCR-VL-1.6 (Colab T4) | `N262` | 13/13 | 0 | **96.69%** (96.11%–97.17%) | **92.41%** (91.28%–93.48%) | 96.69% | Tier 2 |
| `mc148` (`8415ec`) | PaddleOCR-VL-1.6 (Colab T4) | `N263` | 30/30 | 0 | **95.96%** (94.57%–97.04%) | **81.94%** (79.04%–84.84%) | 95.96% | Tier 2 |

- **Measurement card:** [mc148 (L159–L163, N260, N262, N263)](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc148-paddle-r100-auto-20261224.md) (`input_manifest_sha256: cade437b1d8f918fbbc1d36e9f1e879b7a386249dd06f25d7d1f9bdfe30489b0`; `load 87.8 s`, `wall 954.0 s`, `ok 135`, `cap 28`, `error 0`).
- **Live Colab status:** `2 running` (`e35a19` `mc143` remainder retrying L4 allocation, `1ceb90` `mc153` uploading), `6 queued` (`f72f9f` `r100`; `326a8b`, `330f96`, `5f4b41`, `c1d1d0`, `bfddcc` `r200`). `consolidate` has no eligible merges; `autoqueue` dry-run has `not_ready: []` and waits on `r100` (`N258,N283,L170,L172,L173`, 70p, 64.0 MB), `r300` (`N284,N285,L171,N271,N282`, 85p, 21.3 MB), and `r400` (`L149`, 40p, 40.8 MB).
- **Validation:** `ArchiveOCRBench/build.py --validate` passed (**450** strata); `test_gt_integrity.py` and `test_ext_colab_batch_plan.py` passed (`34/34 OK`). Real API spend `$0`.
