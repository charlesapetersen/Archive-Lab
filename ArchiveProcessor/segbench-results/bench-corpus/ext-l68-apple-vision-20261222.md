# Apple Vision on seventeenth- and eighteenth-century German Fraktur

December 22, 2026 · Frozen draw L68 · 33 pages · $0 for this slice

| Reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | ---: | ---: | ---: |
| Apple Vision (Mac) | 33/33 | 75.34% (70.83–79.03%) | 43.64% (40.96–46.37%) |
| PaddleOCR-VL 1.6 (Colab T4 High-RAM) | 33/33 | 83.50% (80.00–86.13%) | 54.00% (51.37–56.50%) |
| Gemini 4 Hydrogen Low | 33/33 | 90.38% (87.39–92.87%) | 75.15% (73.40–76.68%) |
| Gemini Helium Low | 33/33 | 90.85% (87.87–93.25%) | 74.81% (72.89–76.35%) |

Vision read the draw in 41.11 seconds, excluding compilation and scoring.
Hydrogen scored 31.51 percentage points higher on exact-word F1 on the same
scans. For keyword search on similar Fraktur books, test known words and names
against the scans before relying on Vision's output. These measurements compare
whole reader setups, including their prompts and reading order.
[Vision aggregate](ext-l68-apple-vision-20261222.json) ·
[PaddleOCR card](ext-mc64-paddle-r100-20261221.md) ·
[Hydrogen card](ext-l68-hydrogen-20261221.md) ·
[Helium card](ext-l68-helium-20261221.md).

## Measurement card

- **Truth and selection.** The 33 frozen pages cover 15 German Fraktur books
  dated 1603–1784. The independently reviewed Tier 1 references preserve the
  historical long s. All image and reference fingerprints and the reviewed
  draw digest matched. Both Gemini selected manifest digests matched. The
  PaddleOCR pack's scored input digest and all 33 L68 image and reference
  pairs also matched. [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Reading and scoring.** Vision ran under the Mac heavy lock, with one
  accurate request per whole scan, the system default revision on macOS
  27.2.1, automatic language detection and language correction. The scorer
  joined top candidates in Vision observation order. All rows use the
  extension scoring profile with equal page weights. Exact-word F1 measures
  token overlap without requiring the original reading order.
  [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Uncertainty.** Vision's intervals resample pages 10,000 times with seed
  52. They describe variation across this draw, with pages from the same book
  potentially correlated. Two offline passes produced byte-identical aggregate
  and page-level scores. Vision ran once, so inference rerun noise remains
  unmeasured. This slice used no Colab units.
