# Apple Vision on six historical print and handwriting draws

December 22, 2026 · 200 pages · macOS 27.2.1 · $0

| Frozen draw | Pages with text | Character similarity (95% interval) | Exact-word F1 |
|---|---:|---:|---:|
| E20 · German archival typescript | 40/40 | 92.15% (89.77–94.08%) | 90.31% |
| L55 · Māori–English book print | 40/40 | 93.38% (91.74–94.91%) | 90.65% |
| L66 · French letterpress with long s | 40/40 | 93.40% (92.25–94.35%) | 77.83% |
| L75 · Dutch handwritten letters | 20/20 | 13.05% (8.68–17.68%) | 1.70% |
| N106 · Latvian blackletter print | 40/40 | 74.66% (73.48–75.78%) | 32.63% |
| N107 · Irish periodical, Gaelic and Roman type | 20/20 | 44.03% (37.52–51.04%) | 45.01% |

Text was present on every page. Exact-word F1 was much lower on the
French long-s draw than on the Māori–English book even though both
averaged about 93% character similarity. The Dutch letter draw had the
weakest result on both measures. [Aggregate data](ext-apple-vision-local-20261222.json).

## Measurement card

- **Truth and selection.** The six complete draws were already frozen against
  independently published human references. The benchmark's ground-truth
  registry validated each draw, and the SHA-256 checks matched all 200 images
  and all 200 references. Selection required locally available frozen inputs
  and a gap in Apple Vision coverage. [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Comparison.** A single whole-page read per page used the system default
  Vision request revision in accurate mode with automatic language detection
  and language correction. The scorer joined lines in Vision observation
  order. Character similarity compares the text in sequence. Exact-word F1
  measures word overlap regardless of order. [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift) · [Extension scoring](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Variation.** The intervals resample pages 10,000 times with seed 52. They
  describe page-level variation within these draws. Variation between editions
  and OCR reruns would require additional draws and readings. A second offline
  score of the saved observations reproduced the result byte for byte.
- **Scope.** These are extension-draw measurements of one automatic,
  whole-page configuration. Typeface, orthography, layout and
  scan quality may all contribute to the scores. Inference ran entirely on
  the Mac.
