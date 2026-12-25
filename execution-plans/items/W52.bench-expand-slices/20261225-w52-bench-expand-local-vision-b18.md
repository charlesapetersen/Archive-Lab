# W52.bench-expand-local · Apple Vision sweep on 6 newly frozen strata (b18)

Ran Apple Vision on all 6 newly frozen unscored extension strata (`L193`, `L194`, `L195`, `L196`, `N320`, `N321`; 72 pages, 72 with text, 0 stalls, 0 skipped), leaving `missing_strata() == []`. None of the 6 strata has a cached PaddleOCR-VL-1.6 exact-receipt pair yet (0/6 paired). Re-reported earlier slices (`vision-20261224`, `b2`–`b17`): no new PaddleOCR-VL-1.6 exact-receipt pairs were available; date-only diffs on `vision-20261224`, `b2`, `b6`, `b10` reverted. The [b18 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b18.md) records the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b18` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261225-b18` and re-report `vision-20261224` and `b2`–`b17` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (b18, Vision only, not paired).**
  - `L193` (Tier 2): 12/12 text, 96.71% char sim (95% CI 95.43%–97.72%), 91.63% F1 (95% CI 90.18%–92.87%), 4.74s.
  - `L194` (Tier 2): 12/12 text, 89.64% char sim (95% CI 77.29%–97.42%), 94.76% F1 (95% CI 93.20%–96.16%), 4.12s.
  - `L195` (Tier 2): 12/12 text, 97.03% char sim (95% CI 96.51%–97.49%), 96.89% F1 (95% CI 95.71%–97.90%), 3.47s.
  - `L196` (Tier 2): 12/12 text, 89.14% char sim (95% CI 84.81%–92.90%), 91.70% F1 (95% CI 89.32%–93.96%), 4.18s.
  - `N320` (Tier 2): 12/12 text, 79.01% char sim (95% CI 76.64%–81.13%), 68.17% F1 (95% CI 65.22%–70.56%), 2.98s.
  - `N321` (Tier 2): 12/12 text, 7.22% char sim (95% CI 4.83%–9.46%), 1.65% F1 (95% CI 1.00%–2.28%), 1.85s.
- **Earlier slices re-reported (no new pairs).** `vision-20261224` (93/95), `b2` (12/13), `b3` (2/2), `b4` (3/4), `b5` (3/3), `b6` (1/1), `b7` (12/16), `b8` (2/2), `b9` (1/1), `b10` (0/1), `b11` (14/18), `b12` (2/2), `b13` (12/43), `b14` (0/3), `b15` (0/16), `b16` (0/2), `b17` (0/1).
- **No stalls.** Exited 0 in batch mode; `missing_strata()` is now `[]`. `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b18_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b18`: 6, `b17`: 1, `b16`: 2, `b15`: 16, `b14`: 3, `b13`: 31, `b11`: 4, `b10`: 1, `b7`: 4, `b4`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
