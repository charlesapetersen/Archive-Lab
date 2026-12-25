# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc168-paddle-r100-auto-20261225` (L178, L179, L180, L181, L182, L183, L184, L185)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc168-paddle-r100-auto-20261225.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L178 | 15 | 15/15 | 0 | 0 | **89.07%** (88.36%–89.83%) | **72.61%** (70.17%–74.83%) | 89.07% | Tier 2 |
| L179 | 12 | 12/12 | 1 | 0 | **50.55%** (36.28%–65.01%) | **75.11%** (60.94%–85.12%) | 54.78% | Tier 1 |
| L180 | 22 | 22/22 | 0 | 0 | **94.45%** (93.56%–95.18%) | **91.13%** (89.99%–92.27%) | 94.45% | Tier 2 |
| L181 | 15 | 15/15 | 0 | 0 | **94.90%** (94.09%–95.65%) | **87.49%** (85.22%–89.75%) | 94.90% | Tier 1 |
| L182 | 11 | 11/11 | 0 | 0 | **87.10%** (73.67%–96.40%) | **91.15%** (88.15%–93.67%) | 87.10% | Tier 2 |
| L183 | 13 | 13/13 | 0 | 0 | **96.64%** (95.57%–97.58%) | **91.48%** (89.43%–93.44%) | 96.64% | Tier 2 |
| L184 | 12 | 12/12 | 0 | 0 | **95.42%** (94.36%–96.36%) | **90.77%** (88.25%–92.83%) | 95.42% | Tier 2 |
| L185 | 10 | 10/10 | 0 | 0 | **97.30%** (96.45%–97.99%) | **93.28%** (91.97%–94.62%) | 97.30% | Tier 2 |

## Measurement card

- **Truth and selection:** 110 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 2988e773f7db0827d4ad48894f0151a0b019d7add4090cf20481e4fe19745c8d`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `121.7` s, wall `229.1` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L178, L180, L182, L183, L184, L185 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L179, L181 (`external-human-verified`).
