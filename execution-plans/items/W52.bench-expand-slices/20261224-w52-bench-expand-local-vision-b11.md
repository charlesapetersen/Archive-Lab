# W52.bench-expand-local · Apple Vision on 18 newly frozen strata (b11) + 15 new PaddleOCR pairs

Ran Apple Vision on all 18 newly frozen extension strata missing a Vision score (360 pages, 351 with text, 0 stalls, 0 skips): `L159`, `L160`, `L161`, `L162`, `L163`, `L164`, `N269`–`N280`. None of the 18 have cached PaddleOCR-VL-1.6 receipts yet (0/18 paired). Re-reported 4 earlier slices (`vision-20261224`, `b2`, `b5`, `b7`) to pair 15 newly cached PaddleOCR-VL-1.6 exact-receipt strata. The [b11 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b11.md) records the draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b11` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261224-b11` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`. Re-reported `vision-20261224`, `vision-20261224-b2`, `vision-20261224-b5`, `vision-20261224-b7` with `ext_vision_sweep.py report --name <NAME>`.
- **Results (b11, Vision only, not paired).**
  - `L160` (English, Latn, Tier 1): 13/13 text, 89.19% char sim, 75.47% F1 (2.83s).
  - `N269` (Welsh, Latn, Tier 1): 28/28 text, 73.40% char sim, 56.11% F1 (4.08s).
  - `L159` (Nheengatu, Latn, Tier 2): 12/12 text, 51.98% char sim, 71.08% F1 (2.09s).
  - `L161` (English, Latn, Tier 1): 30/30 text, 93.52% char sim, 83.11% F1 (4.72s).
  - `L163` (Spanish, Latn, Tier 1): 20/20 text, 91.70% char sim, 71.21% F1 (3.81s).
  - `L162` (Italian, Latn, Tier 1): 15/15 text, 90.78% char sim, 66.57% F1 (2.71s).
  - `N270` (Kashmiri, Arab, Tier 1): 30/30 text, 52.95% char sim, 8.74% F1 (2.07s).
  - `N271` (Dogri, Deva, Tier 1): 25/30 text, 63.09% char sim, 43.34% F1 (1.13s).
  - `N273` (Sundanese, Sund, Tier 1): 18/18 text, 13.57% char sim, 0.00% F1 (3.40s).
  - `N272` (Haida, Latn, Tier 1): 14/14 text, 60.07% char sim, 17.93% F1 (3.18s).
  - `N274` (Bodo, Deva, Tier 1): 30/30 text, 89.07% char sim, 67.91% F1 (1.26s).
  - `L164` (Kapingamarangi / English, Latn, Tier 2): 16/16 text, 60.91% char sim, 83.55% F1 (3.65s).
  - `N275` (Maithili, Deva, Tier 1): 26/30 text, 78.50% char sim, 71.04% F1 (1.35s).
  - `N277` (Bengali, Beng, Tier 2): 13/13 text, 16.83% char sim, 0.00% F1 (2.08s).
  - `N278` (Balinese, Bali, Tier 1): 15/15 text, 1.99% char sim, 0.00% F1 (3.52s).
  - `N276` (Bengali, Beng, Tier 2): 19/19 text, 23.76% char sim, 0.00% F1 (4.41s).
  - `N280` (Javanese, Arab/Pegon, Tier 1): 12/12 text, 33.42% char sim, 10.59% F1 (2.94s).
  - `N279` (Bengali, Beng, Tier 2): 15/15 text, 20.07% char sim, 0.00% F1 (2.72s).
- **Newly paired with cached PaddleOCR-VL-1.6 (+15 strata).**
  - `vision-20261224` (89→93/95): `N218` (−31.15 pts), `N220` (+6.12 pts), `N221` (+1.96 pts), `N222` (+1.65 pts, inconclusive) from `ext-mc134-paddle-r100-auto-20261224.json`.
  - `vision-20261224-b2` (8→12/13): `N223` (−82.20 pts), `N224` (−41.21 pts), `N225` (−45.81 pts), `N227` (−22.59 pts) from `ext-mc134-paddle-r100-auto-20261224.json`.
  - `vision-20261224-b5` (0→2/3): `N244` (−0.51 pts), `N245` (+4.54 pts) from `ext-mc147-paddle-r100-auto-20261224.json`.
  - `vision-20261224-b7` (3→8/16): `N255` (−10.58 pts), `N257` (−0.63 pts, inconclusive), `N259` (−4.12 pts, inconclusive), `L156` (−2.36 pts), `L157` (−8.76 pts) from `ext-mc147-paddle-r100-auto-20261224.json`.
  - No new pairs on `b3` (1/2), `b4` (0/4), `b6` (1/1), `b8` (0/2), `b9` (0/1), `b10` (0/1).
- **No stalls.** Exited 0 in batch mode; zero skipped. `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261224-b11_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b11`: 18, `b10`: 1, `b9`: 1, `b8`: 2, `b7`: 8, `b5`: 1, `b4`: 4, `b3`: 1, `b2`: 1, `vision-20261224`: 2) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
