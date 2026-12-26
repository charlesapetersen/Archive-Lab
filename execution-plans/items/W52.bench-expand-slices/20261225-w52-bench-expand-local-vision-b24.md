# W52.bench-expand-local · Apple Vision sweep on 4 newly frozen strata (b24)

Ran Apple Vision on all 4 newly frozen unscored extension strata at baseline `ac26b836c` (`N422`, `N423`, `N424`, `N425`; 49 pages, 49 with text, 0 stalls, 0 skipped). 0 of the 4 paired with cached PaddleOCR-VL-1.6 exact receipts. The [b24 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b24.md) records the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b24 --strata N422,N423,N424,N425` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261225-b24` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **b24 summary (4 strata, 49 pages, 0 paired).**
  - `N422` (Tier 1, 12/12): Vision 91.93% NES, 63.32% word F1.
  - `N423` (Tier 1, 13/13): Vision 97.16% NES, 91.79% word F1.
  - `N424` (Tier 2, 12/12): Vision 87.54% NES, 83.47% word F1.
  - `N425` (Tier 2, 12/12): Vision 45.10% NES, 90.10% word F1.
- **Validation.** `test_gt_integrity.py` passed (`python -m unittest -v test_gt_integrity.py`, 17/17 OK, 13,266 pages). `missing_strata()` is `['N418']` pending mirror sync of `kept/N418` (absent on this Mac).
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261225-b24_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Mirror/locate `N418` and run Vision once present; sweep any newly frozen strata; pair unpaired strata once verifiable PaddleOCR-VL-1.6 receipts exist.
