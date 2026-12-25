# W52.bench-expand-local · Apple Vision on 1 newly frozen stratum (b10)

Ran Apple Vision on the 1 newly frozen extension stratum missing a Vision score (30 blocks, 25 with text, 0 stalls, 0 skips): `N268` (Manipuri / `mni`, Meitei Mayek / `Mtei`, `sarvamai/indic-ocr-bench` test split, Tier 1, 30 blocks, 11,513 chars). It has no cached PaddleOCR-VL-1.6 receipt yet. Re-checked all earlier slices (`vision-20261224`, `b2`–`b9`) for newly cached PaddleOCR-VL-1.6 pairs; none added. The [b10 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224-b10.md) records the draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224-b10` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261224-b10` with `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python`.
- **Results (Vision only, not paired).**
  - `N268` (Manipuri / Meitei Mayek, Tier 1): 25/30 blocks with text, char similarity 9.48%, exact-word F1 0.00% (3.16s wall).
- **Earlier slices re-checked (no new pairs).** `vision-20261224` (89/95), `b2` (8/13), `b3` (1/2), `b4` (0/4), `b5` (0/3), `b6` (1/1), `b7` (3/16), `b8` (0/2), `b9` (0/1).
- **No stalls.** Exited 0 in batch mode; zero skipped. `py_compile` and `test_gt_integrity.py` passed.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `W52.bench-expand-local-vision-20261224-b10_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Pair the remaining unpaired strata (`b10`: 1, `b9`: 1, `b8`: 2, `b7`: 13, `b5`: 3, `b4`: 4, `b3`: 1, `b2`: 5, `vision-20261224`: 6) once verifiable PaddleOCR-VL-1.6 receipts exist; sweep any newly frozen strata.
