# Apple Vision on South Australian multilingual print and Middle French manuscripts

December 22, 2026 · 57 frozen pages · $0 for this slice

| Draw | Reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | --- | ---: | ---: | ---: |
| L70 multilingual print | Apple Vision (Mac) | 24/24 | 98.81% (98.64%–98.97%) | 98.32% (98.06%–98.58%) |
| L70 multilingual print | [PaddleOCR-VL 1.6](ext-b224d-paddle-l70-20261221.md) | 24/24 | 99.22% (98.98%–99.46%) | 99.45% (99.30%–99.60%) |
| L70 multilingual print | [Gemini Helium Low](ext-l70-helium-20261221.md) | 23/24 | 94.62% (86.34%–98.82%) | 94.53% (86.23%–98.79%) |
| L71 Middle French manuscripts | Apple Vision (Mac) | 33/33 | 32.02% (24.76%–39.60%) | 12.32% (8.66%–16.50%) |
| L71 Middle French manuscripts | [PaddleOCR-VL 1.6](ext-mc72-paddle-r100-20261221-l71.md) | 33/33 | 35.05% (26.95%–42.94%) | 15.79% (11.68%–20.00%) |
| L71 Middle French manuscripts | [Gemini Helium Low](ext-l71-helium-20261221.md) | 33/33 | 87.49% (84.82%–89.82%) | 74.56% (71.80%–77.25%) |

Apple Vision read L70 in 6.68 seconds and L71 in 11.29 seconds, excluding
compilation and scoring. On the print draw it reached 98.32% exact-word F1,
close to PaddleOCR's 99.45%. That print result pools languages across a
single volume. On the manuscript draw, both readers had low exact-word F1
(12.32% for Vision and 15.79% for PaddleOCR). Gemini Helium Low reached
74.56% on those same manuscripts. For keyword search in similar manuscripts,
check known names and terms against the scans.
[Vision aggregates](ext-l70-l71-apple-vision-20261222.json).

## Measurement card

- **Truth and selection.** L70 is 24 pages of 1879 multilingual Latin-script
  print with Tier 2 external human references. L71 is 33 pages across seven
  fifteenth-century Middle French manuscript codices with Tier 1 external
  human-verified references. All image and reference fingerprints matched
  the frozen draws and the PaddleOCR and Gemini selections.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Reading and scoring.** Under the Mac heavy lock, Apple Vision made one
  accurate request per whole scan on macOS 27.2.1, using the system default
  revision, automatic language detection and language correction. The scorer
  joined the top text candidates in Vision observation order. All table
  scores use the extension profile with equal weights over all attempted
  pages. Gemini declined one L70 page. On L71, 13 PaddleOCR replies reached
  the output limit and count in the strict scores. Exact-word F1 measures
  word overlap without requiring the original reading order.
  [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Uncertainty.** The intervals resample pages 10,000 times with seed 52.
  Pages from the same volume or codex may share errors. Two offline passes
  produced identical aggregates and page scores. Vision ran once, so the
  figures do not measure inference repeatability. This slice used zero Colab
  units.
