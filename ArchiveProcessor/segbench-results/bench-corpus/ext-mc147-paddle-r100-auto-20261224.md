# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc147-paddle-r100-auto-20261224` (L156, L157, N244, N245, N251, N255, N257, N259)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc147-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L156 | 27 | 27/27 | 0 | 0 | **94.63%** (94.32%–94.97%) | **81.53%** (80.28%–82.81%) | 94.63% | Tier 1 |
| L157 | 10 | 10/10 | 2 | 0 | **46.63%** (30.48%–60.83%) | **19.28%** (10.62%–27.76%) | 57.49% | Tier 2 |
| N244 | 25 | 25/25 | 0 | 0 | **97.76%** (97.39%–98.10%) | **92.07%** (90.74%–93.34%) | 97.76% | Tier 1 |
| N245 | 11 | 11/11 | 11 | 0 | **1.73%** (1.36%–2.08%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |
| N251 | 15 | 15/15 | 1 | 0 | **59.24%** (49.19%–67.01%) | **29.87%** (24.85%–33.20%) | 62.79% | Tier 2 |
| N255 | 23 | 23/23 | 0 | 0 | **93.53%** (92.71%–94.20%) | **74.69%** (72.12%–76.99%) | 93.53% | Tier 1 |
| N257 | 14 | 14/14 | 11 | 0 | **1.42%** (0.45%–2.60%) | **0.00%** (0.00%–0.00%) | 0.07% | Tier 1 |
| N259 | 19 | 19/19 | 2 | 0 | **37.34%** (30.33%–43.44%) | **9.34%** (6.64%–12.34%) | 41.51% | Tier 1 |

## Measurement card

- **Truth and selection:** 144 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 0e93c5604ef651b05647a6131512c56fa1ff1fa6ae5c6b82207d9c5ed7c17513`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `86.2` s, wall `979.9` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L157, N251 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L156, N244, N245, N255, N257, N259 (`external-human-verified`).
