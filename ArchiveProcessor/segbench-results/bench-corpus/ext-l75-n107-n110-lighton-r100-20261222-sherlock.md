# lightonai/LightOnOCR-3-4B on extension pack `l75-n107-n110-lighton-r100-20261222` (L75, N107, N110)

Reader: `LightOnOCR-3-4B (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-l75-n107-n110-lighton-r100-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L75 | 20 | 19/20 | 12 | 0 | **28.81%** (22.80%–35.08%) | **14.97%** (9.92%–20.30%) | 29.25% | Tier 1 |
| N107 | 20 | 20/20 | 0 | 0 | **78.63%** (71.81%–84.33%) | **52.15%** (41.32%–63.19%) | 78.63% | Tier 2 |
| N110 | 21 | 20/21 | 4 | 0 | **27.68%** (21.56%–33.76%) | **1.02%** (0.39%–1.76%) | 30.62% | Tier 1 |

## Measurement card

- **Truth and selection:** 61 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 06d949ce47ed5f73dbe23613a2727d261918d0d0546b8803fcbf8ff47d6ef9d3`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.6` s, wall `253.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N107 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L75, N110 (`external-human-verified`).
