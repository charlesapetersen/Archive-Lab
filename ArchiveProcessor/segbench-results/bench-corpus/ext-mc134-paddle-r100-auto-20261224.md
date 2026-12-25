# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc134-paddle-r100-auto-20261224` (N218, N220, N221, N222, N223, N224, N225, N227)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc134-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N218 | 25 | 25/25 | 10 | 0 | **32.88%** (22.77%–43.75%) | **1.18%** (0.10%–2.83%) | 51.23% | Tier 1 |
| N220 | 12 | 12/12 | 5 | 0 | **9.26%** (5.42%–13.09%) | **0.22%** (0.03%–0.46%) | 14.78% | Tier 1 |
| N221 | 25 | 25/25 | 3 | 0 | **12.53%** (10.68%–14.06%) | **0.00%** (0.00%–0.00%) | 14.09% | Tier 1 |
| N222 | 30 | 30/30 | 8 | 0 | **26.86%** (21.39%–31.97%) | **24.76%** (19.40%–29.75%) | 35.37% | Tier 2 |
| N223 | 12 | 12/12 | 0 | 0 | **92.46%** (91.62%–93.27%) | **71.24%** (68.83%–73.45%) | 92.46% | Tier 2 |
| N224 | 16 | 16/16 | 6 | 0 | **51.62%** (35.62%–66.85%) | **32.31%** (20.77%–43.28%) | 76.28% | Tier 1 |
| N225 | 30 | 30/30 | 0 | 0 | **45.81%** (36.15%–55.04%) | **64.13%** (62.72%–65.54%) | 45.81% | Tier 2 |
| N227 | 10 | 10/10 | 2 | 0 | **47.57%** (32.78%–59.37%) | **17.24%** (11.07%–22.94%) | 57.84% | Tier 1 |

## Measurement card

- **Truth and selection:** 160 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 997a4e4c0feafa42875d60413012a67a12f2a8419e715942d5e5a17f6fcd2934`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `154.2` s, wall `1184.9` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N222, N223, N225 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N218, N220, N221, N224, N227 (`external-human-verified`).
