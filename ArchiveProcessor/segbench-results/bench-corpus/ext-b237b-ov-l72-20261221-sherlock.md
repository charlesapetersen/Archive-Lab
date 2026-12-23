# ATH-MaaS/OvisOCR3 on extension pack `b237b-ov-l72-20261221` (L72)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-b237b-ov-l72-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L72 | 40 | 40/40 | 0 | 0 | **94.81%** (92.47%–96.44%) | **94.72%** (93.07%–96.02%) | 94.81% | Tier 1 |

## Measurement card

- **Truth and selection:** 40 frozen pages across 1 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: b2e7a64474e4814868a6495e3d33aa118f0a775be933e3680a025042562c05f9`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `46.6` s, wall `8.0` s; real API spend `$0`.
- **Tier-1 GT strata:** L72 (`external-human-verified`).
