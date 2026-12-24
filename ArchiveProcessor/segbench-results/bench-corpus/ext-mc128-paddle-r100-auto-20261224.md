# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc128-paddle-r100-auto-20261224` (L131, L138, L139, L141, N177, N191, N192, N193)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc128-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L131 | 16 | 16/16 | 0 | 0 | **96.28%** (95.62%–97.01%) | **96.07%** (95.04%–97.08%) | 96.28% | Tier 2 |
| L138 | 16 | 16/16 | 1 | 0 | **77.83%** (62.10%–91.32%) | **88.39%** (77.16%–95.12%) | 82.55% | Tier 2 |
| L139 | 10 | 10/10 | 5 | 0 | **29.40%** (12.77%–46.81%) | **7.46%** (2.55%–12.98%) | 56.00% | Tier 1 |
| L141 | 20 | 20/20 | 0 | 0 | **97.17%** (96.66%–97.67%) | **90.02%** (87.77%–92.28%) | 97.17% | Tier 1 |
| N177 | 10 | 9/10 | 4 | 0 | **15.32%** (2.46%–31.00%) | **16.64%** (3.39%–32.30%) | 25.44% | Tier 1 |
| N191 | 24 | 24/24 | 0 | 0 | **88.93%** (84.90%–92.50%) | **96.48%** (95.46%–97.40%) | 88.93% | Tier 2 |
| N192 | 36 | 36/36 | 0 | 0 | **88.61%** (84.09%–91.44%) | **72.58%** (69.94%–74.94%) | 88.61% | Tier 2 |
| N193 | 13 | 13/13 | 6 | 0 | **5.76%** (1.94%–10.11%) | **1.25%** (0.41%–2.25%) | 8.97% | Tier 1 |

## Measurement card

- **Truth and selection:** 145 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 02efb6ee4bf3a8711d03faeca59629b4f5f2854dd8e64e2abc6fd48d5b873e83`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `152.6` s, wall `627.8` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L131, L138, N191, N192 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L139, L141, N177, N193 (`external-human-verified`).
