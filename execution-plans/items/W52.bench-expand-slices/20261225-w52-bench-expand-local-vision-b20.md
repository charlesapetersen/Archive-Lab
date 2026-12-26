# W52.bench-expand-local · Apple Vision sweep on 91 newly frozen strata (b20) + 30 new PaddleOCR pairs

Ran Apple Vision on all 91 newly frozen unscored extension strata (`L201`–`L206`, `N324`–`N344`, `N345`–`N351`, `N353`–`N365`, `N367`–`N392`, `N394`–`N397`, `N399`–`N412`; 1,116 pages, 1,056 with text, 0 stalls, 0 skipped), leaving `missing_strata() == []`. 26 of the 91 b20 strata paired page-by-page with cached PaddleOCR-VL-1.6 exact receipts (PaddleOCR led on 16, Vision led on 1 [`N334`: +40.61 pts], 9 inconclusive). Re-reporting earlier slices (`vision-20261224`, `b2`–`b19`) added **30 newly paired strata** (`b13`: 12→31/43, `b14`: 0→1/3, `b15`: 0→8/16, `b18`: 0→1/6, `b19`: 0→1/6). Date-only diffs on `vision-20261224`, `b2`, `b6`, `b10` were reverted. The [b20 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b20.md) records the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b20` through `ops/autonomous/heavy-run.py` (`HEAVY_LOCK_PRIORITY=2`), then `report --name vision-20261225-b20` and re-report `vision-20261224` and `b2`–`b19` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Unblocking fixes in this slice.**
  - Reviewed and pinned `n410_it_tiberi_1639.py` (`13f9e8e9f4e1adc7f34ee5627fdc6e753749b1d1dc19b8d74c921bfed37198d3`) in `gt_review.json` (sorted `modules` keys); `n410_it_tiberi_1639.py` passed `check_builder()` and reads only public Italian Wikisource ProofreadPage q=4 diplomatic `s1` layer + PD Wikimedia Commons DjVu.
  - Fixed `KeyError: 'char_count'` in `ext_vision_sweep.py::_score_stratum` (`N348` and `N389` store `chars` instead of `truth_chars`/`char_count`); falls back to `chars`, then stripped truth text length.
- **b20 summary (91 strata, 1,116 pages, 26 paired).**
  - PaddleOCR led on 16 paired strata (`L203`, `N327`, `N349`, `N353`, `N354`, `N358`, `N362`, `N364`, `N365`, `N368`, `N369`, `N371`, `N372`, `N373`, `N374`, `N377`).
  - Vision led on 1 (`N334`: 56.18% vs 15.58%, +40.61 pts).
  - 9 inconclusive (95% paired CI includes zero: `L206`, `N342`, `N343`, `N344`, `N346`, `N355`, `N363`, `N367`, `N378`).
- **Earlier slices re-reported (updated counts bolded).** `vision-20261224` (93/95), `b2` (12/13), `b3` (2/2), `b4` (3/4), `b5` (3/3), `b6` (1/1), `b7` (12/16), `b8` (2/2), `b9` (1/1), `b10` (0/1), `b11` (14/18), `b12` (2/2), **`b13` (31/43, +19)**, **`b14` (1/3, +1)**, **`b15` (8/16, +8)**, `b16` (0/2), `b17` (0/1), **`b18` (1/6, +1)**, **`b19` (1/6, +1)**.
- **No stalls.** Exited 0 in batch mode; `missing_strata()` is now `[]`. `test_gt_integrity.py` passed (17/17 OK, 13,112 pages).
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b20_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b20`: 65, `b19`: 5, `b18`: 5, `b17`: 1, `b16`: 2, `b15`: 8, `b14`: 2, `b13`: 12, `b11`: 4, `b10`: 1, `b7`: 4, `b4`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
