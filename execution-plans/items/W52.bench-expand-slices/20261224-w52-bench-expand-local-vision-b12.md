# W52.bench-expand-local · Apple Vision on 2 newly frozen strata (b12)

Ran Apple Vision on both newly frozen extension strata missing a Vision score (34 pages, 34 with text, 0 stalls, 0 skips): `N281` and `L165`. Neither has cached PaddleOCR-VL-1.6 receipts yet (0/2 paired). Re-reported earlier slices (`vision-20261224`, `b2`–`b11`) with no new cached PaddleOCR-VL-1.6 exact-receipt pairs found. The [b12 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b12.md) records the draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b12` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261224-b12` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (b12, Vision only, not paired).**
  - `N281` (Dutch, Latn, Tier 1): 20/20 text, 44.10% char sim (95% CI 39.82%–48.65%), 23.20% F1 (95% CI 20.51%–25.87%), 4.17s.
  - `L165` (Portuguese, Latn, Tier 1): 14/14 text, 64.47% char sim (95% CI 57.74%–70.27%), 41.49% F1 (95% CI 36.01%–46.70%), 2.46s.
- **Earlier slices re-reported (no new pairs).** `vision-20261224` (93/95), `b2` (12/13), `b3` (1/2), `b4` (0/4), `b5` (2/3), `b6` (1/1), `b7` (8/16), `b8` (0/2), `b9` (0/1), `b10` (0/1), `b11` (0/18).
- **No stalls.** Exited 0 in batch mode; zero skipped. `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261224-b12_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b12`: 2, `b11`: 18, `b10`: 1, `b9`: 1, `b8`: 2, `b7`: 8, `b5`: 1, `b4`: 4, `b3`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
