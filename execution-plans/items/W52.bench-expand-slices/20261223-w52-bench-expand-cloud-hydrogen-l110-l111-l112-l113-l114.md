# W52.bench-expand-cloud-hydrogen — L110, L111, L112, L113, L114 (2026-12-23)

Scored five unscored frozen extension strata (108 pages total) via `ext_cloud_hydrogen.py --strata L110,L111,L112,L113,L114 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **L110** (1467–1495 Spanish royal Castilian chancery documents in *letra cortesana*, Archivo Municipal de Toledo, 15 pp., Tier 1) — routed to `gemini-helium-low`
- **L111** (1910 Menominee and English linguistic field notes and texts, NAA MS 2797, Truman Michelson, 34 pp., Tier 1) — routed to `gemini-helium-low`
- **L112** (1590–1617 Spanish municipal petitions and guild ordinance file in *letra procesal*, Archivo Municipal de Toledo, 22 pp., Tier 1) — routed to `gemini-helium-low`
- **L113** (1866 Tahitian printed legislative proceedings, *Procès verbaux de l'assemblée législative des États du protectorat des îles de la Société*, 17 pp., Tier 2 `external-human-unreviewed`) — routed to `gemini-helium-low`
- **L114** (1720–1895 Spanish peninsular depositions, surgeons' certificates and household inventories, UGR ODE, 20 pp., Tier 1) — routed to `gemini-helium-low`

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L110 (1467–1495 ES *letra cortesana*) | `gemini-helium-low` | 15/15 | 51.68% (43.25%–59.42%) | 56.06% | 51.60% | 43.33% | 52.29% | `ext-l110-helium-20261223.{json,md}` |
| L111 (1910 Menominee/EN field notes) | `gemini-helium-low` | 34/34 | 59.49% (53.52%–66.00%) | 54.00% | 55.43% | 65.62% | 72.55% | `ext-l111-helium-20261223.{json,md}` |
| L112 (1590–1617 ES *letra procesal*) | `gemini-helium-low` | 22/22 | 65.57% (58.67%–71.73%) | 69.52% | 54.10% | 52.60% | 34.56% | `ext-l112-helium-20261223.{json,md}` |
| L113 (1866 Tahitian legislative print) | `gemini-helium-low` | 17/17 | 98.05% (97.71%–98.37%) | 98.09% | 95.97% | 95.94% | 1.96% | `ext-l113-helium-20261223.{json,md}` |
| L114 (1720–1895 ES MS, UGR ODE) | `gemini-helium-low` | 20/20 | 89.42% (87.79%–90.95%) | 90.63% | 78.92% | 75.98% | 10.84% | `ext-l114-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `96.5% -> 96.2%` (-0.3%), five-hour `98.4% -> 97.0%` (-1.4%). Zero transport retries, zero image-read retries, and zero copyright refusals across all 108 pages (`image_reads == 1` on all 108 receipts).
- **Hydrogen Low comparator candidates (<70% NES):** L110 (51.68% NES, *letra cortesana*), L111 (59.49% NES, Menominee/EN field notes), and L112 (65.57% NES, *letra procesal*) all landed under 70% NES on Helium Low and are candidates for a future `gemini-4-hydrogen-low` comparator pass.
- **L113 ceiling:** 1866 Tahitian printed proceedings scored 98.05% NES (range 96.81%–99.12%; 17/17 pages >= 95% NES).
- **External-volume paths:** `L72` and `L84` remain unavailable in default search dirs.
- **Recovered worktree check:** The 2026-12-19 retired worktree (`e2a1bd2d`) is already an ancestor of `origin/main`.
- Standing item stays `[ ]`.
