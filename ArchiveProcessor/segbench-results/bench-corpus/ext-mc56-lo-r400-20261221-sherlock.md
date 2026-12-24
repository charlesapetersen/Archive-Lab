# lightonai/LightOnOCR-3-4B on extension pack `mc56-lo-r400-20261221` (L17, N15, N16, N24, N85)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc56-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L17 | 40 | 13/40 | 8 | 0 | **13.88%** (7.04%–21.49%) | **9.57%** (4.44%–15.31%) | 8.22% | Tier 1 |
| N15 | 40 | 2/40 | 2 | 0 | **0.15%** (0.00%–0.40%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |
| N16 | 40 | 23/40 | 0 | 0 | **24.62%** (17.80%–31.24%) | **7.35%** (5.03%–9.76%) | 24.62% | Tier 2 |
| N24 | 40 | 39/40 | 36 | 0 | **3.21%** (2.54%–4.00%) | **0.01%** (0.00%–0.03%) | 4.53% | Tier 2 |
| N85 | 30 | 29/30 | 6 | 0 | **59.51%** (48.25%–69.68%) | **6.18%** (3.79%–8.67%) | 71.86% | Tier 1 |

## Measurement card

- **Truth and selection:** 190 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: f7848e7cc8e27f84a6bccf339a0e9672cae31c0959a55f1a1729fb06851b1483`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.5` s, wall `836.0` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N16, N24 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L17, N15, N85 (`external-human-verified`).
