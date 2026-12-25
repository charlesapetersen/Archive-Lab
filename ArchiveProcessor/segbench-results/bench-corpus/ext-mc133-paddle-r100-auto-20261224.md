# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc133-paddle-r100-auto-20261224` (L153, N208, N209, N211, N212, N213, N214, N217)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc133-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L153 | 40 | 40/40 | 3 | 0 | **56.65%** (50.89%–61.68%) | **31.50%** (28.28%–34.78%) | 60.78% | Tier 1 |
| N208 | 10 | 10/10 | 10 | 0 | **25.08%** (22.23%–27.63%) | **5.05%** (2.84%–7.31%) | 0.00% | Tier 2 |
| N209 | 35 | 35/35 | 21 | 0 | **8.44%** (4.45%–12.80%) | **1.02%** (0.29%–2.01%) | 20.36% | Tier 2 |
| N211 | 13 | 13/13 | 11 | 0 | **24.76%** (22.38%–27.63%) | **8.83%** (5.36%–13.00%) | 34.49% | Tier 2 |
| N212 | 32 | 32/32 | 0 | 0 | **89.60%** (88.69%–90.44%) | **90.85%** (89.80%–91.81%) | 89.60% | Tier 1 |
| N213 | 11 | 11/11 | 11 | 0 | **2.29%** (1.19%–3.43%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |
| N214 | 12 | 12/12 | 12 | 0 | **27.33%** (24.05%–30.50%) | **8.05%** (5.17%–11.39%) | 0.00% | Tier 2 |
| N217 | 20 | 20/20 | 0 | 0 | **90.30%** (89.39%–91.13%) | **68.52%** (66.82%–70.12%) | 90.30% | Tier 1 |

## Measurement card

- **Truth and selection:** 173 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 1fc75791282baedc5ef812ca331ee55041e9b2ed297775538ee47343421a1fb4`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `163.3` s, wall `2076.6` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N208, N209, N211, N214 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L153, N212, N213, N217 (`external-human-verified`).
