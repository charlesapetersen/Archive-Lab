# W52.bench-expand-local · Apple Vision on 16 newly frozen strata (b15) + 8 new b13 PaddleOCR pairs

Ran Apple Vision on all 16 newly frozen extension strata missing a Vision score (203 pages, 202 with text, 0 stalls, 1 skipped for missing hash-verified inputs: `N297`): `L186`, `L187`, `N309`, `L188`, `N310`, `L189`, `L190`, `N312`, `N311`, `N313`, `N314`, `N315`, `N316`, `N317`, `N318`, and `L192`. None of the 16 have cached PaddleOCR-VL-1.6 receipts yet (0/16 paired). Re-reported earlier slices (`vision-20261224`, `b2`–`b14`): `b13` gained **8 newly cached PaddleOCR-VL-1.6 exact-receipt pairs** (`N283`, `N258`, `N286`, `N288`, `N290`, `N298`, `N300`, `N302` from `ext-mc160-paddle-r100-auto-20261225.json`) and dropped withdrawn `N305` (withdrawn by `f24efd49c`, replaced by `N314`), moving `b13` from 4/44 to **12/43 paired** (PaddleOCR led 3, Vision led 5, 4 inconclusive). Date-only diffs on `vision-20261224`, `b2`, `b6`, `b10` reverted. The [b15 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b15.md) and updated [b13 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b13.md) record the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b15` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261225-b15` and re-report `vision-20261224` and `b2`–`b14` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (b15, Vision only, not paired).**
  - `L186`: 12/12 text, 94.87% char sim (95% CI 94.29%–95.41%), 87.58% F1 (95% CI 85.88%–89.27%), 2.11s.
  - `L187`: 12/12 text, 97.57% char sim (95% CI 96.46%–98.33%), 95.93% F1 (95% CI 94.89%–96.82%), 2.38s.
  - `N309`: 12/12 text, 62.99% char sim (95% CI 61.11%–64.59%), 17.02% F1 (95% CI 15.30%–19.21%), 2.21s.
  - `L188`: 11/11 text, 94.53% char sim (95% CI 92.70%–96.14%), 84.20% F1 (95% CI 79.18%–88.60%), 1.83s.
  - `N310`: 12/12 text, 38.99% char sim (95% CI 34.20%–45.01%), 94.74% F1 (95% CI 93.42%–95.95%), 1.72s.
  - `L189`: 10/10 text, 65.72% char sim (95% CI 57.30%–74.38%), 84.50% F1 (95% CI 80.43%–88.15%), 2.6s.
  - `L190`: 11/11 text, 96.41% char sim (95% CI 93.80%–97.91%), 95.05% F1 (95% CI 94.35%–95.74%), 2.52s.
  - `N312`: 12/12 text, 52.89% char sim (95% CI 40.55%–64.09%), 48.42% F1 (95% CI 34.53%–61.34%), 2.94s.
  - `N311`: 12/12 text, 8.79% char sim (95% CI 5.39%–12.27%), 0.00% F1 (95% CI 0.00%–0.00%), 2.93s.
  - `N313`: 12/12 text, 11.88% char sim (95% CI 8.16%–15.93%), 1.06% F1 (95% CI 0.27%–1.98%), 2.36s.
  - `N314`: 13/13 text, 92.26% char sim (95% CI 91.67%–92.86%), 70.29% F1 (95% CI 68.25%–72.17%), 2.78s.
  - `N315`: 17/18 text, 3.88% char sim (95% CI 2.67%–5.09%), 0.00% F1 (95% CI 0.00%–0.00%), 2.45s.
  - `N316`: 20/20 text, 5.30% char sim (95% CI 4.27%–6.36%), 0.00% F1 (95% CI 0.00%–0.00%), 2.38s.
  - `N317`: 12/12 text, 73.22% char sim (95% CI 68.07%–78.48%), 44.01% F1 (95% CI 36.93%–51.93%), 2.95s.
  - `N318`: 12/12 text, 7.47% char sim (95% CI 4.87%–10.16%), 3.48% F1 (95% CI 2.37%–4.90%), 2.24s.
  - `L192`: 12/12 text, 94.66% char sim (95% CI 93.81%–95.41%), 86.42% F1 (95% CI 82.56%–89.76%), 1.66s.
- **New PaddleOCR-VL-1.6 exact-receipt pairs in `b13` (+8, `ext-mc160-paddle-r100-auto-20261225.json`).**
  - `N283`: Paddle 2.97%, Vision minus Paddle +3.59 pp (+0.79 to +6.13)
  - `N258`: Paddle 90.61%, Vision minus Paddle +0.54 pp (-1.59 to +3.54)
  - `N286`: Paddle 5.62%, Vision minus Paddle -1.72 pp (-15.46 to +10.30)
  - `N288`: Paddle 50.40%, Vision minus Paddle +7.34 pp (-8.77 to +22.43)
  - `N290`: Paddle 23.41%, Vision minus Paddle +9.47 pp (+0.59 to +22.51)
  - `N298`: Paddle 10.82%, Vision minus Paddle +30.32 pp (+19.52 to +42.23)
  - `N300`: Paddle 2.79%, Vision minus Paddle +4.60 pp (+0.79 to +7.84)
  - `N302`: Paddle 5.68%, Vision minus Paddle -5.22 pp (-6.29 to -3.78)
- **Earlier slices re-reported (no other new pairs).** `vision-20261224` (93/95), `b2` (12/13), `b3` (2/2), `b4` (3/4), `b5` (3/3), `b6` (1/1), `b7` (12/16), `b8` (2/2), `b9` (1/1), `b10` (0/1), `b11` (14/18), `b12` (2/2), `b13` (12/43), `b14` (0/3).
- **No stalls.** Exited 0 in batch mode; `N297` skipped (12 pages missing hash-verified image/reference). `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b15_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b15`: 16, `b14`: 3, `b13`: 31, `b11`: 4, `b10`: 1, `b7`: 4, `b4`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata (and revisit `N297` once its hash-verified inputs are present).
