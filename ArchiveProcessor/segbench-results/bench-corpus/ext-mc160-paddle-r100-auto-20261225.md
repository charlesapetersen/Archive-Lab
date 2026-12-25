# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc160-paddle-r100-auto-20261225` (N258, N283, N286, N288, N290, N298, N300, N302)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc160-paddle-r100-auto-20261225.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N258 | 23 | 23/23 | 0 | 0 | **90.61%** (82.71%–96.47%) | **85.45%** (79.58%–89.19%) | 90.61% | Tier 2 |
| N283 | 11 | 11/11 | 10 | 0 | **2.97%** (2.13%–3.85%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |
| N286 | 3 | 2/3 | 2 | 0 | **5.62%** (0.00%–15.46%) | **1.58%** (0.00%–4.75%) | 0.00% | Tier 1 |
| N288 | 20 | 20/20 | 8 | 0 | **50.40%** (38.13%–63.10%) | **46.54%** (34.53%–58.32%) | 70.34% | Tier 1 |
| N290 | 13 | 13/13 | 2 | 0 | **23.41%** (17.63%–28.13%) | **18.33%** (11.39%–25.06%) | 27.37% | Tier 2 |
| N298 | 10 | 10/10 | 8 | 0 | **10.82%** (7.31%–15.33%) | **0.10%** (0.00%–0.23%) | 24.01% | Tier 2 |
| N300 | 15 | 15/15 | 14 | 0 | **2.79%** (1.44%–4.86%) | **0.13%** (0.01%–0.34%) | 14.88% | Tier 2 |
| N302 | 12 | 12/12 | 12 | 0 | **5.68%** (4.30%–6.79%) | **0.05%** (0.00%–0.12%) | 0.00% | Tier 2 |

## Measurement card

- **Truth and selection:** 107 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 09c162e2e2db654ba6feca01fa30f87b1e023c0787307d300ee8244da307f3e7`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `158.5` s, wall `1524.4` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N258, N290, N298, N300, N302 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N283, N286, N288 (`external-human-verified`).
