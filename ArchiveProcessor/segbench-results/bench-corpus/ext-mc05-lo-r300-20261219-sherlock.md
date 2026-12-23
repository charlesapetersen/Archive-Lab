# lightonai/LightOnOCR-3-4B on extension pack `mc05-lo-r300-20261219` (N68, N75, N76, N79)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc05-lo-r300-20261219-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N68 | 40 | 40/40 | 40 | 0 | **31.87%** (28.63%–35.22%) | **19.61%** (15.16%–24.32%) | 0.00% | Tier 1 |
| N75 | 40 | 40/40 | 0 | 0 | **1.87%** (1.64%–2.07%) | **0.00%** (0.00%–0.00%) | 1.87% | Tier 1 |
| N76 | 20 | 20/20 | 0 | 0 | **97.63%** (97.26%–97.99%) | **90.40%** (89.08%–91.75%) | 97.63% | Tier 1 |
| N79 | 40 | 40/40 | 0 | 0 | **98.98%** (98.82%–99.11%) | **95.32%** (94.55%–95.97%) | 98.98% | Tier 1 |

## Measurement card

- **Truth and selection:** 140 frozen pages across 4 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 05022db4041ccadaecb19e19f1083b29838fb6d1ad99d81ea96cfdef658be697`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `49.8` s, wall `199.9` s; real API spend `$0`.
- **Tier-1 GT strata:** N68, N75, N76, N79 (`external-human-verified`).
