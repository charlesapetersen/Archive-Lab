# Apple Vision on Vietnamese Quốc ngữ print

December 22, 2026 · Frozen draw N12 · 40 pages · $0 for this slice

| Reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | ---: | ---: | ---: |
| Apple Vision (Mac) | 40/40 | 70.73% (63.62–77.62%) | 74.22% (72.59–75.88%) |
| PaddleOCR-VL 1.6 (Colab T4) | 40/40 | 77.86% (71.72–83.70%) | 79.94% (77.98–81.73%) |
| OvisOCR3 (Colab L4) | 40/40 | 78.27% (71.73–84.64%) | 86.94% (84.48–88.69%) |
| Gemini 4 Hydrogen Low | 40/40 | 99.17% (99.02–99.31%) | 96.56% (95.87–97.23%) |

Vision read all 40 scans in 7.36 seconds, excluding compilation and scoring.
Gemini's mean character similarity was 28.43 percentage points higher. For
similar two-column Vietnamese print, test a cloud reading with a column-order
prompt if accurate transcription is the goal. The comparison measures complete
reader setups, including their different prompts and reading order.
[Vision aggregate](ext-n12-apple-vision-20261222.json) ·
[PaddleOCR card](ext-b10-paddle-20261217.md) ·
[OvisOCR3 card](ext-b14-ovl-20261217.md) ·
[Gemini card](ext-n12-hydrogen-20261217.md).

## Measurement card

- **Truth and selection.** All 40 frozen scans come from one 1924 administrative
  survey. The references are Tier 1 Vietnamese Wikisource revisions validated
  by two contributors. All frozen image and reference hashes and the reviewed
  draw digest matched. Gemini's selected manifest digest matched. The prior
  PaddleOCR and OvisOCR3 batch digests also matched, and both batches used the
  same 40 N12 image/reference pairs. An earlier PaddleOCR Mac diagnostic
  used a different Vietnamese print draw. [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Comparison.** Vision used one accurate recognition request per whole scan,
  the system default revision on macOS 27.2.1, automatic language detection and
  language correction. Top candidates were joined in Vision observation order.
  The references follow column order. All table rows use the same extension
  scoring profile with equal page weights. [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Noise and scope.** Vision's intervals use 10,000 page bootstrap resamples
  with seed 52. They describe variability within this one volume. Two offline
  scoring passes produced byte-identical aggregates and page scores. Vision
  ran once, so inference rerun noise remains unmeasured. This extension slice
  measured 40 pages and used zero Colab units.
