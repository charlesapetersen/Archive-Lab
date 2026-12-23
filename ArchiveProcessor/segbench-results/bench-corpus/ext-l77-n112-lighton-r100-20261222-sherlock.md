# lightonai/LightOnOCR-3-4B on extension pack `l77-n112-lighton-r100-20261222` (L77, N112)

Reader: `LightOnOCR-3-4B (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-l77-n112-lighton-r100-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L77 | 20 | 20/20 | 0 | 0 | **78.90%** (75.71%–82.09%) | **63.30%** (59.77%–67.28%) | 78.90% | Tier 1 |
| N112 | 21 | 12/21 | 0 | 0 | **2.80%** (1.71%–3.93%) | **0.00%** (0.00%–0.00%) | 2.80% | Tier 1 |

## Measurement card

- **Truth and selection:** 41 frozen pages across 2 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: cf84dbc265d52954ec8379d9f0a64f332af95baa104c44b33dd37b790d63bb81`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.0` s, wall `42.7` s; real API spend `$0`.
- **Tier-1 GT strata:** L77, N112 (`external-human-verified`).
