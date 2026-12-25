# Apple Vision on 2 frozen extension strata

December 25, 2026 · 70 frozen pages · macOS 27.2.1 · $0

Apple Vision returned text on 69 of 70 pages. 2 strata could be paired page by page with cached PaddleOCR-VL-1.6: on character similarity PaddleOCR led on 2, Vision led on 0 and 0 were inconclusive because the 95% paired interval included zero. Establishing equivalence would require a prespecified tolerance and an interval entirely within it. Strata differ in language, script and size, so no pooled average is given.

| Stratum | Tier | Pages (with text) | Vision character similarity | Vision exact-word F1 | PaddleOCR character similarity | Vision minus PaddleOCR, points (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| N237 | 1 | 30 (30) | 11.97% | 0.00% | 24.11% | -12.14 (-13.60 to -10.00) |
| N236 | 1 | 40 (39) | 1.11% | 0.29% | 76.70% | -75.59 (-80.94 to -68.94) |

[Aggregate scores, settings and comparator files](ext-vision-20261224-b3.json). [Runner](../../scripts/segbench/corpus/ext_vision_sweep.py).

## Measurement card

- **Truth.** Pinned external human references, Tier 1 or Tier 2 as listed (`gt_review.json`). No model authored or corrected them. Each score records the fingerprint of its reviewed draw.
- **Selection.** Every frozen extension stratum that had no Apple Vision result, whole draws only. Skipped for missing hash-verified inputs: none. Images and references matched their registered SHA-256.
- **Comparison.** Accurate whole-page recognition, language correction, automatic language detection. PaddleOCR used its recorded Colab T4 runs on the same image bytes, scored by the same extension scorer; a pair is shown only where the cached receipts reproduce the published mean.
- **Noise.** Vision ran once. Intervals resample paired pages 10,000 times (seed 52) within a stratum; they are not corrected for the number of strata compared.
- **Speed.** Not measured. The run shared the Mac with other work; the per-stratum wall times in the JSON are not reader speed.
- **Scope.** Whole-page text only. A low score can reflect reading order or transcription convention as well as character recognition. No layout or per-language breakdown within a stratum.
