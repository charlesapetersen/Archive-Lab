# Apple Vision on Quechua–English letterpress and Portuguese trial manuscripts

December 22, 2026 · 80 frozen pages · macOS 27.2.1 · $0

| Draw and reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
| --- | ---: | ---: | ---: |
| L63 Quechua–English letterpress · Apple Vision (Mac) | 40/40 | 70.70% (65.50%–75.68%) | 92.85% (91.53%–93.76%) |
| L63 · [OvisOCR3 (Colab T4)](ext-mc36c-ov-l63-n97-20261220.md) | 40/40 | 81.07% (74.68%–86.76%) | 95.18% (94.71%–95.62%) |
| L64 Portuguese trial manuscripts · Apple Vision (Mac) | 40/40 | 42.85% (35.98%–49.58%) | 20.33% (15.96%–24.82%) |
| L64 · [PaddleOCR-VL 1.6 (Colab T4)](ext-b207b-paddle-l64-20261220.md) | 40/40 | 56.19% (49.01%–62.57%) | 30.05% (24.91%–35.07%) |

Vision took 6.34 seconds on L63 and 6.71 seconds on L64, excluding compilation
and scoring. OvisOCR3 led Vision on L63 by 10.37 percentage points in
character similarity (paired 95% interval 3.59–17.13) and 2.34 points in
exact-word F1 (1.52–3.49). PaddleOCR led Vision on L64 by 13.34 points in
character similarity (7.18–19.42) and 9.72 points in exact-word F1
(6.40–13.25). Four PaddleOCR replies hit the output limit and their saved
text contributes to the comparison.
[Aggregate scores and run settings](ext-l63-l64-apple-vision-20261222.json).

## Measurement card

- **Truth and selection.** L63 contains 40 consecutive pages of 1871
  bilingual verse drama with two-contributor Wikisource validation. L64
  contains 40 Portuguese trial manuscript pages dated 1587–1683 with
  transcriptions by named paleographers. Both draws have Tier 1 independent
  references. Every scan and reference matched the frozen registry. The
  run included every page in both draws.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Comparison.** Vision ran under the Mac heavy lock with one accurate
  request per whole scan, system default revision, automatic language
  detection and language correction. The runner joined the top candidates
  in Vision observation order. The saved comparison manifests and OCR
  receipts matched the same inputs. Each page received equal weight under
  the extension scoring profile. Exact-word F1 compares word counts without
  regard to reading order.
  [Vision runner](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/ocr_panel_score.py).
- **Noise.** The 95% intervals resample whole pages 10,000 times with seed 52.
  The paired intervals compare both readings on each same page. Two offline
  scoring passes produced identical aggregates and page scores. Inference
  ran once. The slice used zero Colab units and made zero API calls.
- **Scope.** L63 measures one bilingual edition with parallel verse columns.
  Its exact-word F1 supports trying Vision for keyword search, with reading
  order checked on the scan before quoting. L64 measures one collection of
  trial records. Even the stronger compared route had low exact-word F1, so
  both readings can miss search terms in similar records.
