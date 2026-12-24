# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc130-paddle-r100-auto-20261224` (L146, N194, N195, N196, N197, N198, N199, N200)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc130-paddle-r100-auto-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L146 | 25 | 25/25 | 0 | 0 | **98.13%** (97.80%–98.45%) | **99.27%** (99.01%–99.49%) | 98.13% | Tier 1 |
| N194 | 26 | 26/26 | 9 | 0 | **29.34%** (22.55%–35.91%) | **5.75%** (4.34%–7.11%) | 41.38% | Tier 1 |
| N195 | 10 | 10/10 | 3 | 0 | **25.83%** (15.62%–35.72%) | **4.38%** (1.31%–7.83%) | 33.25% | Tier 1 |
| N196 | 35 | 35/35 | 4 | 0 | **33.23%** (25.88%–40.93%) | **38.17%** (30.44%–46.05%) | 37.44% | Tier 1 |
| N197 | 36 | 36/36 | 0 | 0 | **97.24%** (96.77%–97.62%) | **87.84%** (86.91%–88.76%) | 97.24% | Tier 2 |
| N198 | 13 | 13/13 | 2 | 0 | **22.87%** (14.66%–31.27%) | **27.37%** (17.78%–37.33%) | 26.74% | Tier 1 |
| N199 | 10 | 10/10 | 0 | 0 | **62.39%** (46.74%–76.36%) | **40.87%** (25.94%–53.34%) | 62.39% | Tier 1 |
| N200 | 30 | 30/30 | 5 | 0 | **14.21%** (11.01%–17.32%) | **25.01%** (20.26%–29.34%) | 17.02% | Tier 1 |

## Measurement card

- **Truth and selection:** 185 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 1311bfbad185a18caea241e345ddf3da8350125d4691b1532af1288f729d5a5d`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `84.5` s, wall `923.0` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N197 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L146, N194, N195, N196, N198, N199, N200 (`external-human-verified`).
