# dhchoi/bandit-ocr on extension pack `b204b-spec-bandit-n9-20261220` (N9)

Reader: `BANDIT OCR (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-b204b-spec-bandit-n9-20261220-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N9 | 40 | 40/40 | 11 | 0 | **24.05%** (19.92%–28.28%) | **41.48%** (35.40%–47.51%) | 30.21% | Tier 1 |

## Measurement card

- **Truth and selection:** 40 frozen pages across 1 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: d8bd96c0174b2adb48eaf7705aa6287b69ff2fc3a41283146de6edc9ad3b5cbe`).
- **Reader and settings:** `dhchoi/bandit-ocr` (revision `576c6217c9a6363703dd49fdbfda934b6a663bbc`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=24576`, `reduce=dots`, `prompt_sha256: 16ff71ac5d218f35e5b3db41240b6e70741498bc099db3fa922ce1ff972e3b2f`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `62.1` s, wall `88.8` s; real API spend `$0`.
- **Tier-1 GT strata:** N9 (`external-human-verified`).
