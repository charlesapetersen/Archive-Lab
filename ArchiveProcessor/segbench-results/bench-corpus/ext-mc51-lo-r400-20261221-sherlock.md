# lightonai/LightOnOCR-3-4B on extension pack `mc51-lo-r400-20261221` (L43, L45, L46, L65, L67)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc51-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L43 | 40 | 40/40 | 0 | 0 | **94.41%** (93.99%–94.83%) | **77.58%** (75.90%–79.26%) | 94.41% | Tier 2 |
| L45 | 40 | 40/40 | 0 | 0 | **92.89%** (92.24%–93.50%) | **74.42%** (72.06%–76.74%) | 92.89% | Tier 1 |
| L46 | 40 | 40/40 | 5 | 0 | **61.58%** (54.67%–67.57%) | **40.27%** (35.80%–44.29%) | 69.24% | Tier 1 |
| L65 | 40 | 40/40 | 3 | 0 | **35.29%** (31.43%–38.71%) | **12.24%** (10.37%–14.00%) | 38.05% | Tier 1 |
| L67 | 40 | 40/40 | 0 | 0 | **94.62%** (93.67%–95.41%) | **93.25%** (92.46%–94.04%) | 94.62% | Tier 1 |

## Measurement card

- **Truth and selection:** 200 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: ffa8ac5f1f93d2e75a48333491c1bd5dd1b9b8a7cabf1cd28fd23d50a6517bfe`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `49.9` s, wall `531.7` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L43 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L45, L46, L65, L67 (`external-human-verified`).
