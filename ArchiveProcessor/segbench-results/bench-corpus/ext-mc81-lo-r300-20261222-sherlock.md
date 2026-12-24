# lightonai/LightOnOCR-3-4B on extension pack `mc81-lo-r300-20261222` (N114, N68, N75, N76, N79)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc81-lo-r300-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N114 | 20 | 9/20 | 0 | 0 | **3.63%** (0.71%–7.08%) | **4.71%** (0.83%–9.27%) | 3.63% | Tier 1 |
| N68 | 40 | 40/40 | 40 | 0 | **31.73%** (28.58%–35.02%) | **19.63%** (15.18%–24.33%) | 0.00% | Tier 1 |
| N75 | 40 | 40/40 | 0 | 0 | **1.84%** (1.62%–2.03%) | **0.00%** (0.00%–0.00%) | 1.84% | Tier 1 |
| N76 | 20 | 20/20 | 0 | 0 | **97.64%** (97.28%–98.00%) | **90.37%** (88.99%–91.75%) | 97.64% | Tier 1 |
| N79 | 40 | 40/40 | 0 | 0 | **98.99%** (98.84%–99.12%) | **95.35%** (94.60%–96.00%) | 98.99% | Tier 1 |

## Measurement card

- **Truth and selection:** 160 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: d36cbfff85c6e3dbd638212cf42d3f8c761478e3c2ee3abfa8e222bdee7a3aba`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.5` s, wall `205.5` s; real API spend `$0`.
- **Tier-1 GT strata:** N114, N68, N75, N76, N79 (`external-human-verified`).
