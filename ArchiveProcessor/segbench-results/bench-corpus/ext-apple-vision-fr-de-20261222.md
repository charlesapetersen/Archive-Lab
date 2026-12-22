# Apple Vision on French typescripts and handwriting, German Fraktur and Kurrent

December 22, 2026 · 188 pages · macOS 27.2.1 · $0

| Frozen draw | Pages with text | Character similarity (95% interval) | Exact-word F1 |
|---|---:|---:|---:|
| E19 · French soldiers’ handwritten wills | 40/40 | 54.92% (50.51–59.51%) | 37.01% |
| E24 · French literary typescripts | 28/28 | 92.33% (89.06–95.31%) | 95.16% |
| L58 · French handwritten marriage records | 39/40 | 42.94% (39.44–46.64%) | 11.14% |
| L59 · German Fraktur newspaper front pages | 40/40 | 32.97% (29.91–36.23%) | 30.62% |
| L65 · Early modern German Kurrent council minutes | 40/40 | 16.24% (14.23–18.28%) | 1.70% |

The French typescripts had the strongest character similarity and word
overlap. Vision returned text on every Fraktur newspaper and Kurrent page,
but word overlap was low on both. The word score counts exact token overlap
without requiring the original reading order. Column order alone therefore
cannot explain the Fraktur result. [Aggregate data](ext-apple-vision-fr-de-20261222.json).

## Measurement card

- **Draws and references.** Five complete, previously frozen extension draws
  with locally available scans and references and a gap in Apple Vision
  coverage. The ground-truth registry validated the draws. All 188 image and
  188 reference fingerprints matched the frozen manifest.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Reading and scoring.** One whole-scan Vision request per page in accurate
  mode with the default revision, automatic language detection and language
  correction. The scorer joined top candidates in Vision observation order
  and averaged normalized edit similarity and exact-word F1 across all
  pages. The blank reply on L58 is included. Native inference completed with
  zero request errors. Two offline scoring passes produced byte-identical
  results. [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Uncertainty.** The intervals resample pages within a draw 10,000 times
  with seed 52. They capture page-to-page variation within these draws.
  The comparisons combine differences in editions, layouts and hands.
