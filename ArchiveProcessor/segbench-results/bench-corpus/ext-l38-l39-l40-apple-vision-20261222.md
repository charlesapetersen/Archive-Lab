# Apple Vision on Czech, Hungarian, and Danish wartime and postwar typescripts

December 22, 2026 · 102 frozen pages · macOS 27.2.1 · $0

| Frozen draw | Apple Vision character similarity | Matched reader character similarity | Apple Vision exact-word F1 | Matched reader exact-word F1 |
| --- | ---: | ---: | ---: | ---: |
| Czech wartime and postwar typescripts (L38, 40 pages) | 80.05% | 96.27% [LightOnOCR-3 4B](ext-b28-lo-l38-n56-20261218.md) | 68.50% | 90.54% |
| Hungarian postwar testimony typescripts (L39, 30 pages) | 67.77% | 86.33% [OvisOCR3](ext-mc06-ov-r300-20261219.md) | 41.81% | 66.24% |
| Danish wartime diplomatic typescripts (L40, 32 pages) | 95.99% | 95.54% [PaddleOCR-VL-1.6](ext-mc10-paddle-r300-20261219.md) | 94.07% | 86.35% |

All six readings returned text on every page. Three sequential Vision runs took
28.52 seconds total, excluding compilation and scoring. In the Danish
comparison, Vision's exact-word F1 was 7.72 percentage points higher. The
character similarity interval included zero.

| Draw | Vision minus matched reader in character similarity (95% interval, points) | Vision minus matched reader in exact-word F1 (95% interval, points) |
| --- | ---: | ---: |
| L38 | −16.23 (−21.58 to −11.03) | −22.04 (−27.83 to −16.14) |
| L39 | −18.57 (−22.81 to −14.70) | −24.43 (−27.21 to −21.73) |
| L40 | +0.45 (−0.77 to +1.33) | +7.72 (+5.87 to +9.53) |

[Aggregate scores and settings](ext-l38-l39-l40-apple-vision-20261222.json).

## Measurement card

- **Truth and selection.** Used the full frozen draws, with independent
  human-verified references (Tier 1). All 102 images and references matched
  their registered fingerprints. The cached comparison manifests and image
  receipts matched the frozen inputs, and rescoring reproduced the published
  comparison means.
- **Settings.** One accurate, whole-page Vision request with automatic
  language detection, language correction, and the system default revision.
  Text follows Vision's observation order. Both sides used the extension
  scorer with equal weight per page. [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/ocr_panel_score.py).
- **Uncertainty.** Paired intervals resample the per-page score differences
  10,000 times with seed 52. Two offline passes reproduced the aggregate and
  page scores. Inference ran once and consumed zero API dollars and Colab units.
- **Scope.** Each comparison applies to its own draw and reader settings.
  The three comparison readers saw different material. Exact-word F1 counts
  matched words without testing their order. Check names and quotations
  against a representative sample of each collection before relying on search.
