# W52.bench-expand-local · Apple Vision sweep on 3 newly frozen strata (b23)

Ran Apple Vision on 3 of the 4 newly frozen unscored extension strata at baseline `c5a4f17da` (`N419`, `N420`, `N421`; 35 pages, 35 with text, 0 stalls, 0 skipped). `N418` was skipped (0/11 located: `/Users/cp1/Models/archive-suite/bench-corpus/extension-v1/kept/N418` does not exist on this Mac). 0 of the 3 paired with cached PaddleOCR-VL-1.6 exact receipts. The [b23 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b23.md) records the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b23 --strata N419,N420,N421` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261225-b23` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **b23 summary (3 strata, 35 pages, 0 paired).**
  - `N419` (Tier 2, 12/12): Vision 10.08% NES, 15.51% word F1.
  - `N420` (Tier 1, 11/11): Vision 29.84% NES, 10.38% word F1.
  - `N421` (Tier 2, 12/12): Vision 88.00% NES, 72.76% word F1.
- **Note on `vision-20261225-b22`.** An existing `W52.bench-expand-local-vision-20261225-b22_NoBackup/plan.json` listed only `N418` (skipped), so this slice used a fresh batch name `vision-20261225-b23`.
- **Validation.** `test_gt_integrity.py` passed (17/17 OK, 13,217 pages). Exited 0 in batch mode; `missing_strata()` is `['N418']` pending mirror sync of `kept/N418`.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261225-b23_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Mirror/locate `N418` and run Vision once present; sweep any newly frozen strata; pair unpaired strata once verifiable PaddleOCR-VL-1.6 receipts exist.
