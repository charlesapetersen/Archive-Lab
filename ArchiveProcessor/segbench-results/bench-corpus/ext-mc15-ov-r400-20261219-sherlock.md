# ATH-MaaS/OvisOCR3 on extension pack `mc15-ov-r400-20261219` (L51, N38, N68, N78)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc15-ov-r400-20261219-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L51 | 40 | 40/40 | 0 | 0 | **93.49%** (93.15%–93.83%) | **74.86%** (73.48%–76.21%) | 93.49% | Tier 1 |
| N38 | 40 | 40/40 | 28 | 0 | **6.41%** (4.80%–8.25%) | **1.88%** (1.22%–2.58%) | 12.07% | Tier 1 |
| N68 | 40 | 40/40 | 40 | 0 | **10.33%** (9.64%–11.01%) | **2.65%** (1.92%–3.43%) | 0.00% | Tier 1 |
| N78 | 40 | 32/40 | 32 | 8 | **3.75%** (2.80%–4.74%) | **0.53%** (0.26%–0.87%) | 0.00% | Tier 1 |

## Measurement card

- **Truth and selection:** 160 frozen pages across 4 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 37b3b36897526627c45e82348bb2559ece0cce0ae1d62e43e1a46e11779c6320`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.9` s, wall `236.7` s; real API spend `$0`.
- **Tier-1 GT strata:** L51, N38, N68, N78 (`external-human-verified`).
