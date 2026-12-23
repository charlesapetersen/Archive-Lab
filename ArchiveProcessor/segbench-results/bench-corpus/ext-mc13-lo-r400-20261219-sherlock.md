# lightonai/LightOnOCR-3-4B on extension pack `mc13-lo-r400-20261219` (E12, E22, E28, L16, L37, L49, L50, L53, N12)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc13-lo-r400-20261219-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E12 | 32 | 32/32 | 1 | 0 | **63.41%** (52.69%–73.29%) | **86.61%** (79.30%–92.14%) | 65.43% | Tier 2 |
| E22 | 24 | 24/24 | 0 | 0 | **94.07%** (90.73%–96.79%) | **96.02%** (94.87%–97.02%) | 94.07% | Tier 1 |
| E28 | 40 | 40/40 | 0 | 0 | **98.86%** (97.79%–99.70%) | **98.63%** (97.74%–99.35%) | 98.86% | Tier 1 |
| L16 | 40 | 40/40 | 1 | 0 | **66.40%** (60.02%–72.05%) | **39.01%** (31.27%–46.58%) | 68.03% | Tier 1 |
| L37 | 20 | 20/20 | 0 | 0 | **89.16%** (82.17%–93.42%) | **89.18%** (85.22%–92.35%) | 89.16% | Tier 1 |
| L49 | 20 | 20/20 | 0 | 0 | **75.61%** (66.14%–84.59%) | **88.44%** (82.47%–93.55%) | 75.61% | Tier 1 |
| L50 | 26 | 26/26 | 0 | 0 | **55.78%** (46.54%–65.46%) | **58.91%** (44.76%–72.68%) | 55.78% | Tier 2 |
| L53 | 40 | 40/40 | 0 | 0 | **83.74%** (80.70%–86.50%) | **69.35%** (67.26%–71.46%) | 83.74% | Tier 2 |
| N12 | 40 | 40/40 | 0 | 0 | **79.61%** (73.17%–85.85%) | **93.80%** (93.11%–94.50%) | 79.61% | Tier 1 |

## Measurement card

- **Truth and selection:** 282 frozen pages across 9 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 35f504c85052d0cd48ebab69943c8313ef4dd0b5540d8b1e548eac520a333c89`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.8` s, wall `534.8` s; real API spend `$0`.
- **Tier-2 GT disclosure:** E12, L50, L53 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** E22, E28, L16, L37, L49, N12 (`external-human-verified`).
