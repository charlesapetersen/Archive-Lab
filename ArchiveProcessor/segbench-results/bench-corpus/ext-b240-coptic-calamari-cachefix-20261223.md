# CopticScriptorium/OCR on extension pack `b240-coptic-calamari-cachefix-20261223` (N109, N112, N26, N50)

Reader: `CopticScriptorium/OCR Calamari (Colab T4)` · Runtime: `Google Colab T4, Calamari line ensemble` · [Aggregate data](ext-b240-coptic-calamari-cachefix-20261223.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N109 | 25 | 25/25 | 0 | 0 | **2.55%** (1.77%–3.39%) | **1.90%** (0.00%–4.30%) | 2.55% | Tier 1 |
| N112 | 21 | 21/21 | 0 | 0 | **2.12%** (1.24%–3.10%) | **0.00%** (0.00%–0.00%) | 2.12% | Tier 1 |
| N26 | 40 | 39/40 | 0 | 1 | **39.66%** (33.40%–45.99%) | **10.85%** (9.14%–12.61%) | 40.68% | Tier 1 |
| N50 | 23 | 23/23 | 0 | 0 | **1.41%** (0.82%–2.15%) | **0.10%** (0.00%–0.30%) | 1.41% | Tier 1 |

## Measurement card

- **Truth and selection:** 109 frozen pages across 4 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: e781cd9b9546de8277ab1f5e8d37e14dfb5952bc35b253193faa07209940f4ac`).
- **Reader and settings:** `CopticScriptorium/OCR` (revision `05fc2691f3cf3e889b630bc63e3a5c24ced63a42`), adapter `calamari`, reduce `calamari-projection-lines`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, Calamari line ensemble; load `44.232` s, wall `446.15` s; real API spend `$0`.
- **Tier-1 GT strata:** N109, N112, N26, N50 (`external-human-verified`).
