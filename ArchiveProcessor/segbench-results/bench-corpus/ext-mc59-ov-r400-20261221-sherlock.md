# ATH-MaaS/OvisOCR3 on extension pack `mc59-ov-r400-20261221` (N100, N22, N30, N31, N67, N9)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc59-ov-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N100 | 40 | 40/40 | 0 | 0 | **93.55%** (93.20%–93.93%) | **72.38%** (70.76%–73.95%) | 93.55% | Tier 2 |
| N22 | 40 | 40/40 | 0 | 0 | **28.27%** (27.80%–28.73%) | **0.08%** (0.00%–0.19%) | 28.27% | Tier 1 |
| N30 | 40 | 40/40 | 26 | 0 | **2.57%** (2.04%–3.09%) | **0.00%** (0.00%–0.00%) | 2.31% | Tier 1 |
| N31 | 40 | 40/40 | 28 | 0 | **3.00%** (1.98%–4.41%) | **0.85%** (0.00%–2.17%) | 5.07% | Tier 1 |
| N67 | 20 | 20/20 | 20 | 0 | **0.26%** (0.16%–0.35%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |
| N9 | 40 | 40/40 | 8 | 0 | **42.34%** (32.31%–52.56%) | **58.05%** (46.53%–69.00%) | 52.84% | Tier 1 |

## Measurement card

- **Truth and selection:** 220 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 528ac6f464063ea055d0a34e8ab330ef8ce5c3367f41e599a834dfe8bd39b9bb`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.9` s, wall `300.5` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N100 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N22, N30, N31, N67, N9 (`external-human-verified`).
