# W52.bench-expand-local · Apple Vision on 14 unscored strata (b2)

All 14 frozen extension strata newly missing a Vision score (313 pages: N223, L154, N224, N225, N228, L155, N227, N231, N229, N230, N232, N233, N234, N235) were run; text came back on 258 pages, and 0 paired with cached PaddleOCR-VL-1.6 (none have PaddleOCR results yet). The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b2.md) records each draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b2` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261224-b2` with the bench Python environment.
- **No stalls.** All 14 strata exited 0 in batch mode (~68 s total across 313 pages); zero skipped.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261224-b2_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the 8 strata from `vision-20261224` whose cached `mc130` PaddleOCR-VL-1.6 receipts now verify (`N194`, `N195`, `N196`, `N198`, `N197`, `L146`, `N200`, `N199` against `ext-mc130-paddle-r100-auto-20261224.json`), pair these 14 once PaddleOCR reads arrive, and sweep any newly frozen strata.
