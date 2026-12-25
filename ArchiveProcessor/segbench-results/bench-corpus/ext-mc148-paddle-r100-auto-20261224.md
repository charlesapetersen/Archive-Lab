# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc148-paddle-r100-auto-20261224` (L159, L160, L161, L162, L163, N260, N262, N263)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc148-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L159 | 12 | 12/12 | 0 | 0 | **54.76%** (48.75%–60.55%) | **71.52%** (68.25%–75.00%) | 54.76% | Tier 2 |
| L160 | 13 | 13/13 | 0 | 0 | **95.43%** (94.95%–95.89%) | **86.02%** (84.87%–87.24%) | 95.43% | Tier 1 |
| L161 | 30 | 30/30 | 0 | 0 | **96.04%** (95.66%–96.33%) | **87.28%** (86.43%–88.06%) | 96.04% | Tier 1 |
| L162 | 15 | 15/15 | 0 | 0 | **92.32%** (90.92%–93.35%) | **69.70%** (67.79%–71.61%) | 92.32% | Tier 1 |
| L163 | 20 | 20/20 | 0 | 0 | **93.48%** (92.93%–93.99%) | **75.88%** (74.27%–77.43%) | 93.48% | Tier 1 |
| N260 | 30 | 30/30 | 28 | 0 | **2.25%** (1.16%–3.68%) | **0.12%** (0.00%–0.26%) | 14.67% | Tier 1 |
| N262 | 13 | 13/13 | 0 | 0 | **96.69%** (96.11%–97.17%) | **92.41%** (91.28%–93.48%) | 96.69% | Tier 2 |
| N263 | 30 | 30/30 | 0 | 0 | **95.96%** (94.57%–97.04%) | **81.94%** (79.04%–84.84%) | 95.96% | Tier 2 |

## Measurement card

- **Truth and selection:** 163 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: cade437b1d8f918fbbc1d36e9f1e879b7a386249dd06f25d7d1f9bdfe30489b0`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `87.8` s, wall `954.0` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L159, N262, N263 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L160, L161, L162, L163, N260 (`external-human-verified`).
