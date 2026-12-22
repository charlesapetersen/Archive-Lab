# Apple Vision on Arabic poetry and Māori–English print

December 22, 2026 · 62 frozen pages · macOS 27.2.1 · $0

| Draw | Reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | --- | ---: | ---: | ---: |
| N44 Arabic poetry in print | Apple Vision (Mac) | 40/40 | 72.62% (65.81%–79.21%) | 80.63% (77.81%–83.05%) |
| N44 Arabic poetry in print | [PaddleOCR-VL 1.6](ext-b7b-paddle-20261217.md) | 40/40 | 66.92% (59.86%–73.70%) | 66.87% (61.74%–71.19%) |
| N44 Arabic poetry in print | [Gemini Helium Low](ext-n44-helium-20261220.md) | 40/40 | 89.85% (88.93%–90.79%) | 83.90% (81.81%–85.90%) |
| L62 Māori–English print | Apple Vision (Mac) | 22/22 | 98.06% (96.96%–98.88%) | 97.92% (97.34%–98.44%) |
| L62 Māori–English print | [PaddleOCR-VL 1.6](ext-mc35c-paddle-n96-l62-20261220.md) | 22/22 | 98.85% (98.24%–99.34%) | 98.83% (98.24%–99.35%) |
| L62 Māori–English print | [Gemini Helium Low](ext-l62-helium-20261220.md) | 21/22 | 94.02% (84.55%–99.17%) | 94.64% (85.41%–99.41%) |

Vision took 6.52 seconds for N44 and 4.33 seconds for L62, excluding
compilation and scoring. On N44, Vision's exact-word F1 exceeded PaddleOCR's
by 13.76 percentage points (paired 95% interval 10.49 to 17.40). Gemini Helium
had the highest observed character similarity on that draw. On L62, Vision's
exact-word F1 was 0.91 points below PaddleOCR's (paired interval −1.46 to −0.31).
[Aggregate scores and paired intervals](ext-n44-l62-apple-vision-20261222.json).

## Measurement card

- **Truth and selection.** The 40 N44 pages come from a 1962 Arabic poetry
  edition. The 22 L62 pages come from an 1882 volume with Māori and English
  text. Both use independent human-verified Tier 1 references. The reads
  covered the complete frozen draws. Each image and reference matched its
  recorded fingerprint and the previously scored PaddleOCR and Helium draws.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Reading and scoring.** The Mac heavy lock covered one accurate Vision
  request per whole scan. The runner used the system default revision,
  automatic language detection and language correction. It joined the top
  candidates in Vision observation order. All scores give equal weight to
  attempted pages under the extension scoring profile. The N44 reference
  places the right half of each verse before the left. Character similarity
  tests sequence, while exact-word F1 measures word overlap regardless of
  order. Strict scores include one capped PaddleOCR reply on N44 and one
  Helium refusal on L62. [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scoring](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Uncertainty and scope.** The intervals resample whole pages 10,000 times
  with seed 52. Pairing uses the same page for Vision and PaddleOCR, scored
  from their saved outputs. Helium intervals describe its scores alone.
  Pages share a volume within each draw, so these intervals do not measure
  variation across editions or repeated inference. Two offline scoring
  passes produced identical aggregates and page scores. The slice used
  zero Colab units and made zero API calls.
