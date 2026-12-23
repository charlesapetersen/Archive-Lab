# lightonai/LightOnOCR-3-4B on extension pack `mc93-lo-r400-20261222` (L79, L82)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc93-lo-r400-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L79 | 20 | 20/20 | 0 | 0 | **96.06%** (95.08%–96.92%) | **93.51%** (92.48%–94.55%) | 96.06% | Tier 1 |
| L82 | 20 | 20/20 | 0 | 0 | **94.58%** (92.77%–96.35%) | **95.65%** (94.11%–96.97%) | 94.58% | Tier 1 |

## Measurement card

- **Truth and selection:** 40 frozen pages across 2 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: ad8dc305cde172af5fa1e011dde3607ddc0af1b71d320147b9fcd0de99e5a13b`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.7` s, wall `156.4` s; real API spend `$0`.
- **Tier-1 GT strata:** L79, L82 (`external-human-verified`).
