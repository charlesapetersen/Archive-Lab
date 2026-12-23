# ATH-MaaS/OvisOCR3 on extension pack `mc70-ov-r300-20261221` (L19, L69, L70, L71, N102, N103)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc70-ov-r300-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L19 | 40 | 40/40 | 28 | 0 | **9.74%** (6.29%–13.45%) | **8.39%** (5.06%–12.05%) | 26.93% | Tier 1 |
| L69 | 24 | 22/24 | 7 | 2 | **54.59%** (39.60%–68.85%) | **45.21%** (32.91%–57.14%) | 82.19% | Tier 1 |
| L70 | 24 | 24/24 | 0 | 0 | **99.34%** (99.08%–99.57%) | **99.37%** (99.15%–99.57%) | 99.34% | Tier 2 |
| L71 | 33 | 25/33 | 23 | 8 | **6.82%** (3.46%–11.03%) | **3.92%** (2.13%–6.07%) | 32.06% | Tier 1 |
| N102 | 25 | 25/25 | 0 | 0 | **92.82%** (92.34%–93.27%) | **77.17%** (76.01%–78.31%) | 92.82% | Tier 2 |
| N103 | 30 | 24/30 | 22 | 6 | **5.62%** (2.95%–8.65%) | **0.50%** (0.19%–0.99%) | 0.78% | Tier 1 |

## Measurement card

- **Truth and selection:** 176 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 7698b1654158a5b55a49a3bb298dc7fa79826df08cd47814b118a52c3b143740`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.8` s, wall `399.2` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L70, N102 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L19, L69, L71, N103 (`external-human-verified`).
