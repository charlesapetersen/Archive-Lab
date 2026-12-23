# ATH-MaaS/OvisOCR3 on extension pack `mc29-ov-r300-20261220` (L14, L38, N16, N34, N94)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc29-ov-r300-20261220-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L14 | 35 | 35/35 | 0 | 0 | **97.56%** (97.14%–97.94%) | **99.01%** (98.85%–99.15%) | 97.56% | Tier 1 |
| L38 | 40 | 40/40 | 0 | 0 | **94.45%** (93.07%–95.53%) | **82.69%** (80.87%–84.37%) | 94.45% | Tier 1 |
| N16 | 40 | 40/40 | 34 | 0 | **2.53%** (1.59%–3.64%) | **0.00%** (0.00%–0.00%) | 9.14% | Tier 2 |
| N34 | 40 | 40/40 | 0 | 0 | **97.50%** (97.40%–97.62%) | **96.00%** (95.69%–96.30%) | 97.50% | Tier 1 |
| N94 | 40 | 40/40 | 34 | 0 | **0.24%** (0.10%–0.42%) | **0.00%** (0.00%–0.00%) | 1.23% | Tier 1 |

## Measurement card

- **Truth and selection:** 195 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 1fa89eb7fc18e0169056f15c09f3cf1cdfa70547f1b0a76838c1160a18bce2b4`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.8` s, wall `257.1` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N16 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L14, L38, N34, N94 (`external-human-verified`).
