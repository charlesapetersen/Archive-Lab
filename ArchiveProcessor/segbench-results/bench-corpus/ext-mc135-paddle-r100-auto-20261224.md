# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc135-paddle-r100-auto-20261224` (L148, L150, L151, N216, N228, N229, N230, N232)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc135-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L148 | 12 | 12/12 | 0 | 0 | **87.65%** (77.95%–94.21%) | **92.16%** (89.70%–94.41%) | 87.65% | Tier 2 |
| L150 | 18 | 18/18 | 0 | 0 | **66.21%** (52.24%–79.42%) | **92.74%** (90.28%–94.69%) | 66.21% | Tier 2 |
| L151 | 13 | 13/13 | 0 | 0 | **85.93%** (84.32%–87.38%) | **56.35%** (53.63%–58.81%) | 85.93% | Tier 1 |
| N216 | 40 | 40/40 | 13 | 0 | **54.66%** (42.52%–66.40%) | **12.75%** (8.20%–17.68%) | 78.85% | Tier 1 |
| N228 | 31 | 31/31 | 12 | 0 | **19.77%** (14.18%–25.07%) | **22.73%** (16.18%–29.11%) | 31.31% | Tier 1 |
| N229 | 23 | 23/23 | 4 | 0 | **22.24%** (18.02%–25.86%) | **20.46%** (15.92%–24.63%) | 26.56% | Tier 2 |
| N230 | 28 | 28/28 | 27 | 0 | **9.95%** (8.32%–11.40%) | **3.07%** (2.40%–3.77%) | 0.08% | Tier 2 |
| N232 | 30 | 30/30 | 13 | 0 | **4.68%** (3.22%–6.25%) | **0.00%** (0.00%–0.00%) | 5.44% | Tier 2 |

## Measurement card

- **Truth and selection:** 195 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: b35a2f23987bd63011e04a907fb96a8788523136ebbd92055a5bab32eb1ef4d7`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `115.7` s, wall `2072.8` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L148, L150, N229, N230, N232 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L151, N216, N228 (`external-human-verified`).
