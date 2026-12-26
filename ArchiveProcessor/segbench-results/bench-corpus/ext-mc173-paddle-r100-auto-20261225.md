# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc173-paddle-r100-auto-20261225` (N368, N369, N371, N372, N373, N374, N377, N378)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc173-paddle-r100-auto-20261225.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N368 | 12 | 12/12 | 0 | 0 | **86.57%** (84.32%–88.66%) | **79.29%** (76.51%–82.09%) | 86.57% | Tier 2 |
| N369 | 12 | 12/12 | 1 | 0 | **67.29%** (55.30%–75.98%) | **54.29%** (44.51%–61.48%) | 72.34% | Tier 2 |
| N371 | 12 | 12/12 | 0 | 0 | **79.40%** (77.89%–80.78%) | **54.26%** (51.49%–56.86%) | 79.40% | Tier 2 |
| N372 | 12 | 12/12 | 0 | 0 | **83.37%** (79.44%–87.34%) | **73.83%** (68.23%–79.43%) | 83.37% | Tier 2 |
| N373 | 12 | 12/12 | 0 | 0 | **64.32%** (58.28%–70.01%) | **58.23%** (55.03%–61.64%) | 64.32% | Tier 2 |
| N374 | 12 | 12/12 | 0 | 0 | **91.38%** (89.78%–92.78%) | **77.23%** (74.21%–80.49%) | 91.38% | Tier 2 |
| N377 | 12 | 12/12 | 0 | 0 | **98.52%** (97.53%–99.30%) | **97.00%** (96.31%–97.67%) | 98.52% | Tier 2 |
| N378 | 12 | 12/12 | 9 | 0 | **27.40%** (16.53%–39.10%) | **5.68%** (2.16%–9.69%) | 59.72% | Tier 2 |

## Measurement card

- **Truth and selection:** 96 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 216ecf8b4fd444609311da286a58b5c44f5347515dfd0183088a9f96f696462d`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `82.7` s, wall `465.6` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N368, N369, N371, N372, N373, N374, N377, N378 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
