# ATH-MaaS/OvisOCR3 on extension pack `mc62-ov-r400-20261221` (L35, L52, L60, L61, L62, N42, N71)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc62-ov-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L35 | 40 | 40/40 | 0 | 0 | **96.12%** (95.68%–96.49%) | **89.85%** (88.76%–90.89%) | 96.12% | Tier 2 |
| L52 | 21 | 21/21 | 0 | 0 | **93.51%** (92.00%–95.05%) | **91.24%** (89.03%–93.27%) | 93.51% | Tier 2 |
| L60 | 28 | 28/28 | 0 | 0 | **89.44%** (87.86%–90.78%) | **66.10%** (63.02%–69.12%) | 89.44% | Tier 2 |
| L61 | 20 | 20/20 | 0 | 0 | **98.71%** (98.40%–99.01%) | **97.70%** (96.86%–98.38%) | 98.71% | Tier 2 |
| L62 | 22 | 22/22 | 0 | 0 | **98.50%** (97.44%–99.25%) | **99.02%** (98.58%–99.41%) | 98.50% | Tier 1 |
| N42 | 40 | 40/40 | 20 | 0 | **8.59%** (6.46%–10.79%) | **2.06%** (1.16%–3.14%) | 14.18% | Tier 1 |
| N71 | 20 | 20/20 | 5 | 0 | **19.05%** (12.65%–26.30%) | **6.41%** (0.03%–15.90%) | 25.25% | Tier 2 |

## Measurement card

- **Truth and selection:** 191 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 24cf75d638ba5b3a556fa0118e665798d78921f796f2ced0b8e260e18d1c71b0`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.8` s, wall `167.6` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L35, L52, L60, L61, N71 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L62, N42 (`external-human-verified`).
