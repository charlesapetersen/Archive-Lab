# Apple Vision and OvisOCR3 on historical Cyrillic print

December 22, 2026 · 88 frozen pages · macOS 27.2.1 · $0 in new inference costs

| Frozen draw | Apple Vision character similarity | OvisOCR3 character similarity | Apple Vision exact-word F1 | OvisOCR3 exact-word F1 |
| --- | ---: | ---: | ---: | ---: |
| Belarusian books, 1921–1938 (N76, 20 pages) | 92.81% | 96.39% | 73.00% | 84.96% |
| Ukrainian memoir, 1937 (N79, 40 pages) | 98.19% | 96.79% | 92.39% | 84.91% |
| Pre-reform Russian periodical, 1870 (N80, 28 pages) | 89.97% | 96.19% | 55.00% | 88.95% |

Both readers returned text on every page. Vision ran in 17.34 seconds across the
three draws, excluding compilation and scoring. The cached OvisOCR3 runs used
Colab T4. [Belarusian comparison](ext-b104b-ov-n76-20261219.md) ·
[Ukrainian comparison](ext-mc02-ov-r100-20261219.md) ·
[Russian comparison](ext-mc08-ov-r300-20261219.md).

| Draw | Vision minus OvisOCR3 character similarity (95% interval, points) | Vision minus OvisOCR3 exact-word F1 (95% interval, points) |
| --- | ---: | ---: |
| N76 | −3.58 (−5.14 to −2.43) | −11.96 (−14.20 to −9.66) |
| N79 | +1.40 (+1.22 to +1.57) | +7.49 (+6.74 to +8.20) |
| N80 | −6.22 (−6.54 to −5.90) | −33.95 (−35.44 to −32.42) |

For keyword search, the choice depends on the spelling used in the collection.
The Belarusian references contained 712 occurrences of **ў**. Vision output
contained zero and OvisOCR3 output 691. On pre-reform Russian, Vision output
zero **ѣ** and 75 **ъ**, against 991 and 2,245 in the references and 968 and
2,219 in OvisOCR3. On the Ukrainian memoir, Vision output 182 **ґ**, against
214 in the references and zero in OvisOCR3. These are occurrence counts
without alignment and include both cases. They show which letters occur in
each output. Check known names in their original spelling before relying on search.

[Aggregate scores and settings](ext-n76-n79-n80-apple-vision-20261222.json).

## Measurement card

- **Truth.** The Belarusian, Ukrainian, and Russian Wikisource communities
  independently verified the references through ProofreadPage. The frozen
  references retain historical orthography and reflect editorial choices such
  as joining some line-end hyphens. These three draws use Tier 1 truth.
- **Selection.** Compared the complete existing draws. All 88 scans and
  references matched their registered hashes. The cached comparison manifests
  and image receipts matched those same inputs.
- **Comparison.** Vision read whole pages with accurate recognition, language
  correction, automatic language detection, and the OS default revision.
  Text followed Vision observation order. The cached whole-page OvisOCR3 runs
  used the settings in their measurement cards with zero caps or runtime errors.
  Both outputs used the same extension scorer and equal weighting per page.
  [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/ocr_panel_score.py).
- **Noise.** Paired 95% intervals resampled pages 10,000 times with seed 52.
  Two offline scoring passes reproduced aggregate and page scores, including
  the published OvisOCR3 means. Vision inference ran once, so variation across
  repeated OCR runs was unmeasured.
- **Scope.** The findings cover these three historical print draws. Exact-word
  F1 checks word identity without accounting for word order. No new Owner-96
  or public-895 run was part of this extension comparison.
