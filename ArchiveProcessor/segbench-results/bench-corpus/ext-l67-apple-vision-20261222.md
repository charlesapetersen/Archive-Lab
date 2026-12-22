# Apple Vision on English cursive fieldnotes

December 22, 2026 · L67 · 40 frozen pages · macOS 27.2.1 · $0

| Reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | ---: | ---: | ---: |
| Apple Vision (Mac) | 40/40 | 47.22% (42.67%–51.71%) | 43.64% (40.19%–46.98%) |
| [PaddleOCR-VL 1.6 (Colab T4)](ext-b216-paddle-l67-20261221.md) | 40/40 | 93.83% (92.70%–94.76%) | 87.86% (86.41%–89.28%) |
| [Gemini 4 Hydrogen Low](ext-l67-hydrogen-20261221.md) | 40/40 | 98.15% (97.63%–98.54%) | 96.98% (96.30%–97.59%) |
| [Gemini Helium Low](ext-l67-helium-20261221.md) | 40/40 | 97.88% (96.94%–98.56%) | 97.08% (96.36%–97.75%) |

Vision inference took 9.12 seconds, excluding compilation and scoring. It
produced 13,612 non-whitespace characters against 25,563 in the references.
PaddleOCR led Vision by 46.61 percentage points in character similarity
(paired 95% interval 41.93 to 51.31) and 44.22 points in exact-word F1
(40.61 to 47.96). [Aggregate scores and run settings](ext-l67-apple-vision-20261222.json).

## Measurement card

- **Truth and selection.** The frozen draw covers 40 pages of cursive
  fieldnotes from a single writer in 1977. The independent Tier 1 references
  come from volunteer transcriptions published after consensus review. The
  run used all 40 pages and verified every image and reference against the
  frozen registry. [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Comparison.** The scans and references match the archived PaddleOCR pack
  and both Gemini input manifests. Apple Vision ran under the Mac heavy lock
  with one accurate request per whole scan, system default revision, automatic
  language detection and language correction. The runner joined top candidates
  in Vision observation order. Each score gives equal weight to all attempted
  pages under the extension scoring profile. [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/ocr_panel_score.py).
- **Noise.** The intervals resample whole pages 10,000 times with seed 52.
  The paired intervals use saved Vision and PaddleOCR replies from each same
  page. The Gemini intervals describe each reader's scores alone. Two offline
  scoring passes reproduced the aggregates and page scores. Inference ran once.
- **Scope.** This measures one writer's fieldnotes under the recorded
  settings. It gives no estimate of variation across writers or collections.
  The current slice used zero Colab units and made zero API calls.
