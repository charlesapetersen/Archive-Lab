# ATH-MaaS/OvisOCR3 on extension pack `mc82-ov-r300-20261222` (L59, L73, L76, L78, N106)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc82-ov-r300-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L59 | 40 | 30/40 | 30 | 10 | **4.47%** (1.02%–8.85%) | **6.11%** (1.75%–11.73%) | 0.00% | Tier 1 |
| L73 | 34 | 34/34 | 1 | 0 | **82.05%** (76.62%–85.90%) | **50.76%** (45.98%–55.08%) | 84.16% | Tier 1 |
| L76 | 40 | 40/40 | 0 | 0 | **84.39%** (82.94%–85.54%) | **45.88%** (43.40%–48.55%) | 84.39% | Tier 1 |
| L78 | 22 | 22/22 | 0 | 0 | **82.83%** (79.05%–86.15%) | **80.17%** (77.23%–82.86%) | 82.83% | Tier 1 |
| N106 | 40 | 40/40 | 0 | 0 | **90.91%** (90.41%–91.38%) | **64.76%** (63.30%–66.20%) | 90.91% | Tier 2 |

## Measurement card

- **Truth and selection:** 176 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 63859b359c65f1008b764911fe1b23047fec2c2fc70c9917d58cd49d82a0410e`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.9` s, wall `137.9` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N106 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L59, L73, L76, L78 (`external-human-verified`).
