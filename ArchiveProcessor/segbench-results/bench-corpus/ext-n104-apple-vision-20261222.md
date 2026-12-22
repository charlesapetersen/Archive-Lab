# Apple Vision on nineteenth-century Slovenian print

December 22, 2026 · Frozen draw N104 · macOS 27.2.1 · $0 for this slice

| Reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | ---: | ---: | ---: |
| Apple Vision | 23/23 | 83.23% (79.80–86.65%) | 82.96% (80.97–84.98%) |
| OvisOCR3 (Colab T4) | 23/23 | 98.28% (97.85–98.65%) | 94.49% (93.47–95.47%) |

OvisOCR3 led Apple Vision by 11.54 percentage points in mean exact-word F1
on the same 23 scans. For similar print, test OvisOCR3 if the search depends on
exact spellings. Vision's pass took 5.53 seconds on this Mac, excluding
compilation and scoring. [Vision aggregate](ext-n104-apple-vision-20261222.json) ·
[OvisOCR3 measurement card](ext-b233-ov-n104-20261221.md).

## Measurement card

- **Truth and selection.** All 23 pages come from one 1865 Slovenian print
  volume. The published transcriptions were checked by one Wikisource
  proofreader (level 3, Tier 2, `external-human-unreviewed`). All frozen image
  and reference hashes and the reviewed draw digest matched. The same 23
  image/reference pairs also reproduced the earlier OvisOCR3 scoring digest.
  This slice reused the frozen draw and added no new ground truth.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Comparison.** One whole-scan Vision request per page, with accurate
  recognition, the system default revision, automatic language detection and
  language correction. Top candidates were joined in Vision observation order.
  Both readers used the `extension-v1` scoring profile with equal page weights.
  This slice added only the N104 Vision run, with no owner96 or public895 reads.
  [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Noise and scope.** The intervals resample pages 10,000 times with seed 52.
  They describe page-to-page variation within a single volume. Two offline
  scoring passes over the saved Vision observations matched byte for byte.
  Inference ran once, so run-to-run variation remains unmeasured.
