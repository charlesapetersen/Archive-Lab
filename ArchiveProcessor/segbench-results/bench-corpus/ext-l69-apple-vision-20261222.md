# Apple Vision on nineteenth-century French cursive

December 22, 2026 · Frozen draw L69 · 24 pages · $0 for this slice

| Reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | ---: | ---: | ---: |
| Apple Vision (Mac) | 24/24 | 53.98% (43.62–63.80%) | 33.80% (25.89–41.81%) |
| PaddleOCR-VL 1.6 (Colab T4 High-RAM) | 24/24 | 74.57% (68.01–80.28%) | 56.23% (48.49–63.25%) |
| Gemini Helium Low | 24/24 | 92.89% (89.31–96.04%) | 94.87% (93.31–96.27%) |

Apple Vision read the 24 scans in 4.85 seconds, excluding compilation and
scoring. Every scan yielded text, but exact-word F1 was 33.80%. On similar
cursive collections, test known names and terms against the scans before using
Vision for keyword search. The comparison covers each reader's complete setup,
including its prompt or recognition settings and its reading order.
[Vision aggregate](ext-l69-apple-vision-20261222.json) ·
[PaddleOCR card](ext-mc64-paddle-r100-20261221.md) ·
[Helium card](ext-l69-helium-20261221.md).

## Measurement card

- **Truth and selection.** The 24 frozen scans include correspondence, trial
  records and literary manuscripts across six collections. All scan and
  reference fingerprints matched the independently reviewed Tier 1 draw. The
  Gemini selected manifest digest matched, as did the PaddleOCR batch input
  digest and its 24 L69 manifest entries.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Reading and scoring.** Apple Vision ran under the Mac heavy lock, with
  one accurate request per whole scan, the default request revision on macOS
  27.2.1, automatic language detection and language correction. The scorer
  joined the top text candidates in Vision observation order. All scores use
  the extension scoring profile with equal page weights. Exact-word F1
  measures token overlap without requiring the original reading order.
  [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Uncertainty.** Vision's intervals resample pages 10,000 times with seed
  52. They describe variation across this draw, with possible correlation
  among pages from the same collection. Two offline passes produced
  byte-identical aggregates and page scores. Vision ran once, so inference
  repeatability remains unmeasured. This slice used zero Colab units.
