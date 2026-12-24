# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc34-paddle-r400-20261220` (L16, L38, N23, N29, N67, N94)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc34-paddle-r400-20261220-remaining.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L16 | 40 | 40/40 | 5 | 0 | **56.36%** (49.41%–62.45%) | **30.44%** (23.40%–37.73%) | 63.91% | Tier 1 |
| L38 | 40 | 40/40 | 0 | 0 | **92.58%** (91.32%–93.51%) | **74.98%** (73.18%–76.62%) | 92.58% | Tier 1 |
| N23 | 37 | 37/37 | 10 | 0 | **50.03%** (39.06%–59.70%) | **6.76%** (4.89%–8.65%) | 67.91% | Tier 2 |
| N29 | 40 | 40/40 | 36 | 0 | **1.54%** (1.00%–2.12%) | **0.00%** (0.00%–0.00%) | 1.40% | Tier 1 |
| N67 | 20 | 20/20 | 19 | 0 | **0.44%** (0.23%–0.75%) | **0.00%** (0.00%–0.00%) | 2.82% | Tier 1 |
| N94 | 40 | 40/40 | 33 | 0 | **0.19%** (0.05%–0.37%) | **0.00%** (0.00%–0.00%) | 0.91% | Tier 1 |

## Measurement card

- **Truth and selection:** 217 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 220ded8673f66dacb8137c27d0585a1ac88e01403330d22b86afff22e3ce8ee7`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `82.9` s, wall `3091.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N23 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L16, L38, N29, N67, N94 (`external-human-verified`).

The load and wall times describe the full Colab pack. The table covers the remaining scored strata from that pack.
