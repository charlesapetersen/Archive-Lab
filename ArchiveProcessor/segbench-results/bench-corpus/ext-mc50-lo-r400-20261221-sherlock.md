# lightonai/LightOnOCR-3-4B on extension pack `mc50-lo-r400-20261221` (E26, E5, L12, L21, L31, L42)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc50-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E26 | 40 | 40/40 | 0 | 0 | **97.45%** (96.28%–98.25%) | **95.20%** (94.09%–96.16%) | 97.45% | Tier 1 |
| E5 | 27 | 27/27 | 0 | 0 | **98.91%** (98.58%–99.22%) | **98.68%** (98.32%–99.02%) | 98.91% | Tier 1 |
| L12 | 40 | 40/40 | 0 | 0 | **81.64%** (79.44%–83.69%) | **69.58%** (67.06%–71.94%) | 81.64% | Tier 1 |
| L21 | 40 | 40/40 | 0 | 0 | **86.79%** (81.66%–90.71%) | **87.21%** (85.15%–89.11%) | 86.79% | Tier 1 |
| L31 | 40 | 40/40 | 29 | 0 | **34.65%** (26.32%–43.60%) | **36.02%** (29.50%–42.91%) | 74.92% | Tier 1 |
| L42 | 32 | 32/32 | 30 | 0 | **25.64%** (19.04%–33.36%) | **32.44%** (25.86%–39.94%) | 79.35% | Tier 1 |

## Measurement card

- **Truth and selection:** 219 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: af9a94f6e95b8957ec5b4fef6badc3d5fd96b6e394ddaca27e38bcd61fd994b3`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.7` s, wall `310.5` s; real API spend `$0`.
- **Tier-1 GT strata:** E26, E5, L12, L21, L31, L42 (`external-human-verified`).
