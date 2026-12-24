# ATH-MaaS/OvisOCR3 on extension pack `mc44-ov-r300-20261221` (L17, N45, N58, N62, N89)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc44-ov-r300-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L17 | 40 | 40/40 | 40 | 0 | **24.83%** (22.36%–27.31%) | **7.33%** (5.85%–8.96%) | 0.00% | Tier 1 |
| N45 | 40 | 40/40 | 24 | 0 | **9.74%** (7.03%–12.57%) | **0.56%** (0.34%–0.83%) | 20.23% | Tier 1 |
| N58 | 40 | 40/40 | 0 | 0 | **65.91%** (62.70%–68.64%) | **20.95%** (18.11%–23.73%) | 65.91% | Tier 1 |
| N62 | 40 | 40/40 | 0 | 0 | **61.58%** (60.26%–62.95%) | **10.18%** (8.35%–12.04%) | 61.58% | Tier 1 |
| N89 | 40 | 40/40 | 0 | 0 | **88.91%** (88.32%–89.47%) | **68.80%** (67.33%–70.26%) | 88.91% | Tier 1 |

## Measurement card

- **Truth and selection:** 200 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 929f572bc57fccddb0b6991973c8d24ac3be41a78caa4ac9b51f0315cf82bc51`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=32768`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.9` s, wall `407.4` s; real API spend `$0`.
- **Tier-1 GT strata:** L17, N45, N58, N62, N89 (`external-human-verified`).
