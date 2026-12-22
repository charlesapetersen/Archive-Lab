# Apple Vision and PaddleOCR-VL-1.6 on Pacific language reference works

December 22, 2026 · 41 frozen pages · macOS 27.2.1 · $0 in new inference costs

| Frozen draw | Apple Vision character similarity | PaddleOCR character similarity | Apple Vision exact-word F1 | PaddleOCR exact-word F1 |
| --- | ---: | ---: | ---: | ---: |
| Kanak languages–French wordlists and numerals, 1885 (L52, 21 pages) | 53.15% | 81.29% | 86.14% | 89.32% |
| Mota–English grammar, dictionary and index, 1896 (L61, 20 pages) | 78.89% | 95.50% | 89.50% | 97.91% |

Both readers returned text on every page. The cached PaddleOCR runs
reported zero output-limit caps and zero errors. Vision took 8.48 seconds
across both draws, excluding compilation and scoring.
[L52 comparator](ext-mc16-paddle-r400-20261219.md) ·
[L61 comparator](ext-b200d-paddle-l61-20261220.md).

| Draw | Vision minus PaddleOCR character similarity (95% interval, points) | Vision minus PaddleOCR exact-word F1 (95% interval, points) |
| --- | ---: | ---: |
| L52 | −28.15 (−42.40 to −13.28) | −3.19 (−5.28 to −0.93) |
| L61 | −16.61 (−27.36 to −7.76) | −8.42 (−10.66 to −6.34) |

PaddleOCR led on both measures. The smaller word F1 gaps matter for keyword
search because that metric ignores word order. The page-level scores combine
languages and give no separate estimate for finding Kanak or Mota headwords.

[Aggregate scores and settings](ext-l52-l61-apple-vision-20261222.json).

## Measurement card

- **Truth.** All 21 L52 pages and 20 L61 pages use pinned, external Wikisource
  ProofreadPage level 3 references (Tier 2). Scoring used the original
  frozen reference bytes and transcription conventions.
- **Selection.** Both frozen draws were scored in full. Every scan and reference
  matched its registered SHA-256. Both cached comparator pack fingerprints
  and each page's image receipt matched the corresponding frozen draw.
- **Comparison.** Vision used accurate whole-page recognition, language correction,
  automatic language detection and the system default revision. Text followed
  Vision observation order. PaddleOCR used its recorded whole-page Colab T4 runs.
  Both used the same extension scorer with equal weight per page.
  [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/ocr_panel_score.py).
- **Noise and scope.** Two offline passes reproduced the page scores and paired
  summaries, including the published PaddleOCR means. The intervals resample
  paired pages 10,000 times with seed 52 and describe these two draws. Vision
  ran once. No per-language or layout-specific scores were measured.
