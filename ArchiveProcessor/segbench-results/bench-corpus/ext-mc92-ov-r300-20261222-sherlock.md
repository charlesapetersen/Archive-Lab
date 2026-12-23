# ATH-MaaS/OvisOCR3 on extension pack `mc92-ov-r300-20261222` (L79, L80, L82)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-mc92-ov-r300-20261222-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L79 | 20 | 20/20 | 0 | 0 | **91.19%** (90.02%–92.35%) | **82.59%** (80.69%–84.53%) | 91.19% | Tier 1 |
| L80 | 40 | 40/40 | 1 | 0 | **90.32%** (85.16%–93.84%) | **86.77%** (86.03%–87.48%) | 92.31% | Tier 2 |
| L82 | 20 | 20/20 | 1 | 0 | **90.50%** (82.35%–95.39%) | **89.07%** (78.90%–94.93%) | 94.06% | Tier 1 |

## Measurement card

- **Truth and selection:** 80 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 11946296242581f9291ea234c268169597c7fc35a814ca144e24e8747ccf6b3a`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.9` s, wall `95.3` s; real API spend `$0`.
- **Tier-2 GT disclosure:** L80 use `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** L79, L82 (`external-human-verified`).
