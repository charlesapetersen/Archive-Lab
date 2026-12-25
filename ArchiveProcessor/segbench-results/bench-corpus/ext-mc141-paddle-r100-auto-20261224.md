# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc141-paddle-r100-auto-20261224` (N234, N236, N246, N248, N250, N252, N253)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc141-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N234 | 13 | 13/13 | 7 | 0 | **3.06%** (1.39%–5.16%) | **0.02%** (0.00%–0.06%) | 3.23% | Tier 1 |
| N236 | 40 | 40/40 | 3 | 0 | **76.70%** (70.05%–82.06%) | **81.44%** (75.67%–86.04%) | 81.94% | Tier 1 |
| N246 | 15 | 15/15 | 11 | 0 | **2.40%** (1.37%–3.62%) | **0.00%** (0.00%–0.01%) | 4.48% | Tier 1 |
| N248 | 13 | 13/13 | 5 | 0 | **29.91%** (20.08%–39.42%) | **4.87%** (2.54%–7.34%) | 43.61% | Tier 2 |
| N250 | 12 | 12/12 | 0 | 0 | **55.58%** (45.54%–65.44%) | **32.48%** (29.09%–36.41%) | 55.58% | Tier 1 |
| N252 | 10 | 10/10 | 4 | 0 | **21.88%** (13.36%–30.30%) | **4.56%** (2.11%–7.02%) | 32.31% | Tier 1 |
| N253 | 11 | 8/11 | 5 | 0 | **0.18%** (0.03%–0.33%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |

## Measurement card

- **Truth and selection:** 114 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 839585b8f2664a38cca38f623205645b78e6c0fbf71c4a51176bb07a3db28052`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `151.9` s, wall `1256.2` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N248 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N234, N236, N246, N250, N252, N253 (`external-human-verified`).
