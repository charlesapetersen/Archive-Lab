# lightonai/LightOnOCR-3-4B on extension pack `b156b-lo-n83-20261219` (N83)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-b156b-lo-n83-20261219-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N83 | 23 | 23/23 | 9 | 0 | **16.73%** (10.89%–22.60%) | **1.92%** (0.89%–3.08%) | 26.85% | Tier 1 |

## Measurement card

- **Truth and selection:** 23 frozen pages across 1 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 3e44102603323d4b3dea0ab768f97f8c8ec6728c7561f67d9f9ce6eaa0c6fbe0`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `179.4` s, wall `161.8` s; real API spend `$0`.
- **Tier-1 GT strata:** N83 (`external-human-verified`).
