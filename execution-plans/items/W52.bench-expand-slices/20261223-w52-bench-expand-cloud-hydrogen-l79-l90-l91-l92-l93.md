# W52.bench-expand-cloud-hydrogen — L79, L90, L91, L92, L93 (2026-12-23)

Scored five unscored frozen extension strata (125 pages total) with `gemini-helium-low` via `ext_cloud_hydrogen.py --strata L79,L90,L91,L92,L93 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **L79** (20th century handwritten French travel notebooks, one hand, 20 pp., Tier 1)
- **L90** (c. 1420–1430 15th-century Early New High German Bastarda didactic codex, Jos von Pfullendorf, 20 pp., Tier 1)
- **L91** (1960–1992 Shipibo-Konibo printed/mimeographed educational booklet, 45 pp., Tier 1)
- **L92** (1855–1874 handwritten Hawaiian royal chant / mele notebook, 20 pp., Tier 1)
- **L93** (early 1930s German printed questionnaire forms with handwritten Kurrent/Sütterlin/Lateinschrift responses, 20 pp., Tier 1)

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L79 (20th c. FR travel notebooks MS) | `gemini-helium-low` | 20/20 | 96.97% (96.05%–97.82%) | 97.79% | 96.64% | 95.93% | 3.04% | `ext-l79-helium-20261223.{json,md}` |
| L90 (15th c. DE Bastarda codex) | `gemini-helium-low` | 20/20 | 84.65% (84.07%–85.25%) | 84.82% | 60.17% | 60.16% | 15.35% | `ext-l90-helium-20261223.{json,md}` |
| L91 (1960–1992 Shipibo-Konibo print/mimeo) | `gemini-helium-low` | 45/45 | 98.26% (96.77%–99.25%) | 99.86% | 95.32% | 96.19% | 1.75% | `ext-l91-helium-20261223.{json,md}` |
| L92 (1855–1874 Hawaiian mele MS) | `gemini-helium-low` | 20/20 | 94.81% (93.91%–95.61%) | 95.58% | 90.62% | 84.69% | 5.20% | `ext-l92-helium-20261223.{json,md}` |
| L93 (1930s DE Kurrent/Lateinschrift forms) | `gemini-helium-low` | 20/20 | 86.32% (81.73%–90.49%) | 88.12% | 93.02% | 88.61% | 13.77% | `ext-l93-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `97.4% -> 97.3%` (-0.1%), five-hour `91.6% -> 90.7%` (-0.9% / cards report -1.0% rounded). Zero transport retries, zero image-read retries, and zero copyright refusals across all 125 pages (`image_reads == 1` on all 125 receipts).
- **L90 note:** 15th-century German Bastarda codex had high NES (84.65%) relative to WF1 (60.17%), likely reflecting orthographic/abbreviated word-boundary differences (worth checking if a Hydrogen Low comparator is desired).
- **External-volume paths:** `L72` and `L84` remain unavailable in default search dirs; `L79` is now staged and scored.
- **Recovered worktree check:** The 2026-12-19 retired worktree (`e26`, `n71`, `n73`, `n74`) is already superseded on `origin/main` with both Helium and Hydrogen cards.
- Standing item stays `[ ]`.
