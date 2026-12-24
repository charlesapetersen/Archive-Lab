# W52.bench-expand-cloud-hydrogen — N103, N104, N105, N106, N107 (2026-12-23)

Scored five newly frozen extension strata (135 pages total) with `gemini-helium-low` via `ext_cloud_hydrogen.py --strata N103,N104,N105,N106,N107 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **N103** (1951–1965 Tibetan movable-type Uchen newspaper, 30 pp.)
- **N104** (1865 Slovenian printed prose book, Gajica orthography, 23 pp.)
- **N105** (3rd–7th c. CE Late Roman & Byzantine documentary Greek ostraca, 22 pp.)
- **N106** (1800 Latvian blackletter agricultural advice print, 40 pp.)
- **N107** (1882–1895 Irish bilingual Cló Gaelach and Roman-type periodical, 20 pp.)

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| N103 (1951–1965 Tibetan newspaper) | `gemini-helium-low` | 28/30 | 74.66% (64.97%–82.67%) | 82.87% | 33.06% | 71.70% | 25.36% | `ext-n103-helium-20261223.{json,md}` |
| N104 (1865 Slovenian prose book) | `gemini-helium-low` | 23/23 | 98.59% (98.20%–98.90%) | 98.81% | 96.09% | 97.83% | 1.43% | `ext-n104-helium-20261223.{json,md}` |
| N105 (3rd–7th c. Greek ostraca) | `gemini-helium-low` | 22/22 | 10.01% (8.35%–12.74%) | 8.53% | 2.01% | 2.82% | 159.76% | `ext-n105-helium-20261223.{json,md}` |
| N106 (1800 Latvian blackletter) | `gemini-helium-low` | 40/40 | 93.07% (92.52%–93.52%) | 93.29% | 72.80% | 78.97% | 7.03% | `ext-n106-helium-20261223.{json,md}` |
| N107 (1882–1895 Irish periodical) | `gemini-helium-low` | 20/20 | 94.35% (92.80%–95.67%) | 94.95% | 84.15% | 86.03% | 5.79% | `ext-n107-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `98.8% -> 98.5%` (-0.3%), five-hour `95.2% -> 93.9%` (-1.3%). Zero transport retries and zero image-read retries across all 135 pages (`image_reads == 1` on all 135 receipts).
- **N103 copyright refusals:** 2/30 pages (`p011`, `p012`) triggered `copyright_refusal` on `gemini-helium-low`, lowering mean NES to 74.66% (median 82.87%).
- **N105 hard ostraca:** All 22/22 Ancient Greek documentary ostraca returned parseable text on attempt 1, scoring **10.01% NES** (159.76% CER) — good candidate for a future `gemini-4-hydrogen-low` comparator.
- **External-volume paths skipped:** `L72` and `L79` remain outside `~/Models/archive-suite/bench-corpus/extension-v1/kept/` and were skipped in favor of `N103`–`N107`.
- **Remaining coverage:** 108 unscored strata remain in `manifest-ext-v1.jsonl` (including `L72`, `L79`, `L84` outside `kept/`).
- Standing item stays `[ ]`.
