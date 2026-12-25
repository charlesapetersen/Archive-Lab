# Apple Vision on 3 frozen extension strata

December 25, 2026 · 50 frozen pages · macOS 27.2.1 · $0

Apple Vision returned text on 50 of 50 pages. 3 strata could be paired page by page with cached PaddleOCR-VL-1.6: on character similarity PaddleOCR led on 2, Vision led on 1 and 0 were inconclusive because the 95% paired interval included zero. Establishing equivalence would require a prespecified tolerance and an interval entirely within it. Strata differ in language, script and size, so no pooled average is given.

| Stratum | Tier | Pages (with text) | Vision character similarity | Vision exact-word F1 | PaddleOCR character similarity | Vision minus PaddleOCR, points (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| N243 | 1 | 14 (14) | 97.68% | 94.36% | 98.10% | -0.43 (-0.80 to -0.09) |
| N244 | 1 | 25 (25) | 97.24% | 90.14% | 97.76% | -0.51 (-0.80 to -0.25) |
| N245 | 1 | 11 (11) | 6.28% | 0.00% | 1.73% | +4.54 (+2.72 to +6.28) |

[Aggregate scores, settings and comparator files](ext-vision-20261224-b5.json). [Runner](../../scripts/segbench/corpus/ext_vision_sweep.py).

## Measurement card

- **Truth.** Pinned external human references, Tier 1 or Tier 2 as listed (`gt_review.json`). No model authored or corrected them. Each score records the fingerprint of its reviewed draw.
- **Selection.** Every frozen extension stratum that had no Apple Vision result, whole draws only. Skipped for missing hash-verified inputs: none. Images and references matched their registered SHA-256.
- **Comparison.** Accurate whole-page recognition, language correction, automatic language detection. PaddleOCR used its recorded Colab T4 runs on the same image bytes, scored by the same extension scorer; a pair is shown only where the cached receipts reproduce the published mean.
- **Noise.** Vision ran once. Intervals resample paired pages 10,000 times (seed 52) within a stratum; they are not corrected for the number of strata compared.
- **Speed.** Not measured. The run shared the Mac with other work; the per-stratum wall times in the JSON are not reader speed.
- **Scope.** Whole-page text only. A low score can reflect reading order or transcription convention as well as character recognition. No layout or per-language breakdown within a stratum.
