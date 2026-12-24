# ATH-MaaS/OvisOCR3 on extension pack `mc37e-ov-l65-n99-rp105-20261221` (L65, N99)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc37e-ov-l65-n99-rp105-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L65 | 40 | 40/40 | 3 | 0 | **27.18%** (24.31%–29.75%) | **2.33%** (1.64%–3.09%) | 29.28% | Tier 1 |
| N99 | 40 | 32/40 | 16 | 8 | **5.57%** (4.03%–7.15%) | **0.10%** (0.02%–0.22%) | 8.58% | Tier 1 |

## Measurement card

- **Truth and selection:** 80 frozen pages across 2 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: b7e692f68780a75600281ee52118c6c01f15590bed7cb0cf4c7b5bd9a65d28ea`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `41.0` s, wall `252.5` s; real API spend `$0`.
- **Tier-1 GT strata:** L65, N99 (`external-human-verified`).
