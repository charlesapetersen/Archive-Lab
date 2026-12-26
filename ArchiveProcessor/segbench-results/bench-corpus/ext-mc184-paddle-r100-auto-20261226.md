# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc184-paddle-r100-auto-20261226` (L205, N306, N310, N322, N326, N330, N333, N337)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc184-paddle-r100-auto-20261226.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L205 | 18 | 18/18 | 2 | 0 | **57.26%** (46.41%–66.49%) | **36.34%** (27.06%–44.92%) | 63.86% | Tier 1 |
| N306 | 12 | 12/12 | 0 | 0 | **92.92%** (91.42%–94.23%) | **72.02%** (69.32%–74.45%) | 92.92% | Tier 2 |
| N310 | 12 | 12/12 | 0 | 0 | **76.22%** (74.98%–77.83%) | **96.25%** (95.30%–97.27%) | 76.22% | Tier 2 |
| N322 | 12 | 12/12 | 2 | 0 | **26.70%** (18.73%–32.30%) | **0.00%** (0.00%–0.00%) | 32.04% | Tier 2 |
| N326 | 14 | 14/14 | 0 | 0 | **80.08%** (74.26%–85.01%) | **49.90%** (40.40%–59.10%) | 80.08% | Tier 2 |
| N330 | 12 | 12/12 | 0 | 0 | **88.58%** (80.76%–94.88%) | **92.99%** (90.62%–95.07%) | 88.58% | Tier 2 |
| N333 | 12 | 12/12 | 0 | 0 | **77.07%** (65.64%–86.31%) | **83.97%** (75.20%–90.18%) | 77.07% | Tier 2 |
| N337 | 12 | 11/12 | 5 | 0 | **2.35%** (0.49%–4.59%) | **0.00%** (0.00%–0.00%) | 3.92% | Tier 2 |

## Measurement card

- **Truth and selection:** 104 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 53d93ae7977af5a7f0d8afb864b96803e940965abf0bb2937632f1545c2b465d`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `85.2` s, wall `476.6` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N306, N310, N322, N326, N330, N333, N337 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L205 (`external-human-verified`).
