# ATH-MaaS/OvisOCR3 on extension pack `mc86-ov-r100-20261222` (L74, L81, N113, N114)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc86-ov-r100-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L74 | 40 | 40/40 | 0 | 0 | **93.41%** (92.97%–93.85%) | **86.21%** (84.69%–87.79%) | 93.41% | Tier 1 |
| L81 | 20 | 20/20 | 2 | 0 | **75.98%** (62.72%–86.75%) | **53.11%** (42.04%–62.87%) | 84.21% | Tier 1 |
| N113 | 34 | 34/34 | 32 | 0 | **3.86%** (2.29%–6.52%) | **0.50%** (0.17%–1.06%) | 27.14% | Tier 2 |
| N114 | 20 | 20/20 | 0 | 0 | **7.95%** (3.55%–12.88%) | **6.39%** (2.50%–10.84%) | 7.95% | Tier 1 |

## Measurement card

- **Truth and selection:** 114 frozen pages across 4 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: aba1fbb3283ec4140df73765a91d5cce7f86f70b1515ce56dbb8da3320ba0b2d`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `41.0` s, wall `123.9` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N113 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L74, L81, N114 (`external-human-verified`).
