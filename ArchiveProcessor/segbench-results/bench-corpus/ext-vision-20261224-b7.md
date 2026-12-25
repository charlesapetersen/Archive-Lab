# Apple Vision on 16 frozen extension strata

December 25, 2026 · 275 frozen pages · macOS 27.2.1 · $0

Apple Vision returned text on 254 of 275 pages. 12 strata could be paired page by page with cached PaddleOCR-VL-1.6: on character similarity PaddleOCR led on 3, Vision led on 5 and 4 were inconclusive because the 95% paired interval included zero. Establishing equivalence would require a prespecified tolerance and an interval entirely within it. Strata differ in language, script and size, so no pooled average is given.

| Stratum | Tier | Pages (with text) | Vision character similarity | Vision exact-word F1 | PaddleOCR character similarity | Vision minus PaddleOCR, points (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| N248 | 2 | 13 (13) | 62.46% | 9.89% | 29.91% | +32.55 (+25.17 to +40.17) |
| N250 | 1 | 12 (12) | 66.84% | 44.81% | 55.58% | +11.26 (+1.49 to +21.09) |
| N251 | 2 | 15 (15) | 93.55% | 86.63% | not paired |  |
| N254 | 1 | 25 (9) | 0.16% | 0.00% | not paired |  |
| N252 | 1 | 10 (10) | 34.53% | 14.28% | not paired |  |
| N253 | 1 | 11 (9) | 0.86% | 0.00% | 0.18% | +0.69 (+0.12 to +1.37) |
| N256 | 1 | 11 (11) | 54.85% | 15.33% | not paired |  |
| N255 | 1 | 23 (23) | 82.95% | 62.36% | 93.53% | -10.58 (-13.90 to -7.35) |
| N257 | 1 | 14 (12) | 0.78% | 0.00% | 1.42% | -0.63 (-1.86 to +0.41) |
| N259 | 1 | 19 (19) | 33.22% | 10.18% | 37.34% | -4.12 (-10.99 to +3.39) |
| L156 | 1 | 27 (27) | 92.27% | 76.22% | 94.63% | -2.36 (-3.61 to -1.45) |
| L157 | 2 | 10 (10) | 37.87% | 14.62% | 46.63% | -8.76 (-17.06 to -0.77) |
| N260 | 1 | 30 (29) | 3.55% | 0.82% | 2.25% | +1.30 (-0.52 to +2.83) |
| N262 | 2 | 13 (13) | 97.46% | 94.63% | 96.69% | +0.77 (+0.22 to +1.37) |
| N263 | 2 | 30 (30) | 95.17% | 80.31% | 95.96% | -0.79 (-1.76 to +0.01) |
| N264 | 2 | 12 (12) | 80.71% | 48.42% | 70.83% | +9.88 (+1.66 to +19.99) |

[Aggregate scores, settings and comparator files](ext-vision-20261224-b7.json). [Runner](../../scripts/segbench/corpus/ext_vision_sweep.py).

## Measurement card

- **Truth.** Pinned external human references, Tier 1 or Tier 2 as listed (`gt_review.json`). No model authored or corrected them. Each score records the fingerprint of its reviewed draw.
- **Selection.** Every frozen extension stratum that had no Apple Vision result, whole draws only. Skipped for missing hash-verified inputs: none. Images and references matched their registered SHA-256.
- **Comparison.** Accurate whole-page recognition, language correction, automatic language detection. PaddleOCR used its recorded Colab T4 runs on the same image bytes, scored by the same extension scorer; a pair is shown only where the cached receipts reproduce the published mean.
- **Noise.** Vision ran once. Intervals resample paired pages 10,000 times (seed 52) within a stratum; they are not corrected for the number of strata compared.
- **Speed.** Not measured. The run shared the Mac with other work; the per-stratum wall times in the JSON are not reader speed.
- **Scope.** Whole-page text only. A low score can reflect reading order or transcription convention as well as character recognition. No layout or per-language breakdown within a stratum.
