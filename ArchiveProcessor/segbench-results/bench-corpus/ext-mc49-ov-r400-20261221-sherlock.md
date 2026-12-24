# ATH-MaaS/OvisOCR3 on extension pack `mc49-ov-r400-20261221` (N44, N57, N63, N64, N69, N7, N8, N95)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc49-ov-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N44 | 40 | 40/40 | 0 | 0 | **69.37%** (62.51%–76.20%) | **81.79%** (77.59%–85.00%) | 69.37% | Tier 1 |
| N57 | 21 | 21/21 | 9 | 0 | **2.66%** (1.53%–3.89%) | **0.00%** (0.00%–0.00%) | 4.37% | Tier 1 |
| N63 | 28 | 23/28 | 21 | 5 | **6.97%** (3.07%–12.18%) | **1.59%** (0.66%–2.83%) | 49.84% | Tier 1 |
| N64 | 20 | 20/20 | 13 | 0 | **3.67%** (1.74%–6.39%) | **0.02%** (0.00%–0.07%) | 6.60% | Tier 1 |
| N69 | 20 | 20/20 | 11 | 0 | **19.98%** (15.37%–25.57%) | **6.26%** (3.26%–9.56%) | 30.39% | Tier 1 |
| N7 | 23 | 23/23 | 0 | 0 | **92.83%** (91.95%–93.65%) | **96.91%** (96.32%–97.48%) | 92.83% | Tier 2 |
| N8 | 37 | 37/37 | 14 | 0 | **40.70%** (29.97%–51.68%) | **13.70%** (9.22%–18.28%) | 60.92% | Tier 1 |
| N95 | 23 | 23/23 | 7 | 0 | **13.50%** (8.99%–18.31%) | **1.44%** (0.55%–2.48%) | 17.93% | Tier 1 |

## Measurement card

- **Truth and selection:** 212 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: d2628d32b665e98ae392f3d2ddb096e69d199dddfad5ec2c31cdd0df58982e0f`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `41.0` s, wall `795.2` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N7 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N44, N57, N63, N64, N69, N8, N95 (`external-human-verified`).
