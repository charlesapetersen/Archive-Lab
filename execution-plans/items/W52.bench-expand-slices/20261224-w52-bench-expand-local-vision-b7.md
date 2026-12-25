# W52.bench-expand-local · Apple Vision on 16 newly frozen strata (b7) and 26 new PaddleOCR pairs

Ran Apple Vision on all 16 newly frozen extension strata missing a Vision score (275 pages, 254 with text, 0 stalls, 0 skips): `N248`, `N250`, `N251`, `N252`, `N253`, `N254`, `N255`, `N256`, `N257`, `N259`, `L156`, `L157`, `N260`, `N262`, `N263`, and `N264`. Three (`N248`, `N250`, `N253`) immediately paired page by page with verified cached PaddleOCR-VL-1.6 receipts. Also re-ran `report` on earlier slices to pick up 26 newly verified exact-receipt PaddleOCR-VL-1.6 pairs (`vision-20261224`: 73 → 89, `b2`: 0 → 8, `b3`: 0 → 1, `b6`: 0 → 1). The [b7 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b7.md) records the draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b7` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261224-b7` (and `report --name` on `vision-20261224`, `b2`, `b3`, `b6`) with the bench Python environment.
- **Script fixes.** `ext_vision_sweep.py`: `_score_stratum` falls back to `r['char_count']` when `'truth_chars'` is absent (needed for `N248`); `report_slice` skips strata no longer in `manifest-ext-v1.jsonl` (withdrawn `N235`, `4ea882684`), so `b2` now reports 13 strata / 303 pages.
- **New pairs (29 total across all cards).**
  - `vision-20261224` (89/95 paired, +16): `L148`, `L150`, `L151`, `L152`, `L153`, `N208`–`N217`, `N219`. (`N180` still fails `paddle_pairs`.)
  - `vision-20261224-b2` (8/13 paired, +8): `L155`, `N228`–`N234`. (`L154` fails `paddle_pairs`; `N235` withdrawn.)
  - `vision-20261224-b3` (1/2 paired, +1): `N236`.
  - `vision-20261224-b6` (1/1 paired, +1): `N246`.
  - `vision-20261224-b7` (3/16 paired, +3): `N248` (+32.55 pts), `N250` (+11.26 pts), `N253` (+0.69 pts).
  - `vision-20261224-b4` (0/4) and `b5` (0/3): no PaddleOCR result rows yet.
- **No stalls.** All 16 strata exited 0 in batch mode; zero skipped. `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261224-b7_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b7`: 13, `b5`: 3, `b4`: 4, `b3`: 1, `b2`: 5, `vision-20261224`: 6) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
