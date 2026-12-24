# lightonai/LightOnOCR-3-4B on extension pack `mc53-lo-r400-20261221` (E17, L39, L40, N73, N93)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc53-lo-r400-20261221-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E17 | 40 | 40/40 | 0 | 0 | **99.68%** (99.60%–99.75%) | **98.31%** (97.86%–98.71%) | 99.68% | Tier 2 |
| L39 | 30 | 30/30 | 0 | 0 | **90.00%** (87.11%–92.62%) | **80.91%** (78.95%–82.69%) | 90.00% | Tier 1 |
| L40 | 32 | 32/32 | 0 | 0 | **96.67%** (95.51%–97.66%) | **91.26%** (90.12%–92.43%) | 96.67% | Tier 1 |
| N73 | 40 | 40/40 | 40 | 0 | **15.04%** (13.42%–16.65%) | **2.91%** (2.21%–3.65%) | 0.00% | Tier 1 |
| N93 | 40 | 32/40 | 1 | 0 | **3.13%** (2.16%–4.16%) | **0.00%** (0.00%–0.00%) | 3.20% | Tier 1 |

## Measurement card

- **Truth and selection:** 182 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 8029f837453df9594fe786850536fda6c22bcf61399e8c6c9a232ce7e5f37413`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.6` s, wall `435.0` s; real API spend `$0`.
- **Tier-2 GT disclosure:** E17 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L39, L40, N73, N93 (`external-human-verified`).
