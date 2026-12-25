# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc158-paddle-r100-auto-20261224` (L165, L166, L167, L168, L169, N279, N280, N281)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc158-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L165 | 14 | 14/14 | 0 | 0 | **73.30%** (67.61%–78.54%) | **49.51%** (44.05%–55.32%) | 73.30% | Tier 1 |
| L166 | 12 | 12/12 | 0 | 0 | **63.95%** (58.87%–68.04%) | **22.71%** (17.75%–27.79%) | 63.95% | Tier 1 |
| L167 | 15 | 15/15 | 0 | 0 | **91.94%** (91.42%–92.43%) | **61.65%** (57.79%–65.33%) | 91.94% | Tier 1 |
| L168 | 15 | 15/15 | 0 | 0 | **39.05%** (30.31%–50.31%) | **90.90%** (88.62%–92.89%) | 39.05% | Tier 2 |
| L169 | 15 | 15/15 | 0 | 0 | **88.50%** (87.21%–89.64%) | **46.67%** (41.12%–51.71%) | 88.50% | Tier 1 |
| N279 | 15 | 15/15 | 0 | 0 | **91.42%** (90.39%–92.33%) | **76.50%** (74.11%–78.96%) | 91.42% | Tier 2 |
| N280 | 12 | 12/12 | 0 | 0 | **19.17%** (17.95%–20.63%) | **1.38%** (0.41%–2.60%) | 19.17% | Tier 1 |
| N281 | 20 | 20/20 | 1 | 0 | **65.06%** (56.98%–71.37%) | **39.80%** (33.64%–45.20%) | 68.16% | Tier 1 |

## Measurement card

- **Truth and selection:** 118 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: c54ef5b5a47a72fb8e4773d2c582eb242c036ba577fe1a3d958e48d57a7818f0`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `80.9` s, wall `218.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L168, N279 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L165, L166, L167, L169, N280, N281 (`external-human-verified`).
