# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc151-paddle-r100-auto-20261224` (N264, N265, N266, N267, N268, N269, N270)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc151-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N264 | 12 | 12/12 | 0 | 0 | **70.83%** (60.18%–79.29%) | **39.48%** (29.66%–48.13%) | 70.83% | Tier 2 |
| N265 | 13 | 13/13 | 12 | 0 | **2.60%** (1.03%–5.28%) | **0.09%** (0.00%–0.24%) | 17.65% | Tier 1 |
| N266 | 30 | 30/30 | 23 | 0 | **3.80%** (2.86%–4.81%) | **2.49%** (0.89%–4.40%) | 6.19% | Tier 2 |
| N267 | 19 | 19/19 | 3 | 0 | **32.44%** (24.97%–39.14%) | **2.67%** (1.59%–3.88%) | 37.96% | Tier 1 |
| N268 | 30 | 30/30 | 26 | 0 | **0.88%** (0.59%–1.23%) | **0.00%** (0.00%–0.00%) | 1.47% | Tier 1 |
| N269 | 28 | 28/28 | 0 | 0 | **83.19%** (80.92%–85.38%) | **70.86%** (67.60%–73.81%) | 83.19% | Tier 1 |
| N270 | 30 | 30/30 | 3 | 0 | **38.72%** (31.88%–45.14%) | **6.53%** (4.58%–8.48%) | 42.94% | Tier 1 |

## Measurement card

- **Truth and selection:** 162 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 24bb100059c7fa9ff16bf80085d6753f9db7ee1ef4f7368634443fc2fb3c2fc4`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `160.9` s, wall `1762.6` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N264, N266 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N265, N267, N268, N269, N270 (`external-human-verified`).
