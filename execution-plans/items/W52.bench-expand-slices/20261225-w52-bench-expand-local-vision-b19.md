# W52.bench-expand-local · Apple Vision sweep on 6 newly frozen strata (b19)

Ran Apple Vision on all 6 newly frozen unscored extension strata (`L197`, `L198`, `L199`, `L200`, `N322`, `N323`; 72 pages, 72 with text, 0 stalls, 0 skipped), leaving `missing_strata() == []`. None of the 6 strata has a cached PaddleOCR-VL-1.6 exact-receipt pair yet (0/6 paired). Re-reported earlier slices (`vision-20261224`, `b2`–`b18`): no new PaddleOCR-VL-1.6 exact-receipt pairs were available; date-only diffs on `vision-20261224`, `b2`, `b6`, `b10` reverted. The [b19 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b19.md) records the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b19` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261225-b19` and re-report `vision-20261224` and `b2`–`b18` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (b19, Vision only, not paired).**
  - `L197` (Tier 2): 12/12 text, 86.53% char sim (95% CI 82.04%–90.93%), 87.71% F1 (95% CI 85.50%–89.82%), 3.67s.
  - `L198` (Tier 2): 12/12 text, 51.41% char sim (95% CI 44.30%–61.13%), 50.61% F1 (95% CI 43.95%–59.01%), 2.78s.
  - `L199` (Tier 2): 12/12 text, 70.53% char sim (95% CI 54.38%–85.62%), 60.23% F1 (95% CI 53.25%–66.97%), 2.27s.
  - `L200` (Tier 2): 12/12 text, 92.94% char sim (95% CI 89.55%–95.64%), 88.87% F1 (95% CI 86.76%–91.00%), 1.85s.
  - `N322` (Tier 2): 12/12 text, 32.54% char sim (95% CI 31.79%–33.33%), 0.00% F1 (95% CI 0.00%–0.00%), 1.94s.
  - `N323` (Tier 2): 12/12 text, 4.87% char sim (95% CI 3.00%–7.43%), 0.44% F1 (95% CI 0.12%–0.86%), 3.40s.
- **Earlier slices re-reported (no new pairs).** `vision-20261224` (93/95), `b2` (12/13), `b3` (2/2), `b4` (3/4), `b5` (3/3), `b6` (1/1), `b7` (12/16), `b8` (2/2), `b9` (1/1), `b10` (0/1), `b11` (14/18), `b12` (2/2), `b13` (12/43), `b14` (0/3), `b15` (0/16), `b16` (0/2), `b17` (0/1), `b18` (0/6).
- **No stalls.** Exited 0 in batch mode; `missing_strata()` is now `[]`. `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b19_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b19`: 6, `b18`: 6, `b17`: 1, `b16`: 2, `b15`: 16, `b14`: 3, `b13`: 31, `b11`: 4, `b10`: 1, `b7`: 4, `b4`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
