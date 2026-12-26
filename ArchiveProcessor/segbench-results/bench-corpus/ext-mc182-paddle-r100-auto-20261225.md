# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc182-paddle-r100-auto-20261225` (N379, N382, N385, N388, N395, N402, N408, N417)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc182-paddle-r100-auto-20261225.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N379 | 12 | 12/12 | 12 | 0 | **6.41%** (4.59%–8.20%) | **1.09%** (0.35%–1.92%) | 0.00% | Tier 2 |
| N382 | 12 | 12/12 | 2 | 0 | **35.94%** (25.96%–43.49%) | **5.96%** (3.32%–8.61%) | 42.75% | Tier 2 |
| N385 | 12 | 12/12 | 0 | 0 | **97.91%** (97.45%–98.32%) | **94.71%** (93.41%–95.88%) | 97.91% | Tier 1 |
| N388 | 12 | 12/12 | 0 | 0 | **98.94%** (98.68%–99.18%) | **97.24%** (96.56%–97.90%) | 98.94% | Tier 1 |
| N395 | 12 | 12/12 | 0 | 0 | **86.99%** (85.24%–88.80%) | **65.25%** (60.74%–69.66%) | 86.99% | Tier 1 |
| N402 | 12 | 12/12 | 0 | 0 | **91.06%** (90.23%–91.98%) | **68.66%** (66.40%–71.24%) | 91.06% | Tier 1 |
| N408 | 12 | 12/12 | 4 | 0 | **46.81%** (28.82%–63.72%) | **30.76%** (18.06%–43.14%) | 67.86% | Tier 2 |
| N417 | 11 | 11/11 | 0 | 0 | **92.38%** (89.65%–94.80%) | **78.62%** (73.88%–83.38%) | 92.38% | Tier 1 |

## Measurement card

- **Truth and selection:** 95 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 6b32d4746d97d3d2536d6525f4444f7559ee12b73e4c49455886315d86c87f54`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `154.7` s, wall `555.7` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N379, N382, N408 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N385, N388, N395, N402, N417 (`external-human-verified`).
