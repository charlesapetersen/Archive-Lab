# lightonai/LightOnOCR-3-4B on extension pack `mc52b-lo-r400-20261221` (L68, N40, N53, N55, N58, N62)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc52b-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L68 | 33 | 33/33 | 0 | 0 | **89.68%** (87.44%–91.50%) | **66.80%** (65.12%–68.43%) | 89.68% | Tier 1 |
| N40 | 40 | 40/40 | 10 | 0 | **49.83%** (41.75%–57.38%) | **25.19%** (20.99%–29.28%) | 64.37% | Tier 1 |
| N53 | 20 | 20/20 | 0 | 0 | **61.78%** (53.66%–68.93%) | **34.67%** (29.15%–39.91%) | 61.78% | Tier 1 |
| N55 | 22 | 22/22 | 15 | 0 | **12.61%** (10.36%–14.78%) | **0.93%** (0.57%–1.39%) | 10.82% | Tier 1 |
| N58 | 40 | 40/40 | 21 | 0 | **54.81%** (47.75%–61.99%) | **40.85%** (36.92%–44.87%) | 77.21% | Tier 1 |
| N62 | 40 | 40/40 | 40 | 0 | **15.65%** (13.72%–17.45%) | **15.95%** (13.44%–18.37%) | 0.00% | Tier 1 |

## Measurement card

- **Truth and selection:** 195 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 72b31c96c9af955cc53b77f112f7591a983abf9b0d540e20bcb0ee334aef0671`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.0` s, wall `765.2` s; real API spend `$0`.
- **Tier-1 GT strata:** L68, N40, N53, N55, N58, N62 (`external-human-verified`).
