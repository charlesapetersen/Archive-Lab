# ATH-MaaS/OvisOCR3 on extension pack `mc54-ov-r400-20261221` (E11, L27, L49, N101, N20, N23, N96)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc54-ov-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E11 | 40 | 40/40 | 33 | 0 | **9.08%** (7.32%–11.09%) | **0.46%** (0.24%–0.72%) | 14.44% | Tier 1 |
| L27 | 40 | 40/40 | 0 | 0 | **98.24%** (97.84%–98.59%) | **93.99%** (93.07%–94.91%) | 98.24% | Tier 2 |
| L49 | 20 | 20/20 | 2 | 0 | **70.95%** (60.44%–81.05%) | **68.47%** (60.41%–75.51%) | 74.19% | Tier 1 |
| N101 | 21 | 15/21 | 15 | 6 | **2.19%** (1.33%–3.14%) | **0.07%** (0.00%–0.20%) | 0.00% | Tier 1 |
| N20 | 36 | 36/36 | 20 | 0 | **26.88%** (17.91%–35.96%) | **46.86%** (36.68%–56.37%) | 55.74% | Tier 2 |
| N23 | 37 | 37/37 | 0 | 0 | **87.61%** (86.58%–88.50%) | **26.71%** (22.97%–30.65%) | 87.61% | Tier 2 |
| N96 | 24 | 21/24 | 13 | 3 | **3.40%** (1.86%–5.15%) | **0.00%** (0.00%–0.00%) | 5.94% | Tier 1 |

## Measurement card

- **Truth and selection:** 218 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: e886dda7ee61e93327370c87a2b52493b5f4db51f6ad23e999052af5361b3602`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `164.9` s, wall `645.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L27, N20, N23 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** E11, L49, N101, N96 (`external-human-verified`).
