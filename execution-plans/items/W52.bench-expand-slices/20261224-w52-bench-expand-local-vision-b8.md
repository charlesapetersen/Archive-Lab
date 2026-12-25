# W52.bench-expand-local · Apple Vision on 2 newly frozen strata (b8)

Ran Apple Vision on both newly frozen extension strata missing a Vision score (43 pages, 43 with text, 0 stalls, 0 skips): `N265` (Buginese, Bugi, Tier 1, 13 pages) and `N266` (Pali, Sinh, Tier 2, 30 pages). Neither has a cached PaddleOCR-VL-1.6 receipt yet. The [b8 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b8.md) records the draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b8` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261224-b8` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (Vision only, not paired).**
  - `N265` (Buginese, Bugi, Tier 1): 13/13 pages with text, char similarity 19.60%, exact-word F1 8.34% (2.99s wall).
  - `N266` (Pali, Sinh, Tier 2): 30/30 pages with text, char similarity 8.47%, exact-word F1 3.57% (5.95s wall).
- **No stalls.** Both strata exited 0 in batch mode; zero skipped. `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261224-b8_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b8`: 2, `b7`: 13, `b5`: 3, `b4`: 4, `b3`: 1, `b2`: 5, `vision-20261224`: 6) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
