# lightonai/LightOnOCR-3-4B on extension pack `mc39-lo-r300-20261220` (L62, L64, N96, N98)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc39-lo-r300-20261220-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L62 | 22 | 22/22 | 0 | 0 | **97.48%** (96.40%–98.27%) | **98.88%** (98.63%–99.11%) | 97.48% | Tier 1 |
| L64 | 40 | 40/40 | 4 | 0 | **72.62%** (64.14%–79.77%) | **56.03%** (48.87%–62.27%) | 80.29% | Tier 1 |
| N96 | 24 | 5/24 | 2 | 0 | **0.64%** (0.14%–1.31%) | **0.01%** (0.00%–0.02%) | 0.52% | Tier 1 |
| N98 | 40 | 40/40 | 0 | 0 | **98.94%** (98.59%–99.25%) | **96.46%** (95.60%–97.29%) | 98.94% | Tier 2 |

## Measurement card

- **Truth and selection:** 126 frozen pages across 4 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: c2597ee4202db737d166c7e89c40794912c7672b4c9d7f243f4b16ce1f25c03c`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.5` s, wall `238.9` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N98 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L62, L64, N96 (`external-human-verified`).
