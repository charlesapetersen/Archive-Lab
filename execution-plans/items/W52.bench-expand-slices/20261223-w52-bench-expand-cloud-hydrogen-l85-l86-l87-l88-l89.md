# W52.bench-expand-cloud-hydrogen — L85, L86, L87, L88, L89 (2026-12-23)

Scored five newly frozen extension strata (131 pages total) with `gemini-helium-low` via `ext_cloud_hydrogen.py --strata L85,L86,L87,L88,L89 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **L85** (1919 Cook Islands Māori / Rarotongan print, 21 pp., Tier 2)
- **L86** (c. 1256–1423 Medieval English royal legal / Court Hand plea rolls, abbreviated legal Latin, 20 pp., Tier 1)
- **L87** (1964–1988 Asháninka printed/mimeographed educational booklet, 45 pp., Tier 1)
- **L88** (1790–1791 Dharug with English handwritten field notebook, 25 pp., Tier 1)
- **L89** (1768–1780 English archival Round Hand correspondence, diaries, and notes, 20 pp., Tier 1)

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L85 (1919 Cook Islands Māori print) | `gemini-helium-low` | 21/21 | 97.94% (97.71%–98.15%) | 98.08% | 98.43% | 99.30% | 2.10% | `ext-l85-helium-20261223.{json,md}` |
| L86 (13th–15th c. Court Hand Latin) | `gemini-helium-low` | 20/20 | 68.96% (66.05%–71.67%) | 69.03% | 40.60% | 45.33% | 31.38% | `ext-l86-helium-20261223.{json,md}` |
| L87 (1964–1988 Asháninka print/mimeo) | `gemini-helium-low` | 45/45 | 99.44% (98.86%–99.92%) | 100.00% | 99.87% | 99.74% | 0.56% | `ext-l87-helium-20261223.{json,md}` |
| L88 (1790–1791 Dharug/EN notebook MS) | `gemini-helium-low` | 25/25 | 79.48% (75.26%–83.24%) | 81.81% | 76.43% | 73.22% | 23.77% | `ext-l88-helium-20261223.{json,md}` |
| L89 (1768–1780 EN Round Hand MS) | `gemini-helium-low` | 20/20 | 93.11% (91.12%–94.71%) | 94.35% | 94.31% | 88.86% | 6.98% | `ext-l89-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `98.3% -> 97.4%` (-0.9%), five-hour `93.2% -> 91.8%` (-1.4% / card reports -1.5% rounded). Zero transport retries, zero image-read retries, and zero copyright refusals across all 131 pages (`image_reads == 1` on all 131 receipts).
- **L86 comparator candidate:** `L86` (medieval Court Hand abbreviated legal Latin) scored **68.96% NES** (40.60% WF1, 31.38% CER), just below the 70% hard threshold — good candidate for a future `gemini-4-hydrogen-low` comparator.
- **External-volume paths:** `L72`, `L79`, and `L84` remain outside `~/Models/archive-suite/bench-corpus/extension-v1/kept/` and were skipped for this slice.
- Standing item stays `[ ]`.
