# lightonai/LightOnOCR-3-4B on extension pack `mc41-lo-r100-20261221` (N100, N30, N33, N94, N95)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc41-lo-r100-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N100 | 40 | 40/40 | 0 | 0 | **95.22%** (94.96%–95.47%) | **77.42%** (76.14%–78.63%) | 95.22% | Tier 2 |
| N30 | 40 | 40/40 | 32 | 0 | **4.29%** (2.93%–5.90%) | **0.00%** (0.00%–0.00%) | 11.63% | Tier 1 |
| N33 | 40 | 40/40 | 1 | 0 | **78.01%** (69.95%–84.91%) | **62.14%** (52.70%–70.45%) | 79.93% | Tier 1 |
| N94 | 40 | 6/40 | 1 | 0 | **0.13%** (0.02%–0.29%) | **0.00%** (0.00%–0.00%) | 0.13% | Tier 1 |
| N95 | 23 | 23/23 | 6 | 0 | **21.45%** (16.24%–26.51%) | **3.12%** (1.69%–4.72%) | 27.06% | Tier 1 |

## Measurement card

- **Truth and selection:** 183 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 7c722e46ab714c3ebd3f40d168e889f3ee6d398bdf0c82764f77ca40bc11aff8`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.5` s, wall `565.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N100 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N30, N33, N94, N95 (`external-human-verified`).
