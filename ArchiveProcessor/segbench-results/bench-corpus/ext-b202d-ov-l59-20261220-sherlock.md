# ATH-MaaS/OvisOCR3 on extension pack `b202d-ov-l59-20261220` (L59)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-b202d-ov-l59-20261220-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L59 | 40 | 40/40 | 5 | 0 | **85.59%** (76.37%–93.16%) | **79.82%** (70.24%–87.75%) | 95.69% | Tier 1 |

## Measurement card

- **Truth and selection:** 40 frozen pages across 1 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 96499884791477226e76a4780b0f19a51824db210ca0193b613bc9d5950606ea`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=32768`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `305.4` s, wall `157.0` s; real API spend `$0`.
- **Tier-1 GT strata:** L59 (`external-human-verified`).
