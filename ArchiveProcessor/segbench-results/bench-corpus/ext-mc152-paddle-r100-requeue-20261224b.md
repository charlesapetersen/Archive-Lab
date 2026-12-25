# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc152-paddle-r100-requeue-20261224b` (N237, N240, N241, N242, N243)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc152-paddle-r100-requeue-20261224b.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N237 | 30 | 30/30 | 1 | 0 | **24.11%** (22.17%–25.50%) | **0.00%** (0.00%–0.00%) | 24.85% | Tier 1 |
| N240 | 19 | 19/19 | 0 | 0 | **28.33%** (21.58%–35.38%) | **42.59%** (36.74%–48.56%) | 28.33% | Tier 2 |
| N241 | 30 | 30/30 | 25 | 0 | **2.26%** (1.11%–3.66%) | **0.15%** (0.05%–0.27%) | 9.22% | Tier 1 |
| N242 | 20 | 20/20 | 9 | 0 | **49.01%** (39.07%–59.31%) | **26.82%** (18.86%–35.12%) | 65.92% | Tier 2 |
| N243 | 14 | 14/14 | 0 | 0 | **98.10%** (97.70%–98.46%) | **94.87%** (93.09%–96.56%) | 98.10% | Tier 1 |

## Measurement card

- **Truth and selection:** 113 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: ddee48e20e5fab177f7b71074838faa875d608163e2f6311ad28276de0aaee6a`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `81.8` s, wall `1117.1` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N240, N242 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N237, N241, N243 (`external-human-verified`).
