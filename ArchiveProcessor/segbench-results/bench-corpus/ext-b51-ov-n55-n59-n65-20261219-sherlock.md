# ATH-MaaS/OvisOCR3 on extension pack `b51-ov-n55-n59-n65-20261219` (N55, N59, N65)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-b51-ov-n55-n59-n65-20261219-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N55 | 22 | 22/22 | 14 | 0 | **3.10%** (2.13%–4.09%) | **0.46%** (0.19%–0.76%) | 0.72% | Tier 1 |
| N59 | 21 | 21/21 | 10 | 0 | **5.84%** (1.34%–12.75%) | **1.54%** (0.01%–4.42%) | 9.95% | Tier 1 |
| N65 | 21 | 21/21 | 0 | 0 | **65.74%** (52.58%–77.95%) | **80.72%** (75.43%–86.03%) | 65.74% | Tier 1 |

## Measurement card

- **Truth and selection:** 64 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 11197b49770217cce8fc40189f5962946dea126c4e277ebf8d63da7dc8bcd981`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `116.1` s, wall `248.2` s; real API spend `$0`.
- **Tier-1 GT strata:** N55, N59, N65 (`external-human-verified`).
