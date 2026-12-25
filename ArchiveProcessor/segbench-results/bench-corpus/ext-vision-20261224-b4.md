# Apple Vision on 4 frozen extension strata

December 25, 2026 · 85 frozen pages · macOS 27.2.1 · $0

Apple Vision returned text on 79 of 85 pages. 3 strata could be paired page by page with cached PaddleOCR-VL-1.6: on character similarity PaddleOCR led on 1, Vision led on 2 and 0 were inconclusive because the 95% paired interval included zero. Establishing equivalence would require a prespecified tolerance and an interval entirely within it. Strata differ in language, script and size, so no pooled average is given.

| Stratum | Tier | Pages (with text) | Vision character similarity | Vision exact-word F1 | PaddleOCR character similarity | Vision minus PaddleOCR, points (95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| N238 | 2 | 16 (16) | 46.37% | 13.70% | not paired |  |
| N241 | 1 | 30 (30) | 7.55% | 0.22% | 2.26% | +5.30 (+3.60 to +7.08) |
| N240 | 2 | 19 (13) | 0.91% | 0.41% | 28.33% | -27.42 (-34.68 to -20.42) |
| N242 | 2 | 20 (20) | 73.61% | 44.01% | 49.01% | +24.59 (+13.79 to +34.62) |

[Aggregate scores, settings and comparator files](ext-vision-20261224-b4.json). [Runner](../../scripts/segbench/corpus/ext_vision_sweep.py).

## Measurement card

- **Truth.** Pinned external human references, Tier 1 or Tier 2 as listed (`gt_review.json`). No model authored or corrected them. Each score records the fingerprint of its reviewed draw.
- **Selection.** Every frozen extension stratum that had no Apple Vision result, whole draws only. Skipped for missing hash-verified inputs: none. Images and references matched their registered SHA-256.
- **Comparison.** Accurate whole-page recognition, language correction, automatic language detection. PaddleOCR used its recorded Colab T4 runs on the same image bytes, scored by the same extension scorer; a pair is shown only where the cached receipts reproduce the published mean.
- **Noise.** Vision ran once. Intervals resample paired pages 10,000 times (seed 52) within a stratum; they are not corrected for the number of strata compared.
- **Speed.** Not measured. The run shared the Mac with other work; the per-stratum wall times in the JSON are not reader speed.
- **Scope.** Whole-page text only. A low score can reflect reading order or transcription convention as well as character recognition. No layout or per-language breakdown within a stratum.
