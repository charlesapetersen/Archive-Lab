# Apple Vision on fifteenth-century Italian manuscripts

December 22, 2026 · Frozen draw L73 · macOS 27.2.1 · $0

| Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
|---:|---:|---:|
| 34/34 | 52.55% (47.09–58.12%) | 33.32% (30.07–36.62%) |

Vision returned text on every scan, with a mean exact-word F1 of 33.32%.
For similar manuscripts, verify known names and words against the scans before
using Vision's output as a search index. The inference pass took 7.24 seconds
on this Mac, excluding compilation and scoring.
[Aggregate data](ext-l73-apple-vision-20261222.json).

## Measurement card

- **Truth and selection.** Scored all 34 frozen pages from five codices. The
  references are the externally human-verified Biblissima+ HTRogène Italian
  transcriptions. The freeze extracted the main text under the edition's
  normalization conventions. Neither Vision nor ABBYY selected pages or
  drafted references. This run added no owner adjudication. All image and
  reference hashes matched the manifest and the draw matched the reviewed
  registry digest. [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Comparison.** One whole-scan Apple Vision request per page, using the
  system default revision, accurate recognition, automatic language detection
  and language correction. The extension scorer joins top candidates in
  observation order and averages normalized edit similarity and exact-word F1
  across pages. This slice covers the L73 extension only, with no paired
  reader, owner96 or public895 run.
  [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift) · [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Noise and scope.** The 95% intervals resample pages 10,000 times with seed
  52. Pages from the same codex may have correlated errors, so the intervals
  describe variation within this draw. Two scoring passes over the saved
  observations matched byte for byte. Inference ran once, leaving the rerun
  floor unmeasured. Whole scans can include text outside the main-body
  reference. The scores combine transcription, page zoning and reading order.
