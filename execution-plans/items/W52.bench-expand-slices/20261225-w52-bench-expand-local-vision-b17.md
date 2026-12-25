# W52.bench-expand-local · Fix `.gt.txt` lookup in `ext_vision_sweep.py` and run Apple Vision on `N297` (b17)

Fixed `locate_all()` in `ArchiveProcessor/scripts/segbench/corpus/ext_vision_sweep.py` so it also indexes the stem before `.gt.txt` (`os.path.splitext('p108.gt.txt')[0]` returned `'p108.gt'`, causing `N297` to be skipped even though all 12 hash-verified pages live in `kept/N297/` as `<page_id>.jpg` and `<page_id>.gt.txt`). Ran Apple Vision on `N297` (12 pages, 12 with text, 0 stalls, 0 skipped), leaving `missing_strata() == []`. `N297` has no cached PaddleOCR-VL-1.6 exact-receipt pair yet (0/1 paired). Re-reported earlier slices (`vision-20261224`, `b2`–`b16`): no new PaddleOCR-VL-1.6 exact-receipt pairs were available; date-only diffs on `vision-20261224`, `b2`, `b6`, `b10` reverted. The [b17 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b17.md) records the results. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261225-b17` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261225-b17` and re-report `vision-20261224` and `b2`–`b16` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (b17, Vision only, not paired).**
  - `N297` (Tier 1): 12/12 text, 79.85% char sim (95% CI 77.91%–81.91%), 71.21% F1 (95% CI 66.23%–75.83%), 2.56s.
- **Earlier slices re-reported (no new pairs).** `vision-20261224` (93/95), `b2` (12/13), `b3` (2/2), `b4` (3/4), `b5` (3/3), `b6` (1/1), `b7` (12/16), `b8` (2/2), `b9` (1/1), `b10` (0/1), `b11` (14/18), `b12` (2/2), `b13` (12/43), `b14` (0/3), `b15` (0/16), `b16` (0/2).
- **No stalls.** Exited 0 in batch mode; `missing_strata()` is now `[]`. `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b17_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b17`: 1, `b16`: 2, `b15`: 16, `b14`: 3, `b13`: 31, `b11`: 4, `b10`: 1, `b7`: 4, `b4`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
