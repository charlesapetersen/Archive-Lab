# Apple Vision on 13 frozen extension strata

December 24, 2026 · 303 frozen pages · macOS 27.2.1 · $0

Apple Vision returned text on 249 of 303 pages. 12 strata could be paired page by page with cached PaddleOCR-VL-1.6: on character similarity PaddleOCR led on 9, Vision led on 2 and 1 were inconclusive because the 95% paired interval included zero. Establishing equivalence would require a prespecified tolerance and an interval entirely within it. Strata differ in language, script and size, so no pooled average is given.

| Stratum | Tier | Pages (with text) | Vision character similarity | Vision exact-word F1 | PaddleOCR character similarity | Vision minus PaddleOCR, points (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| N223 | 2 | 12 (12) | 10.26% | 1.47% | 92.46% | -82.20 (-84.19 to -79.85) |
| L154 | 2 | 23 (23) | 89.75% | 78.90% | not paired |  |
| N224 | 1 | 16 (16) | 10.41% | 0.09% | 51.62% | -41.21 (-56.51 to -25.25) |
| N225 | 2 | 30 (0) | 0.00% | 0.00% | 45.81% | -45.81 (-55.03 to -36.14) |
| N228 | 1 | 31 (29) | 0.51% | 0.70% | 19.77% | -19.26 (-24.57 to -13.68) |
| L155 | 1 | 40 (40) | 52.15% | 3.58% | 17.23% | +34.92 (+31.98 to +37.88) |
| N227 | 1 | 10 (10) | 24.98% | 8.48% | 47.57% | -22.59 (-32.93 to -10.56) |
| N231 | 1 | 27 (27) | 92.44% | 77.88% | 94.18% | -1.74 (-4.28 to -0.11) |
| N229 | 2 | 23 (1) | 0.00% | 0.00% | 22.24% | -22.24 (-25.86 to -18.02) |
| N230 | 2 | 28 (28) | 1.53% | 4.63% | 9.95% | -8.42 (-10.04 to -6.69) |
| N232 | 2 | 30 (30) | 5.79% | 0.00% | 4.68% | +1.11 (-0.98 to +3.09) |
| N233 | 1 | 20 (20) | 52.45% | 28.57% | 72.06% | -19.61 (-25.43 to -14.06) |
| N234 | 1 | 13 (13) | 23.85% | 2.51% | 3.06% | +20.79 (+15.79 to +25.19) |

[Aggregate scores, settings and comparator files](ext-vision-20261224-b2.json). [Runner](../../scripts/segbench/corpus/ext_vision_sweep.py).

## Measurement card

- **Truth.** Pinned external human references, Tier 1 or Tier 2 as listed (`gt_review.json`). No model authored or corrected them. Each score records the fingerprint of its reviewed draw.
- **Selection.** Every frozen extension stratum that had no Apple Vision result, whole draws only. Skipped for missing hash-verified inputs: none. Images and references matched their registered SHA-256.
- **Comparison.** Accurate whole-page recognition, language correction, automatic language detection. PaddleOCR used its recorded Colab T4 runs on the same image bytes, scored by the same extension scorer; a pair is shown only where the cached receipts reproduce the published mean.
- **Noise.** Vision ran once. Intervals resample paired pages 10,000 times (seed 52) within a stratum; they are not corrected for the number of strata compared.
- **Speed.** Not measured. The run shared the Mac with other work; the per-stratum wall times in the JSON are not reader speed.
- **Scope.** Whole-page text only. A low score can reflect reading order or transcription convention as well as character recognition. No layout or per-language breakdown within a stratum.
