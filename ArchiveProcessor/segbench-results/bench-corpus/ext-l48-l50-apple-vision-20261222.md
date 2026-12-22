# Apple Vision and PaddleOCR-VL-1.6 on nineteenth-century language reference works

December 22, 2026 · 55 frozen pages · macOS 27.2.1 · $0 in new inference costs

| Frozen draw | Apple Vision character similarity | PaddleOCR character similarity | Apple Vision exact-word F1 | PaddleOCR exact-word F1 |
| --- | ---: | ---: | ---: | ---: |
| Nahuatl–Spanish grammar, 1869 (L48, 29 pages) | 84.06% | 88.19% | 81.71% | 85.69% |
| Indigenous Australian languages in a multilingual reference work, 1878 (L50, 26 pages) | 61.55% | 43.89% | 79.65% | 65.15% |

Both readers returned text on every page. Vision took 12.73 seconds across
both draws, excluding compilation and scoring. The cached PaddleOCR run reached
its output limit on 11 Australian pages and on zero Nahuatl–Spanish pages.
On the Australian draw, PaddleOCR emitted 129,355 non-whitespace characters
against 46,944 in the references. Vision emitted 37,014.
[L48 comparison](ext-mc16-paddle-r400-20261219.md) ·
[L50 comparison](ext-mc10-paddle-r300-20261219.md).

| Draw | Vision minus PaddleOCR character similarity (95% interval, points) | Vision minus PaddleOCR exact-word F1 (95% interval, points) |
| --- | ---: | ---: |
| L48 | −4.13 (−7.87 to −1.28) | −3.98 (−6.13 to −1.91) |
| L50 | +17.67 (+3.46 to +32.13) | +14.50 (−1.86 to +31.57) |

PaddleOCR led on both metrics for the Nahuatl–Spanish grammar. On the
Australian draw, Vision led on character similarity and the exact-word gap
was uncertain. For vocabulary searches, check known Indigenous-language
headwords directly. Both page-level metrics combine the languages on each
page, so they can mask weaker coverage of the vocabulary a researcher needs.

[Aggregate scores and settings](ext-l48-l50-apple-vision-20261222.json).

## Measurement card

- **Truth.** L48 uses Spanish Wikisource ProofreadPage references with 13
  validated and 16 proofread pages. L50 uses 26 proofread English Wikisource
  references. Both draws are registered as Tier 2 and retain the source's
  transcription choices. No new owner adjudication was used for this slice.
- **Selection.** Compared both frozen draws in full. The 55 images and references
  matched their registered hashes. The cached comparison pack manifests and
  image receipts matched those same inputs.
- **Comparison.** Vision read whole pages with accurate recognition, language
  correction, automatic language detection, and the system default revision.
  Text followed Vision observation order. The cached whole-page PaddleOCR runs
  used Colab T4 with the settings in their measurement cards. This is a comparison
  of the recorded routes, including capped replies. Both used the extension
  scorer and equal weighting per page. [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/ocr_panel_score.py).
- **Noise.** Paired 95% intervals resampled pages 10,000 times with seed 52.
  Two offline passes reproduced the aggregate and page scores, including
  the published PaddleOCR means. Vision ran once, so variation across repeated
  OCR runs remains unmeasured.
- **Scope.** The comparison covers the two historical books as printed,
  with no language-specific or layout-specific scores. Exact-word F1 checks word
  identity regardless of order. No new Owner-96 or public-895 run was part of
  this extension comparison.
