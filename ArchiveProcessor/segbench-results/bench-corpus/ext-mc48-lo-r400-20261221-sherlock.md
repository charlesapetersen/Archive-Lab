# lightonai/LightOnOCR-3-4B on extension pack `mc48-lo-r400-20261221` (E1, E15, E18, E19, E21, E25)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc48-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E1 | 40 | 40/40 | 0 | 0 | **93.24%** (91.61%–94.72%) | **83.55%** (82.40%–84.62%) | 93.24% | Tier 1 |
| E15 | 40 | 40/40 | 0 | 0 | **92.55%** (87.89%–96.61%) | **96.43%** (93.56%–98.45%) | 92.55% | Tier 1 |
| E18 | 40 | 40/40 | 0 | 0 | **86.04%** (81.03%–89.44%) | **92.35%** (91.73%–92.94%) | 86.04% | Tier 1 |
| E19 | 40 | 40/40 | 0 | 0 | **78.54%** (74.01%–82.97%) | **78.47%** (75.05%–81.87%) | 78.54% | Tier 1 |
| E21 | 30 | 30/30 | 5 | 0 | **73.84%** (63.13%–83.29%) | **58.63%** (50.10%–66.00%) | 86.33% | Tier 1 |
| E25 | 20 | 20/20 | 0 | 0 | **97.34%** (96.87%–97.76%) | **92.27%** (91.43%–93.07%) | 97.34% | Tier 1 |

## Measurement card

- **Truth and selection:** 210 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 3688004f1841fbf1311ed63d1d2fd7cfdfebcc1302c43b210e8b0e4d59fe43ea`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.6` s, wall `221.5` s; real API spend `$0`.
- **Tier-1 GT strata:** E1, E15, E18, E19, E21, E25 (`external-human-verified`).
