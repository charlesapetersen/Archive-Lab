# yuta1984/honkoku-ocr on extension pack `mc145-honkoku-ocr-r200-20261224` (N236)

Reader: `Honkoku-OCR (Colab T4)` · Runtime: `Google Colab T4, vLLM None, torch 2.14.1+cu130, transformers 5.24.1` · [Aggregate data](ext-mc145-honkoku-ocr-r200-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N236 | 40 | 40/40 | 0 | 0 | **85.37%** (80.53%–89.24%) | **88.69%** (85.02%–91.62%) | 85.37% | Tier 1 |

## Measurement card

- **Truth and selection:** 40 frozen pages across 1 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 179d0ec4bec21d172ab5ae5ba154eb2d3fbf125d5745e2e0d049448d30fed046`).
- **Reader and settings:** `yuta1984/honkoku-ocr` (revision `b0bc83884980826b884a2cfde5ca4275b7d911db`), adapter `honkoku`, greedy `False`, `max_new_tokens=0`, `max_model_len=2048`, `reduce=honkoku-rtmdet-lines`, `prompt_sha256: 9a6a9e4d52b7e05c341a31eb888f33d944096bdc5601857950c4aa45d778a608`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM None, torch 2.14.1+cu130, transformers 5.24.1; load `31.233` s, wall `254.594` s; real API spend `$0`.
- **Tier-1 GT strata:** N236 (`external-human-verified`).
- **Run recovery:** Retrieved all 40 replies from the existing T4 High-RAM session after the original result transfer timed out. The run consumed 0.31 Colab compute units. Honkoku-OCR training-set overlap with this draw has not been established.
