# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc33-paddle-r400-20261220` (E16, L10, N33)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc33-paddle-r400-20261220-remaining.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E16 | 40 | 40/40 | 40 | 0 | **19.36%** (16.88%–21.72%) | **1.22%** (0.85%–1.62%) | 0.00% | Tier 1 |
| L10 | 40 | 40/40 | 0 | 0 | **96.32%** (95.70%–96.93%) | **89.77%** (87.90%–91.54%) | 96.32% | Tier 1 |
| N33 | 40 | 40/40 | 29 | 0 | **7.96%** (5.21%–11.04%) | **0.00%** (0.00%–0.00%) | 21.53% | Tier 1 |

## Measurement card

- **Truth and selection:** 120 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: b6b8342d94fc71654eddc3f8f100a6ec7a96789b79a404d146c4965d12774968`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `80.4` s, wall `1785.4` s; real API spend `$0`.
- **Tier-1 GT strata:** E16, L10, N33 (`external-human-verified`).

The load and wall times describe the full Colab pack. The table covers the remaining scored strata from that pack.
