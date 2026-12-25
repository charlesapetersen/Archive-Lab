# W52.bench-expand-local · Apple Vision on 1 newly frozen stratum (b9)

Ran Apple Vision on the 1 newly frozen extension stratum missing a Vision score (19 pages, 19 with text, 0 stalls, 0 skips): `N267` (Eastern Turki / late Chagatai, ATMO Jarring Prov. 351 Handbook of Medicine, Tier 1, 19 pages). It has no cached PaddleOCR-VL-1.6 receipt yet. Re-checked all earlier slices (`vision-20261224`, `b2`–`b8`) for newly cached PaddleOCR-VL-1.6 pairs; none added. The [b9 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b9.md) records the draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b9` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261224-b9` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (Vision only, not paired).**
  - `N267` (Eastern Turki / late Chagatai, Tier 1): 19/19 pages with text, char similarity 52.73%, exact-word F1 7.44% (2.78s wall).
- **Earlier slices re-checked (no new pairs).** `vision-20261224` (89/95), `b2` (8/13), `b3` (1/2), `b4` (0/4), `b5` (0/3), `b6` (1/1), `b7` (3/16), `b8` (0/2).
- **No stalls.** Exited 0 in batch mode; zero skipped. `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261224-b9_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b9`: 1, `b8`: 2, `b7`: 13, `b5`: 3, `b4`: 4, `b3`: 1, `b2`: 5, `vision-20261224`: 6) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
