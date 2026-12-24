# CopticScriptorium/OCR on extension pack `n182-coptic-calamari-r200-20261224b` (N182)

Reader: `CopticScriptorium/OCR Calamari (Colab T4)` · Runtime: `Google Colab T4, Calamari line ensemble` · [Aggregate data](ext-n182-coptic-calamari-r200-20261224.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N182 | 17 | 17/17 | 0 | 0 | **5.91%** (3.78%–8.14%) | **0.93%** (0.22%–1.81%) | 5.91% | Tier 1 |

## Measurement card

- **Truth and selection:** 17 frozen pages across 1 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 82abb8fc7b98c9d1063f9cf758ce8442a94ad673efd4697be0db05bec58c19df`).
- **Reader and settings:** `CopticScriptorium/OCR` (revision `05fc2691f3cf3e889b630bc63e3a5c24ced63a42`), adapter `calamari`, reduce `calamari-projection-lines`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, Calamari line ensemble; load `24.163` s, wall `1419.67` s; real API spend `$0`.
- **Tier-1 GT strata:** N182 (`external-human-verified`).
