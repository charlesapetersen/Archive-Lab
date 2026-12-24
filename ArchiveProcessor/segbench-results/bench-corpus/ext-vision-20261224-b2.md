# Apple Vision on 14 frozen extension strata

December 24, 2026 · 313 frozen pages · macOS 27.2.1 · $0

Apple Vision returned text on 258 of 313 pages. 0 strata could be paired page by page with cached PaddleOCR-VL-1.6: on character similarity PaddleOCR led on 0, Vision led on 0 and 0 were inconclusive because the 95% paired interval included zero. Establishing equivalence would require a prespecified tolerance and an interval entirely within it. Strata differ in language, script and size, so no pooled average is given.

| Stratum | Tier | Pages (with text) | Vision character similarity | Vision exact-word F1 | PaddleOCR character similarity | Vision minus PaddleOCR, points (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| N223 | 2 | 12 (12) | 10.26% | 1.47% | not paired |  |
| L154 | 2 | 23 (23) | 89.75% | 78.90% | not paired |  |
| N224 | 1 | 16 (16) | 10.41% | 0.09% | not paired |  |
| N225 | 2 | 30 (0) | 0.00% | 0.00% | not paired |  |
| N228 | 1 | 31 (29) | 0.51% | 0.70% | not paired |  |
| L155 | 1 | 40 (40) | 52.15% | 3.58% | not paired |  |
| N227 | 1 | 10 (10) | 24.98% | 8.48% | not paired |  |
| N231 | 1 | 27 (27) | 92.44% | 77.88% | not paired |  |
| N229 | 2 | 23 (1) | 0.00% | 0.00% | not paired |  |
| N230 | 2 | 28 (28) | 1.53% | 4.63% | not paired |  |
| N232 | 2 | 30 (30) | 5.79% | 0.00% | not paired |  |
| N233 | 1 | 20 (20) | 52.45% | 28.57% | not paired |  |
| N234 | 1 | 13 (13) | 23.85% | 2.51% | not paired |  |
| N235 | 2 | 10 (9) | 45.52% | 12.24% | not paired |  |

[Aggregate scores, settings and comparator files](ext-vision-20261224-b2.json). [Runner](../../scripts/segbench/corpus/ext_vision_sweep.py).

## Measurement card

- **Truth.** Pinned external human references, Tier 1 or Tier 2 as listed (`gt_review.json`). No model authored or corrected them. Each score records the fingerprint of its reviewed draw.
- **Selection.** Every frozen extension stratum that had no Apple Vision result, whole draws only. Skipped for missing hash-verified inputs: none. Images and references matched their registered SHA-256.
- **Comparison.** Accurate whole-page recognition, language correction, automatic language detection. PaddleOCR used its recorded Colab T4 runs on the same image bytes, scored by the same extension scorer; a pair is shown only where the cached receipts reproduce the published mean.
- **Noise.** Vision ran once. Intervals resample paired pages 10,000 times (seed 52) within a stratum; they are not corrected for the number of strata compared.
- **Speed.** Not measured. The run shared the Mac with other work; the per-stratum wall times in the JSON are not reader speed.
- **Scope.** Whole-page text only. A low score can reflect reading order or transcription convention as well as character recognition. No layout or per-language breakdown within a stratum.
