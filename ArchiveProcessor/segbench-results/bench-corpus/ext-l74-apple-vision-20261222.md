# Apple Vision on a 1945 Papiamentu–Dutch dictionary

December 22, 2026 · L74 · 40 pages · macOS 27.2.1 · $0

| Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
|---:|---:|---:|
| 40/40 | 94.38% (94.12–94.64%) | 84.77% (83.39–86.22%) |

Apple Vision gave a readable starting point on this bilingual dictionary.
Before relying on keyword search, check whether it finds known headwords
on their scanned pages. The score combines both languages and does not
measure headword recall separately. [Aggregate data](ext-l74-apple-vision-20261222.json).

## Measurement card

- **Draw and reference.** All 40 pages of the frozen L74 draw, using the
  Tier 1 human-reviewed diplomatic transcription published by DBNL.
  All 40 scan and 40 reference fingerprints matched the reviewed manifest.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Reading and scoring.** One Vision request per frozen scan, using the
  system default revision, accurate recognition, automatic language
  detection and language correction. The scorer joined top candidates in
  Vision observation order and averaged normalized edit similarity and
  exact-word F1 across the draw. All requests succeeded. Two offline passes
  produced byte-identical scores.
  [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift) ·
  [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Uncertainty.** The intervals resample pages from this edition 10,000
  times with seed 52. They describe variation within the sampled edition.
