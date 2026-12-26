# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc172-paddle-r100-auto-20261225` (N354, N355, N358, N362, N363, N364, N365, N367)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc172-paddle-r100-auto-20261225.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N354 | 15 | 15/15 | 0 | 0 | **50.80%** (43.40%–57.75%) | **69.28%** (60.31%–77.56%) | 50.80% | Tier 2 |
| N355 | 12 | 12/12 | 2 | 0 | **59.01%** (42.11%–74.47%) | **38.10%** (27.12%–47.80%) | 69.73% | Tier 2 |
| N358 | 12 | 12/12 | 0 | 0 | **94.61%** (93.16%–95.59%) | **81.96%** (80.82%–83.08%) | 94.61% | Tier 2 |
| N362 | 12 | 12/12 | 0 | 0 | **98.70%** (97.66%–99.44%) | **99.22%** (98.92%–99.47%) | 98.70% | Tier 2 |
| N363 | 12 | 12/12 | 0 | 0 | **95.25%** (94.69%–95.78%) | **83.99%** (82.78%–85.34%) | 95.25% | Tier 2 |
| N364 | 20 | 20/20 | 0 | 0 | **98.42%** (96.84%–99.36%) | **97.41%** (96.67%–98.03%) | 98.42% | Tier 1 |
| N365 | 12 | 12/12 | 0 | 0 | **86.99%** (82.57%–91.36%) | **97.31%** (96.31%–98.18%) | 86.99% | Tier 2 |
| N367 | 10 | 10/10 | 5 | 0 | **30.79%** (14.47%–47.27%) | **26.62%** (13.13%–40.57%) | 56.54% | Tier 2 |

## Measurement card

- **Truth and selection:** 105 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 04ffbe5cd2df2146936b236112fa36dd7f3f7c6ad7b9b979f03ae73534f98779`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `149.2` s, wall `447.0` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N354, N355, N358, N362, N363, N365, N367 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N364 (`external-human-verified`).
