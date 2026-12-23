# ATH-MaaS/OvisOCR3 on extension pack `n109-n105-ovis-r400-20261222` (N105, N109)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-n109-n105-ovis-r400-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N105 | 22 | 22/22 | 2 | 0 | **4.59%** (3.20%–6.02%) | **0.00%** (0.00%–0.00%) | 4.91% | Tier 1 |
| N109 | 25 | 25/25 | 15 | 0 | **1.33%** (0.07%–2.84%) | **0.00%** (0.00%–0.00%) | 3.19% | Tier 1 |

## Measurement card

- **Truth and selection:** 47 frozen pages across 2 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 8af56a6a0eb065eba2876a5c671c21fa6a7741288aa19f671173b3a6abcefcb8`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.8` s, wall `50.7` s; real API spend `$0`.
- **Tier-1 GT strata:** N105, N109 (`external-human-verified`).
