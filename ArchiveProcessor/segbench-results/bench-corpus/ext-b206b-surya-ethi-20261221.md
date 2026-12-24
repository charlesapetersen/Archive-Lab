# kiyam/surya-fidel-hhd-ethiopic on extension pack `b206b-surya-ethi-20261221` (N14, N41, N67)

Reader: `Surya Fidel/HHD Ethiopic (Colab T4)` · Runtime: `Google Colab T4, vLLM None, torch 2.14.1+cu130, transformers 4.48.3` · [Aggregate data](ext-b206b-surya-ethi-20261221.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N14 | 40 | 40/40 | 0 | 0 | **19.69%** (19.29%–20.09%) | **0.29%** (0.13%–0.47%) | 19.69% | Tier 1 |
| N41 | 40 | 40/40 | 0 | 0 | **18.89%** (18.28%–19.51%) | **0.37%** (0.08%–0.70%) | 18.89% | Tier 1 |
| N67 | 20 | 20/20 | 0 | 0 | **19.78%** (18.84%–20.65%) | **0.00%** (0.00%–0.00%) | 19.78% | Tier 1 |

## Measurement card

- **Truth and selection:** 100 frozen pages across 3 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 82339bc662386bcabf1e3bc26f36d9c318d9a707260320f3d9a3ba597f8aadc6`).
- **Reader and settings:** `kiyam/surya-fidel-hhd-ethiopic` (revision `8aecf271d7083c5c4011c7399707036821eb84a8`), adapter `surya`, greedy `True`, `max_new_tokens=0`, `max_model_len=1024`, `reduce=surya-lines`, `prompt_sha256: d21bd804b45d151080b6f3636c6c269169e57957d555bc1c9402e1fd4b2f6522`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM None, torch 2.14.1+cu130, transformers 4.48.3; load `24.115` s, wall `186.511` s; real API spend `$0`.
- **Tier-1 GT strata:** N14, N41, N67 (`external-human-verified`).
- **Comparison:** Same frozen pages and scoring as the other readers on N14, N41 and N67, but not the same settings: this reader takes the whole page through Surya's own line detection (12 to 66 lines a page). Gemini Helium Low scored 74.05%, 63.28% and 92.87% strict NES on the three strata. These are Ethiopic pages outside the owner's 96, so there is no second-set run.
- **Noise:** 40, 40 and 20 pages, intervals above; one run, no rerun floor measured. The gap to Gemini is far outside the intervals.
- **Scope:** The sampled replies (every 17th page) are Ethiopic script that repeats stock religious phrases, with near-zero word match. This does not settle how the recognizer does on line crops made another way, or on printed Ethiopic.
