# lightonai/LightOnOCR-3-4B on extension pack `mc58-lo-r400-20261221` (L69, N25, N32, N34, N74, N82)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc58-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L69 | 24 | 24/24 | 8 | 0 | **76.29%** (64.74%–86.84%) | **79.54%** (70.89%–87.22%) | 94.27% | Tier 1 |
| N25 | 40 | 19/40 | 9 | 0 | **1.25%** (0.67%–1.93%) | **0.00%** (0.00%–0.00%) | 1.46% | Tier 1 |
| N32 | 40 | 35/40 | 26 | 0 | **7.22%** (4.13%–10.71%) | **0.90%** (0.40%–1.49%) | 16.01% | Tier 1 |
| N34 | 40 | 40/40 | 0 | 0 | **99.06%** (98.98%–99.15%) | **96.41%** (96.04%–96.78%) | 99.06% | Tier 1 |
| N74 | 21 | 21/21 | 1 | 0 | **25.02%** (21.49%–28.34%) | **1.86%** (0.96%–3.00%) | 26.07% | Tier 1 |
| N82 | 40 | 40/40 | 0 | 0 | **96.74%** (94.84%–98.33%) | **95.20%** (93.81%–96.42%) | 96.74% | Tier 1 |

## Measurement card

- **Truth and selection:** 205 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 8176021ac4f863c07aaa45fe15024b2e4bb15fb3f545712137a13a43484fe8e3`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.7` s, wall `775.1` s; real API spend `$0`.
- **Tier-1 GT strata:** L69, N25, N32, N34, N74, N82 (`external-human-verified`).
