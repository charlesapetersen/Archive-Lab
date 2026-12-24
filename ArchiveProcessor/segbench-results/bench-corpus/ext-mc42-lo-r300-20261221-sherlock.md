# lightonai/LightOnOCR-3-4B on extension pack `mc42-lo-r300-20261221` (L59, L60, L61, N90)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc42-lo-r300-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L59 | 40 | 40/40 | 40 | 0 | **6.07%** (2.35%–10.88%) | **8.32%** (3.78%–14.17%) | 0.00% | Tier 1 |
| L60 | 28 | 28/28 | 1 | 0 | **87.37%** (79.89%–92.18%) | **74.43%** (72.22%–76.72%) | 90.37% | Tier 2 |
| L61 | 20 | 20/20 | 0 | 0 | **98.99%** (98.79%–99.20%) | **98.70%** (98.34%–99.01%) | 98.99% | Tier 2 |
| N90 | 34 | 3/34 | 1 | 0 | **0.82%** (0.00%–2.17%) | **0.30%** (0.00%–0.89%) | 0.83% | Tier 1 |

## Measurement card

- **Truth and selection:** 122 frozen pages across 4 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 5498f7faa64c17834917c89411a6c431539d8defc6fc73fa965b35ac71f1ca0f`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.6` s, wall `439.1` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L60, L61 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L59, N90 (`external-human-verified`).
