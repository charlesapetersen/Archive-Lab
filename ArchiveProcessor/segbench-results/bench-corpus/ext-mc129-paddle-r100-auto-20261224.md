# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc129-paddle-r100-auto-20261224` (L140, L143, L144, L145, N174, N176, N182)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc129-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L140 | 36 | 36/36 | 1 | 0 | **33.56%** (29.35%–38.58%) | **40.67%** (37.56%–43.25%) | 34.39% | Tier 1 |
| L143 | 15 | 15/15 | 0 | 0 | **97.04%** (96.23%–97.61%) | **97.30%** (96.66%–97.93%) | 97.04% | Tier 2 |
| L144 | 36 | 36/36 | 0 | 0 | **92.29%** (86.88%–96.46%) | **90.47%** (89.04%–91.89%) | 92.29% | Tier 1 |
| L145 | 16 | 16/16 | 0 | 0 | **89.60%** (81.96%–95.55%) | **95.94%** (94.88%–96.96%) | 89.60% | Tier 2 |
| N174 | 30 | 30/30 | 1 | 0 | **60.18%** (55.65%–63.37%) | **51.35%** (47.36%–54.59%) | 62.04% | Tier 2 |
| N176 | 11 | 11/11 | 1 | 0 | **37.38%** (28.95%–43.63%) | **2.79%** (1.85%–3.80%) | 40.92% | Tier 1 |
| N182 | 17 | 17/17 | 0 | 0 | **8.25%** (7.63%–8.89%) | **0.00%** (0.00%–0.00%) | 8.25% | Tier 1 |

## Measurement card

- **Truth and selection:** 161 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 287aba9af2ba92ab02f7d6f9c53924c98a3dee562761e828f85488d26aba0fac`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `78.8` s, wall `418.6` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L143, L145, N174 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L140, L144, N176, N182 (`external-human-verified`).
