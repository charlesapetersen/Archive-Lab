# altslate/indic-ocr-0.9b on extension pack `n443-indic-ocr-09b-r200-20261226b` (N443)

Reader: `IndicOCR-0.9B (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-n443-indic-ocr-09b-r200-20261226b.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N443 | 12 | 12/12 | 0 | 0 | **72.27%** (61.00%–82.30%) | **80.98%** (77.14%–84.53%) | 72.27% | Tier 2 |

## Measurement card

- **Truth and selection:** 12 frozen pages across 1 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: a522d5d987d80d9bb3f0fb61763de2721a7c7d53f7ddd15a33c8c54408c0d8ad`).
- **Reader and settings:** `altslate/indic-ocr-0.9b` (revision `a163620cbcf9e97a8cbc07f84e4b8ee50c82b401`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `155.7` s, wall `16.9` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N443 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
