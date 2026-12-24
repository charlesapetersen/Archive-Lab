# W52.bench-expand-cloud-hydrogen — L94, L95, L96, L97, L98 (2026-12-23)

Scored five unscored frozen extension strata (116 pages total) via `ext_cloud_hydrogen.py --strata L94,L95,L96,L97,L98 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **L94** (1847–1850 Hawaiian printed legal award forms with cursive handwritten fill-ins and fee ledger tables, 20 pp., Tier 1) — routed to `gemini-4-hydrogen-low` (`multi-column tabular handwriting`)
- **L95** (1893–1931 German Lateinschrift literary correspondence across 20 writers, 20 pp., Tier 1) — routed to `gemini-helium-low`
- **L96** (1976 Woleaian/English two-column bilingual dictionary print, 20 pp., Tier 1) — routed to `gemini-helium-low`
- **L97** (1971–1999 Yanesha printed/mimeographed educational booklet, 36 pp., Tier 1) — routed to `gemini-helium-low`
- **L98** (1500–1599 16th c. French royal/diplomatic letters, gothique cursive / financière, 20 pp., Tier 1) — routed to `gemini-helium-low`

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L94 (1847–1850 Hawaiian legal forms/tables) | `gemini-4-hydrogen-low` | 20/20 | 67.92% (65.70%–71.52%) | 65.80% | 99.25% | 64.14% | 32.08% | `ext-l94-hydrogen-20261223.{json,md}` |
| L95 (1893–1931 DE Lateinschrift letters) | `gemini-helium-low` | 20/20 | 93.08% (90.76%–95.16%) | 93.95% | 92.15% | 93.13% | 7.30% | `ext-l95-helium-20261223.{json,md}` |
| L96 (1976 Woleaian/EN dictionary print) | `gemini-helium-low` | 20/20 | 97.06% (96.87%–97.24%) | 97.13% | 99.65% | 93.60% | 2.96% | `ext-l96-helium-20261223.{json,md}` |
| L97 (1971–1999 Yanesha print/mimeo) | `gemini-helium-low` | 36/36 | 96.67% (95.14%–97.96%) | 98.35% | 89.23% | 93.21% | 3.33% | `ext-l97-helium-20261223.{json,md}` |
| L98 (16th c. FR diplomatic MS) | `gemini-helium-low` | 20/20 | 75.19% (68.04%–80.81%) | 79.94% | 57.71% | 60.94% | 30.25% | `ext-l98-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `97.7% -> 97.1%` (-0.6% / cards report -0.7% rounded), five-hour `90.9% -> 89.4%` (-1.5%). Zero transport retries, zero image-read retries, and zero copyright refusals across all 116 pages (`image_reads == 1` on all 116 receipts).
- **L94 observation:** Very high WF1 (99.25%) alongside lower strict NES (67.92%) / CER (32.08%) indicates almost all tokens match while table/column reading order differs from ground truth.
- **L98 observation:** 16th-century French gothique cursive / financière scored 75.19% NES / 57.71% WF1 on Helium Low; candidate for a future `gemini-4-hydrogen-low` comparator.
- **External-volume paths:** `L72` and `L84` remain unavailable in default search dirs.
- **Recovered worktree check:** The 2026-12-19 retired worktree (`e26`, `n71`, `n73`, `n74`) is already superseded on `origin/main` with both Helium and Hydrogen cards.
- Standing item stays `[ ]`.
