# ATH-MaaS/OvisOCR3 on extension pack `mc18-ov-n86-n88-l55-l56-20261219` (L55, L56, N86, N87, N88)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc18-ov-n86-n88-l55-l56-20261219-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L55 | 40 | 40/40 | 0 | 0 | **98.28%** (97.67%–98.84%) | **96.48%** (95.54%–97.33%) | 98.28% | Tier 2 |
| L56 | 23 | 23/23 | 1 | 0 | **91.74%** (82.59%–97.44%) | **94.52%** (87.16%–98.40%) | 95.66% | Tier 2 |
| N86 | 40 | 40/40 | 36 | 0 | **3.98%** (3.64%–4.32%) | **0.54%** (0.27%–0.87%) | 4.82% | Tier 1 |
| N87 | 21 | 21/21 | 10 | 0 | **7.62%** (3.86%–12.06%) | **0.13%** (0.00%–0.40%) | 13.63% | Tier 1 |
| N88 | 38 | 38/38 | 0 | 0 | **98.61%** (98.45%–98.78%) | **93.23%** (92.36%–94.16%) | 98.61% | Tier 1 |

## Measurement card

- **Truth and selection:** 162 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 2d340b7bb031cfe3313d5b6a68e8dd1feba76f54934dbfabd7f9777bb818467a`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.9` s, wall `200.5` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L55, L56 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N86, N87, N88 (`external-human-verified`).
