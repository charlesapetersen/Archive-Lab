# W52.bench-expand-cloud-hydrogen — L73, L74, L75, L76, L77 (2026-12-23)

Scored five newly frozen extension strata (154 pages total) with `gemini-helium-low` via `ext_cloud_hydrogen.py --strata L73,L74,L75,L76,L77 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **L73** (1400–1499 Italian vernacular mercantesca / semi-humanistic & narrative manuscripts, 34 pp.)
- **L74** (1945 Papiamentu / Dutch printed bilingual dictionary, 40 pp.)
- **L75** (1662–1672 Dutch handwritten letters, 20 pp.)
- **L76** (1700s Muisca / Spanish handwritten bilingual dictionary, 40 pp.)
- **L77** (1646–1674 early modern English handwritten petitions, 20 pp.)

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L73 (15c IT vernacular MS) | `gemini-helium-low` | 34/34 | 92.27% (89.07%–94.26%) | 94.45% | 79.62% | 89.45% | 7.83% | `ext-l73-helium-20261223.{json,md}` |
| L74 (1945 PAP/NL dictionary) | `gemini-helium-low` | 40/40 | 95.97% (95.73%–96.22%) | 96.00% | 86.49% | 95.69% | 4.18% | `ext-l74-helium-20261223.{json,md}` |
| L75 (1662–1672 NL letters) | `gemini-helium-low` | 20/20 | 52.03% (41.56%–62.55%) | 55.72% | 41.73% | 38.71% | 59.32% | `ext-l75-helium-20261223.{json,md}` |
| L76 (1700s Muisca/ES dict MS) | `gemini-helium-low` | 40/40 | 92.65% (90.75%–94.16%) | 94.11% | 84.72% | 87.08% | 7.46% | `ext-l76-helium-20261223.{json,md}` |
| L77 (1646–1674 EN petitions MS) | `gemini-helium-low` | 20/20 | 92.77% (91.66%–93.80%) | 93.34% | 84.76% | 84.61% | 7.32% | `ext-l77-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `99.8% -> 99.6%` (-0.2%), five-hour `99.1% -> 98.4%` (-0.7%). All 154/154 pages returned parseable text with `image_reads == 1` (1 transport retry on L75; 0 image-read retries).
- **Hard-tier follow-up:** `L75` (1662–1672 Dutch handwritten letters) scored **52.03% NES** (<70% threshold), so `--routing auto` will now recommend `gemini-4-hydrogen-low` for `L75` on a future slice.
- **External-volume paths:** Three remaining unscored strata (`L72`, `L79`, `L84`) are not under `~/Models/archive-suite/bench-corpus/extension-v1/kept/`. `L72` and `L79` were found on `/Volumes/Archive Test/L72` and `/Volumes/Archive Test/L79`; `L84` was not found in the quick scan.
- **Remaining coverage:** 117 strata without any Gemini score remain in `manifest-ext-v1.jsonl` (116 with `kept/` dirs on disk plus `L72`/`L79`/`L84` outside `kept/`), and `L69,L70,L71,N102` plus this batch have Helium Low only (no Hydrogen Low comparator yet).
- Standing item stays `[ ]`.
