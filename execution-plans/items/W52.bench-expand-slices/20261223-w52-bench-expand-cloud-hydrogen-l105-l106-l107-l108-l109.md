# W52.bench-expand-cloud-hydrogen — L105, L106, L107, L108, L109 (2026-12-23)

Scored five unscored frozen extension strata (137 pages total) via `ext_cloud_hydrogen.py --strata L105,L106,L107,L108,L109 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **L105** (1958–2000 Yine printed/mimeographed educational booklet, 73 pp., Tier 1) — routed to `gemini-helium-low`
- **L106** (1598 English early modern blackletter print with printed marginalia, *A Survey of London*, 10 pp., Tier 1) — routed to `gemini-helium-low`
- **L107** (1896 Moriori print, 13 pp., Tier 1) — routed to `gemini-helium-low`
- **L108** (18th c. K'iche' and Spanish manuscript vocabulary, 25 pp., Tier 1) — routed to `gemini-4-hydrogen-low` (multi-column tabular handwriting)
- **L109** (1550–1564 Nahuatl pictorial and alphabetic community account book, *Codex Sierra*, 16 pp., Tier 1) — routed to `gemini-helium-low`

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L105 (1958–2000 Yine booklet) | `gemini-helium-low` | 73/73 | 99.31% (98.87%–99.67%) | 100.00% | 99.78% | 99.83% | 0.69% | `ext-l105-helium-20261223.{json,md}` |
| L106 (1598 EN blackletter print) | `gemini-helium-low` | 0/10 | 0.00% (0.00%–0.00%) | 0.00% | 0.00% | 0.00% | 100.00% | `ext-l106-helium-20261223.{json,md}` |
| L107 (1896 Moriori print) | `gemini-helium-low` | 13/13 | 97.45% (97.15%–97.74%) | 97.34% | 97.20% | 97.66% | 2.60% | `ext-l107-helium-20261223.{json,md}` |
| L108 (18th c. K'iche'/ES MS vocab) | `gemini-4-hydrogen-low` | 25/25 | 87.66% (86.64%–88.69%) | 87.44% | 61.48% | 71.72% | 12.45% | `ext-l108-hydrogen-20261223.{json,md}` |
| L109 (1550–1564 Nahuatl account book) | `gemini-helium-low` | 16/16 | 83.13% (79.16%–86.28%) | 85.72% | 53.27% | 73.76% | 17.59% | `ext-l109-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `97.0% -> 96.8%` (-0.3%), five-hour `99.9% -> 98.8%` (-1.1%). Zero transport retries and zero image-read retries across all 137 pages (`image_reads == 1` on all 137 receipts).
- **L106 copyright refusals:** All 10/10 pages of John Stow's public-domain 1598 *A Survey of London* triggered `status: copyright_refusal` on `gemini-helium-low` (15,481 output tokens, median 23.14s/page). Candidate for a `gemini-4-hydrogen-low` or non-Gemini comparator.
- **L109 observation:** 16th-century Nahuatl pictorial/alphabetic account book scored 83.13% NES / 53.27% WF1 on Helium Low; candidate for a future `gemini-4-hydrogen-low` comparator.
- **External-volume paths:** `L72` and `L84` remain unavailable in default search dirs.
- **Recovered worktree check:** The 2026-12-19 retired worktree (`e26`, `n71`, `n73`, `n74`) is already superseded on `origin/main` with both Helium and Hydrogen cards.
- Standing item stays `[ ]`.
