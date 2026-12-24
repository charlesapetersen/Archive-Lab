# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc32-paddle-r400-20261220` (E7, E9, L13)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc32-paddle-r400-20261220-remaining.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E7 | 33 | 33/33 | 0 | 0 | **91.73%** (89.13%–93.66%) | **73.44%** (72.25%–74.66%) | 91.73% | Tier 1 |
| E9 | 35 | 35/35 | 31 | 0 | **7.49%** (3.71%–12.76%) | **3.17%** (0.00%–8.16%) | 35.87% | Tier 1 |
| L13 | 35 | 35/35 | 3 | 0 | **88.37%** (78.77%–96.33%) | **86.39%** (77.08%–94.02%) | 96.22% | Tier 1 |

## Measurement card

- **Truth and selection:** 103 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: c21d7f0b1091c39ccb2c1260cffb6372519668a7cfb0a5e929cb3710dbb19d44`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `80.0` s, wall `1103.3` s; real API spend `$0`.
- **Tier-1 GT strata:** E7, E9, L13 (`external-human-verified`).

The load and wall times describe the full Colab pack. The table covers the remaining scored strata from that pack.
