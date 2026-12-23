# ATH-MaaS/OvisOCR3 on extension pack `mc28-ov-r300-20261220` (E1, E9, L15, L21, L31, N33)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc28-ov-r300-20261220-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E1 | 40 | 40/40 | 0 | 0 | **91.21%** (89.42%–92.88%) | **81.40%** (80.29%–82.47%) | 91.21% | Tier 1 |
| E9 | 35 | 35/35 | 8 | 0 | **48.44%** (39.66%–56.93%) | **19.11%** (13.29%–25.57%) | 59.58% | Tier 1 |
| L15 | 40 | 40/40 | 34 | 0 | **8.21%** (7.07%–9.39%) | **1.16%** (0.85%–1.51%) | 15.03% | Tier 1 |
| L21 | 40 | 40/40 | 12 | 0 | **54.37%** (43.06%–65.03%) | **51.42%** (41.77%–60.52%) | 76.17% | Tier 1 |
| L31 | 40 | 33/40 | 24 | 7 | **18.33%** (10.66%–26.88%) | **14.36%** (8.92%–20.44%) | 59.24% | Tier 1 |
| N33 | 40 | 40/40 | 0 | 0 | **28.93%** (28.47%–29.38%) | **0.00%** (0.00%–0.00%) | 28.93% | Tier 1 |

## Measurement card

- **Truth and selection:** 235 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: d29b81256205755ec3d2b898f9f6053f5175846d2849e79ae322133c88b415ff`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `41.1` s, wall `456.2` s; real API spend `$0`.
- **Tier-1 GT strata:** E1, E9, L15, L21, L31, N33 (`external-human-verified`).
