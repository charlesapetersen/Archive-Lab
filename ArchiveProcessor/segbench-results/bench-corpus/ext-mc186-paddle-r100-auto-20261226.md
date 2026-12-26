# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc186-paddle-r100-auto-20261226` (N296, N340, N347, N351, N359, N370, N391, N399)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc186-paddle-r100-auto-20261226.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N296 | 12 | 12/12 | 0 | 0 | **95.81%** (95.30%–96.37%) | **92.34%** (91.34%–93.43%) | 95.81% | Tier 2 |
| N340 | 12 | 12/12 | 5 | 0 | **46.42%** (24.05%–68.69%) | **54.59%** (31.33%–77.93%) | 77.08% | Tier 2 |
| N347 | 12 | 12/12 | 6 | 0 | **39.13%** (21.21%–57.94%) | **37.46%** (20.67%–54.59%) | 69.13% | Tier 2 |
| N351 | 12 | 12/12 | 2 | 0 | **48.25%** (33.17%–62.50%) | **46.33%** (34.63%–56.78%) | 57.15% | Tier 2 |
| N359 | 12 | 12/12 | 7 | 0 | **8.76%** (4.97%–12.86%) | **0.00%** (0.00%–0.00%) | 16.90% | Tier 2 |
| N370 | 13 | 13/13 | 10 | 0 | **6.62%** (2.65%–11.53%) | **0.00%** (0.00%–0.00%) | 20.38% | Tier 2 |
| N391 | 12 | 12/12 | 2 | 0 | **37.57%** (25.76%–49.00%) | **30.13%** (20.23%–39.33%) | 44.89% | Tier 2 |
| N399 | 12 | 12/12 | 0 | 0 | **83.16%** (69.37%–94.51%) | **89.20%** (84.32%–92.91%) | 83.16% | Tier 1 |

## Measurement card

- **Truth and selection:** 97 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 6ca299c271c7cad388956a0d03fb0b3d3c93b505a3143dfbe16cc4ae01a79617`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `159.8` s, wall `971.8` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N296, N340, N347, N351, N359, N370, N391 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N399 (`external-human-verified`).
