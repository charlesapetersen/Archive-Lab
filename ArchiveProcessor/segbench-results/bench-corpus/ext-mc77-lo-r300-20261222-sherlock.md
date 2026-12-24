# lightonai/LightOnOCR-3-4B on extension pack `mc77-lo-r300-20261222` (L66, L74, N101, N105, N109, N52, N61)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc77-lo-r300-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L66 | 40 | 40/40 | 0 | 0 | **96.13%** (95.78%–96.47%) | **83.76%** (82.75%–84.79%) | 96.13% | Tier 2 |
| L74 | 40 | 40/40 | 0 | 0 | **60.33%** (50.21%–70.33%) | **61.63%** (51.98%–71.15%) | 60.33% | Tier 1 |
| N101 | 21 | 10/21 | 5 | 0 | **5.07%** (1.63%–9.25%) | **0.03%** (0.00%–0.10%) | 3.34% | Tier 1 |
| N105 | 22 | 17/22 | 0 | 0 | **2.90%** (1.77%–4.13%) | **0.00%** (0.00%–0.00%) | 2.90% | Tier 1 |
| N109 | 25 | 23/25 | 2 | 0 | **1.89%** (1.40%–2.43%) | **0.00%** (0.00%–0.00%) | 2.05% | Tier 1 |
| N52 | 40 | 40/40 | 2 | 0 | **17.79%** (16.13%–19.38%) | **0.64%** (0.26%–1.11%) | 18.68% | Tier 1 |
| N61 | 21 | 21/21 | 14 | 0 | **4.20%** (2.49%–6.13%) | **0.37%** (0.13%–0.64%) | 1.77% | Tier 1 |

## Measurement card

- **Truth and selection:** 209 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 3d8da9d5ebcc096245449aa18b6b1f94660ced2f9dbd294ee78db1c54ef7f27f`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.0` s, wall `453.1` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L66 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L74, N101, N105, N109, N52, N61 (`external-human-verified`).
