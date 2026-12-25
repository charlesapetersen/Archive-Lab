# yuta1984/honkoku-ocr on extension pack `mc140-honkoku-ocr-r200-20261224c` (N175, N178, N196, N198, N200)

Reader: `Honkoku-OCR (Colab T4)` · Runtime: `Google Colab T4, vLLM None, torch 2.14.1+cu130, transformers 5.24.1` · [Aggregate data](ext-mc140-honkoku-ocr-r200-20261224c.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N175 | 10 | 10/10 | 0 | 0 | **8.22%** (7.65%–8.76%) | **64.40%** (54.12%–71.82%) | 8.22% | Tier 1 |
| N178 | 10 | 10/10 | 0 | 0 | **27.41%** (12.50%–43.26%) | **61.69%** (51.42%–70.83%) | 27.41% | Tier 1 |
| N196 | 35 | 35/35 | 0 | 0 | **62.22%** (55.99%–68.00%) | **72.70%** (68.31%–76.76%) | 62.22% | Tier 1 |
| N198 | 13 | 13/13 | 0 | 0 | **68.39%** (60.43%–76.11%) | **81.95%** (77.37%–86.44%) | 68.39% | Tier 1 |
| N200 | 30 | 30/30 | 0 | 0 | **38.63%** (35.69%–41.44%) | **56.79%** (53.36%–59.72%) | 38.63% | Tier 1 |

## Measurement card

- **Truth and selection:** 98 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 349c0bdb738a601e4107a271d73974cc3cf9642789d5ab65885171a3e1d90dfb`).
- **Reader and settings:** `yuta1984/honkoku-ocr` (revision `b0bc83884980826b884a2cfde5ca4275b7d911db`), adapter `honkoku`, greedy `False`, `max_new_tokens=0`, `max_model_len=2048`, `reduce=honkoku-rtmdet-lines`, `prompt_sha256: 9a6a9e4d52b7e05c341a31eb888f33d944096bdc5601857950c4aa45d778a608`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM None, torch 2.14.1+cu130, transformers 5.24.1; load `25.219` s, wall `680.222` s; real API spend `$0`.
- **Tier-1 GT strata:** N175, N178, N196, N198, N200 (`external-human-verified`).
