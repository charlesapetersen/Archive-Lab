# ATH-MaaS/OvisOCR3 on extension pack `mc60-ov-r400-20261221` (L34, N56, N91, N92, N98)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc60-ov-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L34 | 40 | 40/40 | 9 | 0 | **23.14%** (19.71%–26.33%) | **26.56%** (21.48%–31.57%) | 28.55% | Tier 1 |
| N56 | 40 | 31/40 | 19 | 9 | **24.12%** (15.37%–33.56%) | **17.06%** (11.13%–23.58%) | 63.71% | Tier 1 |
| N91 | 34 | 34/34 | 0 | 0 | **92.70%** (92.18%–93.22%) | **71.79%** (69.96%–73.57%) | 92.70% | Tier 1 |
| N92 | 40 | 40/40 | 0 | 0 | **96.67%** (96.35%–96.99%) | **91.36%** (90.24%–92.46%) | 96.67% | Tier 2 |
| N98 | 40 | 40/40 | 0 | 0 | **97.40%** (97.20%–97.61%) | **88.55%** (87.55%–89.57%) | 97.40% | Tier 2 |

## Measurement card

- **Truth and selection:** 194 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: e5053fc3c5c617f9d18a971b5d014afac35358ec00079325550d63da69a05497`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `41.0` s, wall `136.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N92, N98 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L34, N56, N91 (`external-human-verified`).
