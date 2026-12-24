# ATH-MaaS/OvisOCR3 on extension pack `mc45-ov-r300-r400-20261221` (E20, E23, E24, L23, L67)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc45-ov-r300-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E20 | 40 | 40/40 | 2 | 0 | **92.49%** (85.78%–97.17%) | **90.56%** (86.07%–93.26%) | 96.83% | Tier 1 |
| E23 | 31 | 31/31 | 0 | 0 | **97.27%** (96.49%–97.98%) | **95.78%** (94.78%–96.65%) | 97.27% | Tier 1 |
| E24 | 28 | 27/28 | 3 | 1 | **81.72%** (70.53%–91.44%) | **86.47%** (76.84%–94.29%) | 92.28% | Tier 1 |
| L23 | 40 | 40/40 | 29 | 0 | **7.72%** (4.63%–11.18%) | **1.76%** (0.82%–3.01%) | 23.55% | Tier 1 |
| L67 | 40 | 40/40 | 0 | 0 | **94.87%** (93.78%–95.79%) | **90.25%** (88.94%–91.60%) | 94.87% | Tier 1 |

## Measurement card

- **Truth and selection:** 179 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 03ac3b52d04a8da67ece435af030a1927f6beecbb5df41390aa532a0a5d46dc0`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.9` s, wall `322.6` s; real API spend `$0`.
- **Tier-1 GT strata:** E20, E23, E24, L23, L67 (`external-human-verified`).
