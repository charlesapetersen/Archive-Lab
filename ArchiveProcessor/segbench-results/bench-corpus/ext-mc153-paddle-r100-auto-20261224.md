# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc153-paddle-r100-auto-20261224` (L164, N272, N273, N274, N275, N276, N277, N278)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc153-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L164 | 16 | 16/16 | 0 | 0 | **65.94%** (51.53%–79.79%) | **94.29%** (91.43%–96.60%) | 65.94% | Tier 2 |
| N272 | 14 | 14/14 | 0 | 0 | **60.96%** (59.36%–62.40%) | **23.14%** (21.62%–24.76%) | 60.96% | Tier 1 |
| N273 | 18 | 18/18 | 13 | 0 | **7.55%** (3.90%–11.69%) | **0.00%** (0.00%–0.00%) | 20.85% | Tier 1 |
| N274 | 30 | 30/30 | 2 | 0 | **62.93%** (52.82%–71.97%) | **30.60%** (23.17%–37.84%) | 67.36% | Tier 1 |
| N275 | 30 | 30/30 | 4 | 0 | **67.12%** (55.17%–77.73%) | **45.58%** (35.48%–54.84%) | 77.25% | Tier 1 |
| N276 | 19 | 19/19 | 0 | 0 | **85.63%** (84.55%–86.62%) | **66.82%** (64.43%–69.00%) | 85.63% | Tier 2 |
| N277 | 13 | 13/13 | 11 | 0 | **1.24%** (0.76%–1.75%) | **0.00%** (0.00%–0.00%) | 0.46% | Tier 2 |
| N278 | 15 | 15/15 | 15 | 0 | **0.19%** (0.05%–0.35%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |

## Measurement card

- **Truth and selection:** 155 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 97032ba6308136dbcce113ba66a9e4145c362bde07558d76c6d2c784934c7903`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `81.9` s, wall `1359.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L164, N276, N277 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N272, N273, N274, N275, N278 (`external-human-verified`).
