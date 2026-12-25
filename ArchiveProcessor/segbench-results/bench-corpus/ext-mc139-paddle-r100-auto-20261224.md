# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc139-paddle-r100-auto-20261224` (L152, L154, L155, N210, N215, N219, N231, N233)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc139-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L152 | 16 | 16/16 | 1 | 0 | **30.67%** (26.23%–34.09%) | **88.63%** (76.08%–96.30%) | 32.50% | Tier 2 |
| L154 | 23 | 23/23 | 0 | 0 | **95.93%** (94.01%–97.17%) | **85.00%** (82.61%–86.95%) | 95.93% | Tier 2 |
| L155 | 40 | 40/40 | 7 | 0 | **17.23%** (14.69%–19.59%) | **0.00%** (0.00%–0.01%) | 20.47% | Tier 1 |
| N210 | 20 | 20/20 | 1 | 0 | **40.44%** (33.66%–46.39%) | **14.45%** (11.22%–17.47%) | 42.35% | Tier 1 |
| N215 | 15 | 14/15 | 0 | 0 | **1.72%** (0.00%–3.70%) | **0.00%** (0.00%–0.00%) | 1.72% | Tier 1 |
| N219 | 15 | 15/15 | 4 | 0 | **35.79%** (25.01%–46.04%) | **12.62%** (8.64%–16.52%) | 46.91% | Tier 2 |
| N231 | 27 | 27/27 | 0 | 0 | **94.18%** (93.56%–94.81%) | **78.47%** (76.49%–80.55%) | 94.18% | Tier 1 |
| N233 | 20 | 20/20 | 0 | 0 | **72.06%** (66.86%–77.07%) | **44.35%** (37.72%–51.04%) | 72.06% | Tier 1 |

## Measurement card

- **Truth and selection:** 176 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 744573e996db0091cbb87d4c707869582c9b304e82553e25856aba834103f872`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `82.8` s, wall `699.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L152, L154, N219 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L155, N210, N215, N231, N233 (`external-human-verified`).
