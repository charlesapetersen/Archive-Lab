# ATH-MaaS/OvisOCR3 on extension pack `mc57-ov-r400-20261221` (N26, N41, N52, N54, N60, N61)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc57-ov-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N26 | 40 | 40/40 | 5 | 0 | **10.55%** (9.34%–11.56%) | **0.00%** (0.00%–0.00%) | 11.86% | Tier 1 |
| N41 | 40 | 40/40 | 36 | 0 | **0.93%** (0.31%–1.78%) | **0.00%** (0.00%–0.00%) | 6.29% | Tier 1 |
| N52 | 40 | 40/40 | 7 | 0 | **16.01%** (13.53%–18.25%) | **0.95%** (0.47%–1.52%) | 19.19% | Tier 1 |
| N54 | 40 | 40/40 | 1 | 0 | **42.44%** (37.24%–47.13%) | **5.73%** (4.05%–7.53%) | 43.48% | Tier 1 |
| N60 | 21 | 21/21 | 0 | 0 | **60.34%** (46.75%–73.12%) | **42.38%** (27.85%–56.78%) | 60.34% | Tier 1 |
| N61 | 21 | 18/21 | 17 | 3 | **1.13%** (0.58%–1.79%) | **0.21%** (0.00%–0.44%) | 1.35% | Tier 1 |

## Measurement card

- **Truth and selection:** 202 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 71a04fc9dd78eb0e6c494adcc597f9af1453f574f71c0aa229dc7d83427b0d76`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.8` s, wall `428.7` s; real API spend `$0`.
- **Tier-1 GT strata:** N26, N41, N52, N54, N60, N61 (`external-human-verified`).
