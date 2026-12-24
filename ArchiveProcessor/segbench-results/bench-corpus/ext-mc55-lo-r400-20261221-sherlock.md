# lightonai/LightOnOCR-3-4B on extension pack `mc55-lo-r400-20261221` (L54, N10, N14, N97, N99)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc55-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L54 | 40 | 40/40 | 0 | 0 | **99.37%** (99.28%–99.45%) | **97.70%** (97.34%–98.01%) | 99.37% | Tier 1 |
| N10 | 40 | 39/40 | 16 | 0 | **42.54%** (33.30%–51.42%) | **26.55%** (20.54%–32.47%) | 63.53% | Tier 1 |
| N14 | 40 | 40/40 | 37 | 0 | **3.92%** (3.12%–4.95%) | **0.13%** (0.04%–0.24%) | 13.36% | Tier 1 |
| N97 | 40 | 32/40 | 0 | 0 | **2.19%** (1.58%–2.88%) | **0.00%** (0.00%–0.00%) | 2.19% | Tier 1 |
| N99 | 40 | 19/40 | 6 | 0 | **3.49%** (1.68%–5.58%) | **0.12%** (0.00%–0.27%) | 2.01% | Tier 1 |

## Measurement card

- **Truth and selection:** 200 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 3675af6a41d4e468661e41f54467a9cb3f100703140b5f89351743f138189486`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.7` s, wall `843.7` s; real API spend `$0`.
- **Tier-1 GT strata:** L54, N10, N14, N97, N99 (`external-human-verified`).
