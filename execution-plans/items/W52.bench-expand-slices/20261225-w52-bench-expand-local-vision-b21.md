# W52.bench-expand-local · Apple Vision sweep on 5 newly frozen strata (b21)

Ran Apple Vision on all 5 newly frozen unscored extension strata (`N413`, `N414`, `N415`, `N416`, `N417`; 59 pages, 59 with text, 0 stalls, 0 skipped), leaving `missing_strata() == []` at baseline `e2f823b52`. 0 of the 5 paired with cached PaddleOCR-VL-1.6 exact receipts. The [b21 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b21.md) records the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b21` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261225-b21` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **b21 summary (5 strata, 59 pages, 0 paired).**
  - `N413` (Tier 2, 12/12): Vision 62.13% NES, 34.94% word F1.
  - `N414` (Tier 2, 12/12): Vision 22.49% NES, 27.15% word F1.
  - `N415` (Tier 2, 12/12): Vision 61.53% NES, 72.93% word F1.
  - `N416` (Tier 1, 12/12): Vision 92.75% NES, 81.92% word F1.
  - `N417` (Tier 1, 11/11): Vision 90.47% NES, 73.88% word F1.
- **Validation.** `test_gt_integrity.py` passed (17/17 OK, 13,171 pages). Exited 0 in batch mode; `missing_strata()` is `[]`.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b21_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata (including `N418` which landed on `origin/main` while b21 was running).
