# lightonai/LightOnOCR-3-4B on extension pack `mc90-lo-r400-20261222` (L76, L78, L80, L81, N83)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc90-lo-r400-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L76 | 40 | 40/40 | 0 | 0 | **91.04%** (89.67%–92.16%) | **70.15%** (68.10%–72.13%) | 91.04% | Tier 1 |
| L78 | 22 | 22/22 | 0 | 0 | **76.93%** (69.72%–83.23%) | **78.47%** (75.15%–81.65%) | 76.93% | Tier 1 |
| L80 | 40 | 40/40 | 0 | 0 | **94.87%** (91.81%–96.64%) | **92.68%** (92.15%–93.18%) | 94.87% | Tier 2 |
| L81 | 20 | 20/20 | 0 | 0 | **87.81%** (84.26%–90.96%) | **65.09%** (58.20%–71.28%) | 87.81% | Tier 1 |
| N83 | 23 | 23/23 | 8 | 0 | **17.39%** (11.55%–23.17%) | **1.99%** (0.93%–3.25%) | 26.22% | Tier 1 |

## Measurement card

- **Truth and selection:** 145 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 45b367bba7e9c76ca87da11d72531f732c5a84cc190a0d4ff7b2c8e747b5272d`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.1` s, wall `275.5` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L80 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L76, L78, L81, N83 (`external-human-verified`).
