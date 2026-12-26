# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc187-paddle-r300-auto-20261226` (N380, N383, N384, N387, N390, N392, N394, N400)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc187-paddle-r300-auto-20261226.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N380 | 12 | 12/12 | 6 | 0 | **33.72%** (17.47%–50.36%) | **11.84%** (5.17%–19.00%) | 61.83% | Tier 1 |
| N383 | 12 | 12/12 | 9 | 0 | **10.87%** (4.87%–17.36%) | **3.91%** (0.55%–8.34%) | 29.53% | Tier 1 |
| N384 | 12 | 12/12 | 0 | 0 | **60.48%** (46.37%–73.80%) | **46.57%** (42.90%–50.28%) | 60.48% | Tier 2 |
| N387 | 12 | 12/12 | 0 | 0 | **97.62%** (97.04%–98.12%) | **95.51%** (93.94%–96.93%) | 97.62% | Tier 1 |
| N390 | 12 | 12/12 | 0 | 0 | **93.71%** (92.09%–95.17%) | **86.14%** (83.37%–88.84%) | 93.71% | Tier 1 |
| N392 | 12 | 12/12 | 5 | 0 | **36.57%** (21.07%–51.75%) | **20.27%** (11.19%–29.11%) | 57.99% | Tier 1 |
| N394 | 12 | 12/12 | 4 | 0 | **36.51%** (24.48%–47.80%) | **13.83%** (7.78%–19.82%) | 51.33% | Tier 1 |
| N400 | 12 | 12/12 | 4 | 0 | **55.88%** (40.18%–71.10%) | **37.00%** (27.90%–45.38%) | 74.46% | Tier 2 |

## Measurement card

- **Truth and selection:** 96 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: d8c872973534233ba88a9459a51657e7bfd5d6bb5c0236c7008ece4d740fa160`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `154.3` s, wall `909.2` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N384, N400 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N380, N383, N387, N390, N392, N394 (`external-human-verified`).
