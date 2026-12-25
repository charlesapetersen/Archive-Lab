# yuta1984/honkoku-ocr on extension pack `n329-honkoku-ocr-r200-20261225b` (N329)

Reader: `Honkoku-OCR (Colab T4)` · Runtime: `Google Colab T4, vLLM None, torch 2.14.1+cu130, transformers 5.24.1` · [Aggregate data](ext-n329-honkoku-ocr-r200-20261225b.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N329 | 12 | 12/12 | 0 | 0 | **18.21%** (11.42%–29.29%) | **81.90%** (72.62%–89.74%) | 18.21% | Tier 1 |

## Measurement card

- **Truth and selection:** 12 frozen pages across 1 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: ca95d574ecbc4a942319dc3f5f751902daa6d73b8bf0ce262b0a5236e1cf735d`).
- **Reader and settings:** `yuta1984/honkoku-ocr` (revision `b0bc83884980826b884a2cfde5ca4275b7d911db`), adapter `honkoku`, greedy `False`, `max_new_tokens=0`, `max_model_len=2048`, `reduce=honkoku-rtmdet-lines`, `prompt_sha256: 9a6a9e4d52b7e05c341a31eb888f33d944096bdc5601857950c4aa45d778a608`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM None, torch 2.14.1+cu130, transformers 5.24.1; load `28.37` s, wall `241.675` s; real API spend `$0`.
- **Tier-1 GT strata:** N329 (`external-human-verified`).
