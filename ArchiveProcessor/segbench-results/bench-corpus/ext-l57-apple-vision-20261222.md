# Apple Vision on nineteenth-century isiZulu newspaper letters

December 22, 2026 · 20 frozen article crops · macOS 27.2.1 · $0

| Reader | Crops with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | ---: | ---: | ---: |
| Apple Vision (Mac) | 20/20 | 73.36% (62.33%–82.86%) | 55.73% (44.67%–65.71%) |
| [LightOnOCR-3 4B (Colab L4)](ext-mc40-lo-r100-20261221.md) | 20/20 | 80.35% (69.22%–89.68%) | 67.46% (55.32%–77.59%) |

LightOnOCR led by 6.99 percentage points in character similarity (paired 95%
interval 3.99–10.32) and 11.73 points in exact-word F1 (8.57–15.07). Vision
took 3.65 seconds for all 20 crops, excluding compilation and scoring.
[Aggregate scores and settings](ext-l57-apple-vision-20261222.json).

## Measurement card

- **Truth and selection.** The complete L57 draw contains 20 single-column
  newspaper letter crops published in 1890–1893. The archive pairs each crop
  with an independent scholarly transcription that preserves historical
  spelling. This is Tier 1 ground truth. Every image and reference matched
  its frozen fingerprint. The freeze preceded the scored readings.
- **Comparison.** Vision made one accurate request per frozen crop with
  automatic language detection, language correction and the system
  default revision. The runner joined the top candidates in Vision
  observation order. The saved LightOnOCR input manifest and OCR receipts
  matched the same crops and references. Both routes used the same
  extension scorer and each crop received equal weight.
  [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/ocr_panel_score.py).
- **Noise.** The 95% intervals resample 20 crops 10,000 times using seed 52.
  Paired intervals use the score difference on each crop. Two offline
  scoring passes reproduced the aggregates and crop scores. Inference
  ran once and used no API calls or Colab units.
- **Scope.** Exact-word F1 compares word counts without regard to reading
  order. These crops come from one newspaper and contain a single column
  each. Both readings can miss search terms, so verify names and quotations
  against the scans. Full newspaper pages would also require a test of
  column and article order.
