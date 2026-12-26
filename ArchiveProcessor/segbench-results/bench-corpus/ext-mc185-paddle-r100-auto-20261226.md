# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc185-paddle-r100-auto-20261226` (L186, L189, L192, L195, L198, L201, N293, N430)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc185-paddle-r100-auto-20261226.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L186 | 12 | 12/12 | 0 | 0 | **95.72%** (95.00%–96.32%) | **91.80%** (89.75%–93.66%) | 95.72% | Tier 2 |
| L189 | 10 | 10/10 | 2 | 0 | **70.81%** (47.11%–90.41%) | **73.09%** (48.12%–91.60%) | 87.18% | Tier 2 |
| L192 | 12 | 12/12 | 0 | 0 | **95.94%** (95.08%–96.55%) | **89.67%** (86.11%–92.80%) | 95.94% | Tier 2 |
| L195 | 12 | 12/12 | 0 | 0 | **97.48%** (97.07%–97.84%) | **97.68%** (96.68%–98.58%) | 97.48% | Tier 2 |
| L198 | 12 | 12/12 | 0 | 0 | **69.27%** (62.98%–76.40%) | **65.87%** (62.03%–71.32%) | 69.27% | Tier 2 |
| L201 | 12 | 12/12 | 0 | 0 | **94.66%** (91.64%–97.05%) | **91.83%** (88.87%–94.47%) | 94.66% | Tier 2 |
| N293 | 12 | 12/12 | 0 | 0 | **97.97%** (97.25%–98.59%) | **94.18%** (90.10%–97.53%) | 97.97% | Tier 1 |
| N430 | 12 | 12/12 | 0 | 0 | **89.70%** (86.48%–92.26%) | **84.03%** (80.16%–87.46%) | 89.70% | Tier 2 |

## Measurement card

- **Truth and selection:** 94 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: fabcebb84440a8249579d1ea19d0fc78f96d3ba9a318f0cb980ef4d45cb363d0`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `160.4` s, wall `241.2` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L186, L189, L192, L195, L198, L201, N430 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N293 (`external-human-verified`).
