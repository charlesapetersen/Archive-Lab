# Apple Vision on four historical manuscripts

December 22, 2026 · 140 pages · macOS 27.2.1 · $0

| Frozen draw | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
|---|---:|---:|---:|
| L76 · Muisca–Spanish *Vocabulario Mosco* | 40/40 | 78.85% (77.25–80.27%) | 44.52% (42.57–46.44%) |
| L77 · English Civil War petitions | 20/20 | 30.27% (25.25–35.57%) | 14.05% (10.46–18.21%) |
| N108 · Finnish *Codex Aitolahti* land law | 40/40 | 12.16% (10.74–13.58%) | 1.26% (0.95–1.60%) |
| N111 · Slovenian *Pogovor o čebelnih rojih* | 40/40 | 24.14% (21.12–27.33%) | 12.97% (11.32–14.66%) |

All pages yielded text. Even the vocabulary, with the highest character
similarity of the four draws, reached only 44.52% exact-word F1 across both
languages. Verify known spellings against the scans before relying on keyword
search. The run did not measure Muisca headword recall separately.
[Aggregate data](ext-apple-vision-hands-20261222.json).

## Measurement card

- **Truth and selection.** Scored every page in each already frozen draw.
  The references come from the Colección Mutis scholarly edition, the
  University of Nottingham AHRC Civil War Petitions project, the Finnish
  Literature Society diplomatic edition and the Jožef Stefan Institute IMP
  diplomatic edition, respectively. Apple Vision and ABBYY played no role
  in choosing pages or drafting references. No new owner adjudication was
  performed. All 140 image and 140 reference fingerprints matched.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Comparison.** One whole-scan Apple Vision request per page with the
  system default revision, accurate recognition, automatic language
  detection and language correction. The existing extension scorer joined
  top candidates in observation order and averaged normalized edit similarity
  and exact-word F1 by page. All 140 requests succeeded. These are four
  extension draws, with no new owner96 or public895 runs and no complete
  matching Mac PaddleOCR-VL 1.6 receipts. [Vision helper](../../scripts/segbench/ocr_auto_boxes.swift)
  · [Extension scorer](../../scripts/segbench/corpus/ext_vision_sweep.py).
- **Noise and scope.** The 95% intervals resample pages within each draw
  10,000 times with seed 52. Two scoring passes from the same saved
  observations were byte-identical. Inference ran once, so the rerun floor
  and paired differences against competing readers remain unmeasured.
  Each result applies to the tested witness or collection and Vision
  settings. The scores combine recognition and reading-order errors.
