# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc171-paddle-r100-auto-20261225` (L206, N334, N342, N343, N344, N346, N349, N353)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc171-paddle-r100-auto-20261225.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L206 | 13 | 13/13 | 10 | 0 | **32.70%** (20.36%–47.40%) | **16.51%** (4.94%–29.85%) | 75.80% | Tier 1 |
| N334 | 12 | 12/12 | 1 | 0 | **15.58%** (11.35%–21.25%) | **0.23%** (0.00%–0.70%) | 16.80% | Tier 2 |
| N342 | 12 | 12/12 | 0 | 0 | **60.67%** (45.90%–73.88%) | **30.21%** (26.15%–34.01%) | 60.67% | Tier 2 |
| N343 | 12 | 12/12 | 12 | 0 | **4.70%** (2.42%–6.96%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 2 |
| N344 | 13 | 13/13 | 4 | 0 | **2.24%** (0.28%–4.82%) | **0.00%** (0.00%–0.00%) | 1.74% | Tier 2 |
| N346 | 12 | 12/12 | 6 | 0 | **2.49%** (0.74%–4.63%) | **0.00%** (0.00%–0.00%) | 0.70% | Tier 2 |
| N349 | 13 | 13/13 | 0 | 0 | **55.62%** (49.83%–61.49%) | **72.05%** (65.61%–78.36%) | 55.62% | Tier 2 |
| N353 | 14 | 14/14 | 0 | 0 | **43.07%** (36.22%–50.21%) | **57.77%** (49.72%–65.87%) | 43.07% | Tier 2 |

## Measurement card

- **Truth and selection:** 101 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 6a177e9138b0f9c044926ad70f039f580c2311825fbdda16c7719e872e2a0d45`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `159.9` s, wall `999.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N334, N342, N343, N344, N346, N349, N353 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L206 (`external-human-verified`).
