# ATH-MaaS/OvisOCR3 on extension pack `b52-ov-e13-l16-l41-20261219` (E13, L16, L41)

Reader: `OvisOCR3 (Sherlock L40S)` · Runtime: `Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0` · [Aggregate data](ext-b52-ov-e13-l16-l41-20261219-sherlock.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E13 | 40 | 40/40 | 19 | 0 | **18.73%** (13.51%–24.21%) | **27.33%** (20.66%–34.07%) | 33.73% | Tier 1 |
| L16 | 40 | 40/40 | 9 | 0 | **50.57%** (40.81%–59.82%) | **28.83%** (21.81%–35.90%) | 64.10% | Tier 1 |
| L41 | 40 | 40/40 | 0 | 0 | **94.17%** (93.23%–95.04%) | **88.92%** (86.81%–90.85%) | 94.17% | Tier 1 |

## Measurement card

- **Truth and selection:** 120 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 60ba07e8ec360caf2f1d3d81ac9fe55e7fe17abd8f42f20d9cdcb0742afcb240`).
- **Reader and settings:** `ATH-MaaS/OvisOCR3` (revision `5b252386ba615bd464a5a26597560eaba87dae5c`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=plain`, `prompt_sha256: e037cf0013a757e19eae6d4d701f3b90848449fbebe44d1f8fa7d8ca4a5af9a7`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Sherlock L40S, vLLM 0.31.0+cu129, torch 2.13.0+cu129, transformers 5.17.0; load `40.5` s, wall `363.4` s; real API spend `$0`.
- **Tier-1 GT strata:** E13, L16, L41 (`external-human-verified`).
