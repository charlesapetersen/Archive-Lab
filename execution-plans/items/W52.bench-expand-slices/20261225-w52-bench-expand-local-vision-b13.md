# W52.bench-expand-local · Apple Vision on 44 newly frozen strata (b13) and 28 earlier PaddleOCR pairings

Ran Apple Vision on 44 newly frozen/updated extension strata missing a Vision score (567 pages, 555 with text, 0 stalls, 1 skipped: `N297` due to 12 pages without a hash-verified image and reference). 4 strata in `b13` paired page by page with cached PaddleOCR-VL-1.6 (`L166`, `L167`, `L168`, `L169`): PaddleOCR led on 2 (`L166`, `L168`), Vision led on 1 (`L169`), and 1 was inconclusive (`L167`). Re-reported earlier slices (`vision-20261224`, `b2`–`b12`) and added 28 newly cached PaddleOCR-VL-1.6 exact-receipt pairs across 8 slices (`b3`, `b4`, `b5`, `b7`, `b8`, `b9`, `b11`, `b12`). Total newly paired in this slice: **32 strata**. The [b13 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261225-b13.md) records the draw. $0, zero Colab units.

- **Reproduce.** `HEAVY_LOCK_PRIORITY=2 python3 ops/autonomous/heavy-run.py run -- /Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python ArchiveProcessor/scripts/segbench/corpus/ext_vision_sweep.py run --name vision-20261225-b13`, then `report --name vision-20261225-b13` (plus `report` on earlier slices `vision-20261224`, `b2`–`b12`).
- **b13 summary (44 strata, 567 pages, 555 with text, 4 paired).**
  - Paired in `b13`:
    - `L166` (Tier 1, 12/12): Vision 53.02% vs PaddleOCR 63.95%, diff -10.93 (-15.68 to -6.51)
    - `L167` (Tier 1, 15/15): Vision 92.10% vs PaddleOCR 91.94%, diff +0.16 (-2.13 to +2.12)
    - `L168` (Tier 2, 15/15): Vision 33.44% vs PaddleOCR 39.05%, diff -5.60 (-13.66 to -0.03)
    - `L169` (Tier 1, 15/15): Vision 91.51% vs PaddleOCR 88.50%, diff +3.01 (+1.67 to +4.57)
  - Skipped: `N297` (12 pages without a hash-verified image and reference, e.g., `hi-wikisource-jayasi-1924__p108`..`p112`).
  - Re-scored updated draws: `N238` (16/16, 46.66% char sim / 13.96% F1) and `N258` (23/23, 91.15% char sim / 80.86% F1).
- **Earlier slices re-reported (28 new pairs across 8 slices).**
  - `vision-20261224` (93/95, unchanged)
  - `b2` (12/13, unchanged)
  - `b3` (1→2/2): added `N237`
  - `b4` (0→3/4): added `N240`, `N241`, `N242`
  - `b5` (2→3/3): added `N243`
  - `b6` (1/1, unchanged)
  - `b7` (8→12/16): added `N260`, `N262`, `N263`, `N264`
  - `b8` (0→2/2): added `N265`, `N266`
  - `b9` (0→1/1): added `N267`
  - `b10` (0/1, unchanged)
  - `b11` (0→14/18): added `L159`, `L160`, `L161`, `L162`, `L163`, `L164`, `N269`, `N270`, `N272`, `N273`, `N277`, `N278`, `N279`, `N280`
  - `b12` (0→2/2): added `L165`, `N281`
- **No stalls.** Exited 0 in batch mode. `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261225-b13_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b13`: 40, `b11`: 4, `b10`: 1, `b7`: 4, `b4`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; investigate/sweep `N297` once hash-verified inputs exist; sweep any newly frozen strata.
