# W52.bench-expand-local · Apple Vision on 3 newly frozen strata (b5)

Ran Apple Vision on the 3 newly frozen extension strata missing a Vision score (50 pages: `N243` Khasi printed book *Ka Niam jong ki Khasi* 1897, 14 pp; `N244` Kapampangan printed cookbook 1934, 25 pp; `N245` Bactrian leather manuscripts IEDC, 11 pp). Text came back on all 50 pages; 0 paired with cached PaddleOCR-VL-1.6 (none available yet). Re-checked `vision-20261224` (73 paired, 22 unpaired), `vision-20261224-b2` (0 paired, 14 unpaired), `vision-20261224-b3` (0 paired, 2 unpaired), and `vision-20261224-b4` (0 paired, 4 unpaired); no new cached PaddleOCR-VL-1.6 pairs verified. The [b5 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b5.md) records each draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b5` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261224-b5` with the bench Python environment.
- **No stalls.** All 3 strata exited 0 in batch mode (`N243`: 3.94s, `N244`: 4.91s, `N245`: 3.9s); zero skipped. `test_gt_integrity.py` passed 15/15 OK.
- **Results (b5).** `N243` (Tier 1, 14/14 with text): NES 97.68%, word F1 94.36% (14,040 / 17,782 chars). `N244` (Tier 1, 25/25 with text): NES 97.24%, word F1 90.14% (22,771 / 27,314 chars). `N245` (Tier 1, 11/11 with text): NES 6.28%, word F1 0.00% (3,862 / 22,239 chars).
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261224-b5_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the 3 strata from `vision-20261224-b5`, 4 from `b4`, 2 from `b3`, 14 from `b2`, and the remaining 22 unpaired strata from `vision-20261224` once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
