# ATH-MaaS/OvisOCR3 on extension pack `mc47-ov-r300-r400-20261221` (L36, L53, L64, L68, N35, N49)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc47-ov-r300-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L36 | 24 | 24/24 | 0 | 0 | **97.39%** (97.03%–97.73%) | **87.70%** (86.07%–89.31%) | 97.39% | Tier 1 |
| L53 | 40 | 40/40 | 0 | 0 | **81.74%** (78.67%–84.53%) | **62.22%** (60.06%–64.48%) | 81.74% | Tier 2 |
| L64 | 40 | 40/40 | 13 | 0 | **44.84%** (35.06%–54.43%) | **25.91%** (19.60%–32.27%) | 64.61% | Tier 1 |
| L68 | 33 | 33/33 | 0 | 0 | **88.60%** (85.79%–90.94%) | **65.18%** (62.57%–67.67%) | 88.60% | Tier 1 |
| N35 | 40 | 40/40 | 34 | 0 | **1.41%** (0.78%–2.17%) | **0.10%** (0.00%–0.25%) | 4.99% | Tier 1 |
| N49 | 22 | 22/22 | 0 | 0 | **86.27%** (76.16%–95.34%) | **92.97%** (91.71%–94.10%) | 86.27% | Tier 1 |

## Measurement card

- **Truth and selection:** 199 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: fd3c2677c39ffed55518190b8735e60f556aecf2c679deb56bbcbf1ba038b5d7`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `41.1` s, wall `187.2` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L53 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L36, L64, L68, N35, N49 (`external-human-verified`).
