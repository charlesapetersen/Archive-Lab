# W52.bench-expand-cloud-hydrogen — L99, L101, L102, L103, L104 (2026-12-23)

Scored five unscored frozen extension strata (105 pages total) via `ext_cloud_hydrogen.py --strata L99,L101,L102,L103,L104 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **L99** (1916–1917 Cook Islands Māori / Rarotongan traditional narrative print, Journal of the Polynesian Society, 14 pp., Tier 2) — routed to `gemini-helium-low`
- **L101** (1573 Spanish Golden Age two-column printed commercial-law treatise, *Arte de los contractos*, School of Salamanca W0017, 20 pp., Tier 1) — routed to `gemini-helium-low`
- **L102** (1924 Havana Spanish multicolumn printed labor newspaper, *Acción Libertaria*, GRESEL-UNED Gold Standard, 15 pp., Tier 1) — routed to `gemini-helium-low`
- **L103** (1920 Japanese vertical print, *Sengo ōbei kenbunroku*, NDL/Wikisource, 36 pp., Tier 1) — routed to `gemini-helium-low`
- **L104** (13th–early 14th c. Spanish Gothic bookhand on parchment, *Fuero de Béjar*, OSTA FBE, 20 pp., Tier 1) — routed to `gemini-helium-low`

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L99 (1916–1917 Cook Islands Māori print) | `gemini-helium-low` | 14/14 | 97.53% (96.87%–98.09%) | 97.85% | 98.64% | 98.81% | 2.53% | `ext-l99-helium-20261223.{json,md}` |
| L101 (1573 ES two-column treatise) | `gemini-helium-low` | 20/20 | 83.15% (81.01%–84.90%) | 82.75% | 83.91% | 87.63% | 16.99% | `ext-l101-helium-20261223.{json,md}` |
| L102 (1924 ES labor newspaper) | `gemini-helium-low` | 15/15 | 93.19% (83.57%–98.10%) | 97.99% | 97.08% | 93.83% | 6.90% | `ext-l102-helium-20261223.{json,md}` |
| L103 (1920 JP vertical print) | `gemini-helium-low` | 36/36 | 89.84% (89.23%–90.40%) | 89.97% | 96.13% | 94.02% | 11.19% | `ext-l103-helium-20261223.{json,md}` |
| L104 (13th–14th c. ES Gothic bookhand) | `gemini-helium-low` | 20/20 | 83.90% (82.05%–85.60%) | 83.76% | 69.60% | 69.98% | 16.16% | `ext-l104-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `97.0% -> 97.0%` (+0.0% rounded), five-hour `89.1% -> 88.1%` (-1.0%). Zero transport retries, zero image-read retries, and zero copyright refusals across all 105 pages (`image_reads == 1` on all 105 receipts).
- **L102 observation:** High median NES (97.99%) and WF1 (97.08%) with a wide NES range (26.39%–98.56%) indicates strong character accuracy with reading-order divergence on at least one multicolumn newspaper page.
- **L104 observation:** 13th–early 14th c. Spanish Gothic bookhand scored 83.90% NES / 69.60% WF1 on Helium Low (semi-paleographic ground truth); candidate for a future `gemini-4-hydrogen-low` comparator.
- **External-volume paths:** `L72` and `L84` remain unavailable in default search dirs.
- **Recovered worktree check:** The 2026-12-19 retired worktree (`e26`, `n71`, `n73`, `n74`) is already superseded on `origin/main` with both Helium and Hydrogen cards.
- Standing item stays `[ ]`.
