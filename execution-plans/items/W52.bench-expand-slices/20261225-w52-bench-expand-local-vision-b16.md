# W52.bench-expand-local · Apple Vision on 2 newly frozen strata (b16)

Ran Apple Vision on the 2 newly frozen extension strata missing a Vision score (24 pages, 24 with text, 0 stalls, 1 skipped for missing hash-verified inputs: `N297`): `L191` and `N319`. Neither has cached PaddleOCR-VL-1.6 receipts yet (0/2 paired). Re-reported earlier slices (`vision-20261224`, `b2`–`b15`): no new PaddleOCR-VL-1.6 exact-receipt pairs were available; date-only diffs on `vision-20261224`, `b2`, `b6`, `b10` reverted. The [b16 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b16.md) records the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b16` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261225-b16` and re-report `vision-20261224` and `b2`–`b15` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (b16, Vision only, not paired).**
  - `L191` (Maguindanao Cartilla 1887, Tier 2): 12/12 text, 91.10% char sim (95% CI 89.33%–92.96%), 50.55% F1 (95% CI 34.86%–65.01%), 1.18s.
  - `N319` (Braj Bhasha Rahim-Kavitavali 1926, Tier 1): 12/12 text, 84.18% char sim (95% CI 83.13%–85.09%), 73.43% F1 (95% CI 71.41%–75.34%), 1.91s.
- **Earlier slices re-reported (no new pairs).** `vision-20261224` (93/95), `b2` (12/13), `b3` (2/2), `b4` (3/4), `b5` (3/3), `b6` (1/1), `b7` (12/16), `b8` (2/2), `b9` (1/1), `b10` (0/1), `b11` (14/18), `b12` (2/2), `b13` (12/43), `b14` (0/3), `b15` (0/16).
- **No stalls.** Exited 0 in batch mode; `N297` skipped (12 pages missing hash-verified image/reference). `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b16_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b16`: 2, `b15`: 16, `b14`: 3, `b13`: 31, `b11`: 4, `b10`: 1, `b7`: 4, `b4`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata (and revisit `N297` once its hash-verified inputs are present).
