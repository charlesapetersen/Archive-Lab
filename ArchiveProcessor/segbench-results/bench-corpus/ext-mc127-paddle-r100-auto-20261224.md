# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc127-paddle-r100-auto-20261224` (L137, N179, N181, N183, N185, N189, N190)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc127-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L137 | 34 | 34/34 | 0 | 0 | **94.44%** (91.20%–96.46%) | **96.26%** (94.00%–97.69%) | 94.44% | Tier 2 |
| N179 | 11 | 11/11 | 11 | 0 | **2.16%** (1.29%–3.24%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |
| N181 | 27 | 27/27 | 14 | 0 | **22.32%** (15.10%–30.02%) | **4.06%** (2.18%–6.23%) | 40.69% | Tier 2 |
| N183 | 27 | 27/27 | 3 | 0 | **50.59%** (42.86%–57.64%) | **23.74%** (19.52%–27.85%) | 55.86% | Tier 2 |
| N185 | 36 | 36/36 | 0 | 0 | **91.00%** (89.96%–92.00%) | **69.12%** (66.19%–71.94%) | 91.00% | Tier 1 |
| N189 | 36 | 36/36 | 0 | 0 | **95.19%** (91.11%–98.15%) | **95.80%** (94.83%–96.66%) | 95.19% | Tier 1 |
| N190 | 36 | 36/36 | 1 | 0 | **81.90%** (73.33%–88.55%) | **61.85%** (54.57%–67.52%) | 84.16% | Tier 1 |

## Measurement card

- **Truth and selection:** 207 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: d1f9c8dea5922a164c0637e58c2a662847414da0d20a0a61d4a561a4981df64a`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `83.6` s, wall `1089.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L137, N181, N183 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N179, N185, N189, N190 (`external-human-verified`).
