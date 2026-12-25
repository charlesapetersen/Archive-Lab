# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc143-paddle-r100-auto-20261224` (N238, N254, N256)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc143-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N238 | 16 | 16/16 | 0 | 0 | **60.88%** (56.14%–65.27%) | **19.96%** (15.24%–25.15%) | 60.88% | Tier 1 |
| N254 | 25 | 19/25 | 6 | 0 | **0.23%** (0.00%–0.58%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |
| N256 | 11 | 11/11 | 3 | 0 | **34.76%** (23.91%–44.68%) | **7.45%** (4.44%–10.28%) | 45.16% | Tier 1 |

## Measurement card

- **Truth and selection:** 52 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 636469309a29aa7f73c56e8869c77f3ed945762cbc3d4cbb1ed29cb75989d54e`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `155.6` s, wall `303.0` s; real API spend `$0`.
- **Tier-1 GT strata:** N238, N254, N256 (`external-human-verified`).
