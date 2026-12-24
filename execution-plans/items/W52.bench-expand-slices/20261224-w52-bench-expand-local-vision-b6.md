# W52.bench-expand-local · Apple Vision on 1 newly frozen stratum (b6)

Ran Apple Vision on the 1 newly frozen extension stratum missing a Vision score (15 pages: `N246` Persian Qajar administrative letters, Yale MS 235, 15 pp). Text came back on all 15 pages; 0 paired with cached PaddleOCR-VL-1.6 (none available yet). Re-checked `vision-20261224` (73 paired, 22 unpaired; `N180` candidate receipt in `mc126-paddle-r100-auto-20261224` still fails `paddle_pairs`), `vision-20261224-b2` (0 paired, 14 unpaired), `vision-20261224-b3` (0 paired, 2 unpaired), `vision-20261224-b4` (0 paired, 4 unpaired), and `vision-20261224-b5` (0 paired, 3 unpaired); no new cached PaddleOCR-VL-1.6 pairs verified. The [b6 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b6.md) records the draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b6` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261224-b6` with the bench Python environment.
- **No stalls.** `N246` exited 0 in batch mode (3.29s); zero skipped. `test_gt_integrity.py` passed 15/15 OK.
- **Results (b6).** `N246` (Tier 1, 15/15 with text): NES 16.04%, word F1 0.44% (1,282 / 7,647 chars).
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261224-b6_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the 1 stratum from `vision-20261224-b6`, 3 from `b5`, 4 from `b4`, 2 from `b3`, 14 from `b2`, and the remaining 22 unpaired strata from `vision-20261224` once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
