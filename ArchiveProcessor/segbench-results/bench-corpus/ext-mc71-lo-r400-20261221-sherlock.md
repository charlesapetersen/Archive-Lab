# lightonai/LightOnOCR-3-4B on extension pack `mc71-lo-r400-20261221` (L70, L71, N103, N37, N45)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc71-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L70 | 24 | 24/24 | 0 | 0 | **98.84%** (98.37%–99.22%) | **99.30%** (99.04%–99.51%) | 98.84% | Tier 2 |
| L71 | 33 | 33/33 | 28 | 0 | **23.97%** (16.07%–32.93%) | **23.52%** (17.70%–29.99%) | 79.32% | Tier 1 |
| N103 | 30 | 30/30 | 30 | 0 | **12.62%** (7.18%–18.77%) | **3.18%** (1.92%–4.74%) | 0.00% | Tier 1 |
| N37 | 40 | 40/40 | 0 | 0 | **0.24%** (0.23%–0.24%) | **0.00%** (0.00%–0.00%) | 0.24% | Tier 2 |
| N45 | 40 | 40/40 | 40 | 0 | **5.21%** (4.57%–5.93%) | **0.08%** (0.00%–0.19%) | 0.00% | Tier 1 |

## Measurement card

- **Truth and selection:** 167 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 65d90c72042f8746134c327d1f14f1dc87c1bd45af248ce708fd9433d7a6fafe`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.4` s, wall `530.0` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L70, N37 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L71, N103, N45 (`external-human-verified`).
