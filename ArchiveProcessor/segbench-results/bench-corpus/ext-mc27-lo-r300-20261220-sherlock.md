# lightonai/LightOnOCR-3-4B on extension pack `mc27-lo-r300-20261220` (L27, N23, N29, N31, N9, N92)

Reader: `LightOnOCR-3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc27-lo-r300-20261220-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L27 | 40 | 40/40 | 0 | 0 | **99.42%** (99.06%–99.67%) | **99.04%** (98.85%–99.21%) | 99.42% | Tier 2 |
| N23 | 37 | 37/37 | 2 | 0 | **75.37%** (68.56%–80.54%) | **20.08%** (16.32%–24.19%) | 79.65% | Tier 2 |
| N29 | 40 | 40/40 | 25 | 0 | **8.76%** (6.03%–11.63%) | **0.12%** (0.00%–0.34%) | 19.93% | Tier 1 |
| N31 | 40 | 36/40 | 31 | 0 | **3.71%** (2.50%–5.12%) | **0.69%** (0.00%–1.67%) | 7.56% | Tier 1 |
| N9 | 40 | 40/40 | 3 | 0 | **37.27%** (27.36%–47.49%) | **50.06%** (38.67%–61.21%) | 40.25% | Tier 1 |
| N92 | 40 | 40/40 | 0 | 0 | **97.33%** (95.34%–98.51%) | **96.78%** (95.45%–97.75%) | 97.33% | Tier 2 |

## Measurement card

- **Truth and selection:** 237 frozen pages across 6 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: e0c1525e57c73853c2b6cc2cb315887d82a2e3d7fc009de5965ac648757637ee`).
- **Reader and settings:** `lightonai/LightOnOCR-3-4B` (revision `b71010f095dc3735de7ee6b9969bff8f8f50b39a`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `50.4` s, wall `883.7` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L27, N23, N92 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N29, N31, N9 (`external-human-verified`).
