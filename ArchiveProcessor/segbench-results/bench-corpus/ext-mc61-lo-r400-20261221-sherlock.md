# lightonai/LightOnOCR-3-4B on extension pack `mc61-lo-r400-20261221` (L14, L20, L41, L44, L47, L63, N102)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc61-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L14 | 35 | 35/35 | 0 | 0 | **98.40%** (97.62%–99.00%) | **99.46%** (99.29%–99.59%) | 98.40% | Tier 1 |
| L20 | 20 | 20/20 | 0 | 0 | **93.73%** (91.61%–95.71%) | **95.32%** (94.20%–96.34%) | 93.73% | Tier 1 |
| L41 | 40 | 40/40 | 0 | 0 | **94.32%** (93.27%–95.30%) | **91.66%** (89.46%–93.51%) | 94.32% | Tier 1 |
| L44 | 21 | 21/21 | 0 | 0 | **91.35%** (88.71%–93.58%) | **79.91%** (75.19%–84.07%) | 91.35% | Tier 1 |
| L47 | 23 | 23/23 | 0 | 0 | **87.12%** (85.07%–89.05%) | **53.86%** (50.15%–57.44%) | 87.12% | Tier 1 |
| L63 | 40 | 40/40 | 0 | 0 | **64.93%** (56.81%–73.04%) | **97.00%** (96.44%–97.54%) | 64.93% | Tier 1 |
| N102 | 25 | 25/25 | 0 | 0 | **91.68%** (86.57%–94.49%) | **77.70%** (70.44%–82.16%) | 91.68% | Tier 2 |

## Measurement card

- **Truth and selection:** 204 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: c08763d5086b90310386088bea95886d76c2aac37a410cbb0c5833ada74cbdff`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.3` s, wall `205.5` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N102 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L14, L20, L41, L44, L47, L63 (`external-human-verified`).
