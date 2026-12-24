# lightonai/LightOnOCR-3-4B on extension pack `mc43-lo-r300-20261221` (L66, N101, N52, N61)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc43-lo-r300-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L66 | 40 | 40/40 | 0 | 0 | **96.08%** (95.69%–96.44%) | **83.75%** (82.73%–84.79%) | 96.08% | Tier 2 |
| N101 | 21 | 10/21 | 5 | 0 | **4.70%** (1.32%–8.87%) | **0.03%** (0.00%–0.10%) | 3.04% | Tier 1 |
| N52 | 40 | 40/40 | 2 | 0 | **17.89%** (16.16%–19.65%) | **0.64%** (0.26%–1.10%) | 18.79% | Tier 1 |
| N61 | 21 | 21/21 | 14 | 0 | **4.20%** (2.49%–6.13%) | **0.37%** (0.13%–0.64%) | 1.77% | Tier 1 |

## Measurement card

- **Truth and selection:** 122 frozen pages across 4 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 78aabd99b438cf10f25c1fec7cfa8d3667c82b58094701b155316c316b7ce49a`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.2` s, wall `319.8` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L66 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N101, N52, N61 (`external-human-verified`).
