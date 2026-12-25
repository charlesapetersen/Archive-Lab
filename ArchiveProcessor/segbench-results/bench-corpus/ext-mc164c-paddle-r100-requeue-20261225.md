# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc164c-paddle-r100-requeue-20261225` (N303, N311, N312, N313, N315, N316, N317, N318)

Reader: `PaddleOCR-VL-1.6 (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc164c-paddle-r100-requeue-20261225.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N303 | 10 | 10/10 | 9 | 0 | **0.50%** (0.21%–0.82%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 2 |
| N311 | 12 | 12/12 | 12 | 0 | **17.30%** (13.63%–19.83%) | **3.09%** (1.86%–4.50%) | 0.00% | Tier 2 |
| N312 | 12 | 12/12 | 2 | 0 | **73.44%** (56.99%–87.96%) | **60.11%** (45.27%–73.35%) | 84.76% | Tier 1 |
| N313 | 12 | 12/12 | 4 | 0 | **16.98%** (6.63%–28.05%) | **2.46%** (0.27%–5.39%) | 24.73% | Tier 1 |
| N315 | 18 | 18/18 | 3 | 0 | **4.69%** (2.87%–6.67%) | **0.00%** (0.00%–0.00%) | 5.52% | Tier 1 |
| N316 | 20 | 20/20 | 1 | 0 | **4.00%** (3.39%–4.56%) | **0.00%** (0.00%–0.00%) | 4.21% | Tier 1 |
| N317 | 12 | 12/12 | 0 | 0 | **18.22%** (14.64%–24.26%) | **3.46%** (1.33%–6.51%) | 18.22% | Tier 2 |
| N318 | 12 | 12/12 | 12 | 0 | **3.67%** (2.65%–4.86%) | **0.71%** (0.50%–0.97%) | 0.00% | Tier 1 |

## Measurement card

- **Truth and selection:** 108 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: d7470a65bf14579256dc75206c734a2512876c34c3d620c98a3598611e3aea5c`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `156.5` s, wall `1233.8` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N303, N311, N317 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N312, N313, N315, N316, N318 (`external-human-verified`).
