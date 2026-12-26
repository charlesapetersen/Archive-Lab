# PaddlePaddle/PaddleOCR-VL-1.6 on extension pack `mc183-paddle-r100-auto-20261226` (N420, N421, N422, N424, N426, N427, N428, N429)

Reader: `PaddleOCR-VL-1.6 (Colab T4 Standard)` · Runtime: `Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-mc183-paddle-r100-auto-20261226.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N420 | 11 | 11/11 | 3 | 0 | **34.51%** (22.74%–45.27%) | **13.57%** (7.79%–19.79%) | 45.72% | Tier 1 |
| N421 | 12 | 12/12 | 0 | 0 | **88.85%** (85.47%–91.16%) | **73.13%** (70.22%–75.91%) | 88.85% | Tier 2 |
| N422 | 12 | 12/12 | 0 | 0 | **90.36%** (88.08%–91.76%) | **57.58%** (46.66%–63.74%) | 90.36% | Tier 1 |
| N424 | 12 | 12/12 | 1 | 0 | **89.20%** (75.73%–96.61%) | **84.57%** (72.36%–91.12%) | 95.61% | Tier 2 |
| N426 | 12 | 12/12 | 3 | 0 | **34.96%** (23.26%–45.08%) | **5.01%** (2.87%–7.19%) | 45.05% | Tier 2 |
| N427 | 12 | 12/12 | 0 | 0 | **84.73%** (77.49%–88.91%) | **61.44%** (56.98%–64.62%) | 84.73% | Tier 2 |
| N428 | 12 | 12/12 | 0 | 0 | **35.06%** (29.75%–41.18%) | **7.19%** (5.22%–9.12%) | 35.06% | Tier 2 |
| N429 | 10 | 10/10 | 0 | 0 | **57.94%** (57.22%–58.68%) | **13.07%** (10.49%–15.07%) | 57.94% | Tier 1 |

## Measurement card

- **Truth and selection:** 93 frozen pages across 8 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 6eb5b7976943db4fe119ff4955c84ec2a7fb25118588690d16a583d55414f8fa`).
- **Reader and settings:** `PaddlePaddle/PaddleOCR-VL-1.6` (revision `c5630abae1d940eafe0697512a0325494b02ab42`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: d715a33c90db45b3c55e06be0210b87cbc9d97c0b84dc5d30edc331f8e65e2ff`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4 Standard, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `159.4` s, wall `358.7` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N421, N424, N426, N427, N428 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N420, N422, N429 (`external-human-verified`).
