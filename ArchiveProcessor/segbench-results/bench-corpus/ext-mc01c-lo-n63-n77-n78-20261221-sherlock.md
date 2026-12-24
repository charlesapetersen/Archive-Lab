# lightonai/LightOnOCR-3-4B on extension pack `mc01c-lo-n63-n77-n78-20261221` (N63, N77, N78)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc01c-lo-n63-n77-n78-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N63 | 28 | 28/28 | 19 | 0 | **25.78%** (15.77%–36.46%) | **18.57%** (12.34%–25.39%) | 65.14% | Tier 1 |
| N77 | 20 | 20/20 | 7 | 0 | **16.80%** (11.98%–21.48%) | **0.20%** (0.00%–0.50%) | 24.27% | Tier 1 |
| N78 | 40 | 40/40 | 40 | 0 | **18.60%** (16.49%–20.65%) | **17.72%** (15.39%–20.05%) | 0.00% | Tier 1 |

## Measurement card

- **Truth and selection:** 88 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 01ac5322025c20d8a55ff428acadfd1ca48751cbbd9dc16b50e275d2d0a09abf`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.3` s, wall `386.6` s; real API spend `$0`.
- **Tier-1 GT strata:** N63, N77, N78 (`external-human-verified`).
