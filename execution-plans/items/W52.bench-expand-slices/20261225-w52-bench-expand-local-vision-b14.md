# W52.bench-expand-local · Apple Vision on 3 newly frozen strata (b14)

Ran Apple Vision on all 3 newly frozen extension strata missing a Vision score (38 pages, 38 with text, 0 stalls, 1 skipped for missing hash-verified inputs: `N297`): `N308`, `N307`, and `N306`. None of the 3 have cached PaddleOCR-VL-1.6 receipts yet (0/3 paired). Re-reported earlier slices (`vision-20261224`, `b2`–`b13`) with no new cached PaddleOCR-VL-1.6 exact-receipt pairs found (date-only diffs on `vision-20261224`, `b2`, `b6`, `b10` reverted). The [b14 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b14.md) records the draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b14` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261225-b14` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (b14, Vision only, not paired).**
  - `N308` (Romanian, Latn, Tier 2, WWI cursive diary): 14/14 text, 91.66% char sim (95% CI 90.92%–92.44%), 68.58% F1 (95% CI 66.28%–70.95%), 3.66s.
  - `N307` (Rajasthani/Dhundhari, Deva/Latn, Tier 1, 1898 dictionary): 12/12 text, 58.67% char sim (95% CI 44.13%–73.08%), 68.82% F1 (95% CI 66.31%–71.32%), 3.52s.
  - `N306` (Onondaga, Latn, Tier 2, 1859 dictionary): 12/12 text, 92.67% char sim (95% CI 91.74%–93.55%), 71.60% F1 (95% CI 69.35%–73.79%), 2.69s.
- **Earlier slices re-reported (no new pairs).** `vision-20261224` (93/95), `b2` (12/13), `b3` (2/2), `b4` (3/4), `b5` (3/3), `b6` (1/1), `b7` (12/16), `b8` (2/2), `b9` (1/1), `b10` (0/1), `b11` (14/18), `b12` (2/2), `b13` (4/44).
- **No stalls.** Exited 0 in batch mode; `N297` skipped (12 pages missing hash-verified image/reference). `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b14_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b14`: 3, `b13`: 40, `b11`: 4, `b10`: 1, `b7`: 4, `b4`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata (and revisit `N297` once its hash-verified inputs are present).
