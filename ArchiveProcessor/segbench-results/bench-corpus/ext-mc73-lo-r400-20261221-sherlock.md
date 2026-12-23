# lightonai/LightOnOCR-3-4B on extension pack `mc73-lo-r400-20261221` (L72, N104)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc73-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L72 | 40 | 40/40 | 0 | 0 | **98.08%** (95.83%–99.47%) | **98.11%** (96.62%–99.06%) | 98.08% | Tier 1 |
| N104 | 23 | 23/23 | 0 | 0 | **98.89%** (98.52%–99.18%) | **96.44%** (95.94%–96.91%) | 98.89% | Tier 2 |

## Measurement card

- **Truth and selection:** 63 frozen pages across 2 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: d37f4c78e9f709e17130521df729fe38809da7a4316c38e43fe80eb0981981b2`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.7` s, wall `41.9` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N104 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L72 (`external-human-verified`).
