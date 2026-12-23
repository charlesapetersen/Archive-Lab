# lightonai/LightOnOCR-3-4B on extension pack `mc26-lo-r300-20261220` (E13, E16, E2, L19, L58, N35)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc26-lo-r300-20261220-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E13 | 40 | 40/40 | 23 | 0 | **17.37%** (11.42%–23.71%) | **26.48%** (18.04%–35.40%) | 39.63% | Tier 1 |
| E16 | 40 | 32/40 | 8 | 0 | **24.55%** (20.24%–28.45%) | **45.19%** (36.57%–53.11%) | 23.85% | Tier 1 |
| E2 | 39 | 39/39 | 6 | 0 | **81.61%** (71.07%–91.01%) | **82.48%** (72.15%–91.69%) | 93.68% | Tier 1 |
| L19 | 40 | 28/40 | 3 | 0 | **17.92%** (13.56%–22.10%) | **18.25%** (13.60%–22.74%) | 19.21% | Tier 1 |
| L58 | 40 | 40/40 | 0 | 0 | **80.86%** (76.34%–84.32%) | **68.41%** (64.61%–71.70%) | 80.86% | Tier 1 |
| N35 | 40 | 40/40 | 14 | 0 | **4.57%** (3.70%–5.52%) | **0.55%** (0.19%–0.97%) | 5.58% | Tier 1 |

## Measurement card

- **Truth and selection:** 239 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: c9694c47c728fa28de176c393e039a030cffb60a3f11dc171862cae912e303b5`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.8` s, wall `1104.7` s; real API spend `$0`.
- **Tier-1 GT strata:** E13, E16, E2, L19, L58, N35 (`external-human-verified`).
