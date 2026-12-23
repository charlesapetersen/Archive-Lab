# lightonai/LightOnOCR-3-4B on extension pack `mc14-lo-r400-20261219` (N39, N51, N59, N64, N65, N66, N69, N72, N80, N81)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc14-lo-r400-20261219-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N39 | 40 | 40/40 | 0 | 0 | **92.35%** (86.32%–97.02%) | **90.59%** (86.07%–94.02%) | 92.35% | Tier 2 |
| N51 | 22 | 22/22 | 13 | 0 | **18.68%** (9.42%–29.24%) | **4.82%** (1.25%–9.11%) | 39.60% | Tier 1 |
| N59 | 21 | 21/21 | 3 | 0 | **27.31%** (20.17%–34.97%) | **10.47%** (6.99%–14.63%) | 31.70% | Tier 1 |
| N64 | 20 | 20/20 | 7 | 0 | **32.67%** (21.11%–44.51%) | **12.94%** (7.57%–18.69%) | 48.60% | Tier 1 |
| N65 | 21 | 21/21 | 0 | 0 | **62.09%** (48.43%–74.66%) | **78.98%** (73.58%–84.47%) | 62.09% | Tier 1 |
| N66 | 38 | 38/38 | 0 | 0 | **97.45%** (96.61%–98.20%) | **92.11%** (89.80%–94.22%) | 97.45% | Tier 1 |
| N69 | 20 | 20/20 | 1 | 0 | **63.58%** (57.38%–67.70%) | **32.53%** (28.08%–35.97%) | 66.20% | Tier 1 |
| N72 | 39 | 39/39 | 0 | 0 | **98.06%** (97.84%–98.26%) | **96.17%** (95.55%–96.73%) | 98.06% | Tier 1 |
| N80 | 28 | 26/28 | 0 | 0 | **91.74%** (81.13%–99.04%) | **88.32%** (77.92%–96.48%) | 91.74% | Tier 1 |
| N81 | 40 | 40/40 | 0 | 0 | **76.19%** (69.76%–81.52%) | **47.55%** (41.19%–52.94%) | 76.19% | Tier 1 |

## Measurement card

- **Truth and selection:** 289 frozen pages across 10 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 6e8b76a3acc462d7c2002b831c96136158446c7be53869179a1dfde16ad9d24e`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.4` s, wall `720.1` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N39 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N51, N59, N64, N65, N66, N69, N72, N80, N81 (`external-human-verified`).
