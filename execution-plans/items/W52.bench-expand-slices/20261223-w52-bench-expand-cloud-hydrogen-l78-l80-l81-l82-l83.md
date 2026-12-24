# W52.bench-expand-cloud-hydrogen — L78, L80, L81, L82, L83 (2026-12-23)

Scored five newly frozen extension strata (122 pages total) with `gemini-helium-low` via `ext_cloud_hydrogen.py --strata L78,L80,L81,L82,L83 --routing auto --workers 5` (`$0` API, 0 Colab CU, 0 heavy lock):
- **L78** (1972 St. Lawrence Island Yupik illustrated elementary print, 22 pp.)
- **L80** (1881–1885 Māori print, 40 pp.)
- **L81** (1847–1857 Yucatec Maya handwritten correspondence, 20 pp.)
- **L82** (1842 Italian multi-column weekly newspaper/music gazette with footnotes, 20 pp.)
- **L83** (1564 Early Modern Tudor blackletter English dialogue book, 20 pp.)

## Results

| Stratum | Model | With text | NES (95% CI) | Median NES | WF1 | chrF | CER | Card |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L78 (1972 Yupik print) | `gemini-helium-low` | 22/22 | 81.54% (77.44%–85.24%) | 83.77% | 78.27% | 96.01% | 24.62% | `ext-l78-helium-20261223.{json,md}` |
| L80 (1881–1885 Māori print) | `gemini-helium-low` | 40/40 | 97.39% (96.87%–97.86%) | 97.98% | 96.68% | 96.02% | 2.66% | `ext-l80-helium-20261223.{json,md}` |
| L81 (1847–1857 Yucatec Maya MS) | `gemini-helium-low` | 20/20 | 92.16% (88.73%–94.95%) | 95.40% | 78.90% | 82.92% | 8.12% | `ext-l81-helium-20261223.{json,md}` |
| L82 (1842 IT music gazette) | `gemini-helium-low` | 20/20 | 94.94% (93.15%–96.46%) | 95.90% | 92.58% | 96.11% | 5.14% | `ext-l82-helium-20261223.{json,md}` |
| L83 (1564 EN Tudor blackletter) | `gemini-helium-low` | 10/20 | 44.28% (23.85%–64.37%) | 12.94% | 42.18% | 44.38% | 55.79% | `ext-l83-helium-20261223.{json,md}` |

## Notes

- **Quota:** Weekly `99.5% -> 99.3%` (-0.2%), five-hour `98.1% -> 97.0%` (-1.1%). Zero transport retries and zero image-read retries across all 122 pages (`image_reads == 1` on all 122 receipts).
- **L83 copyright refusals:** 10/20 pages of `eebo-tcp-a17158-bullein-1564` (1564 Tudor blackletter English dialogue) triggered `copyright_refusal` on `gemini-helium-low`, dropping aggregate NES to **44.28%** (median 12.94%, range 0.00%–96.90%). All 102 pages in L78, L80, L81, and L82 returned parseable text on attempt 1.
- **External-volume paths:** `L72`, `L79`, and `L84` remain outside `~/Models/archive-suite/bench-corpus/extension-v1/kept/` and were skipped for this slice.
- **Remaining coverage:** 103 strata without any Gemini score remain in `manifest-ext-v1.jsonl` (100 with `kept/` dirs on disk plus `L72`/`L79`/`L84` outside `kept/`).
- Standing item stays `[ ]`.
