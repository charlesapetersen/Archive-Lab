# W52.bench-expand-local · Apple Vision on L112–L116

The Mac run returned text on all 96 pages across five frozen draws. The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-l112-l116-20261223.md) records all five results and the 22-page PaddleOCR comparison. This slice used $0 and zero Colab units.

- **Reproduce.** Run `ArchiveProcessor/scripts/segbench/corpus/ext_vision_sweep.py run --name vision-l112-l116-20261223 --strata L112,L113,L114,L115,L116` through `ops/autonomous/heavy-run.py`. Then use the bench Python environment for `ext_vision_sweep.py report --name vision-l112-l116-20261223`. Compare the JSON to the committed results.
- **Verified.** Two offline passes reproduced the score receipt. The benchmark built, and all five scores appeared on the sealed public map. The benchmark suite passed 111 of 112 tests. The one failing Git amend-guard test also failed on the baseline without this slice.
- **Retained.** The private cache directory `bench-corpus/W52.bench-expand-local-vision-l112-l116-20261223_NoBackup/` holds the run plan, raw replies, page scores and logs for rescoring. Frozen inputs were read in place.
- **Next slice.** Recompute missing Vision coverage against the current manifest. At this slice's baseline, L117–L122 and N146–N149 were outside the five-draw batch. Pair with cached PaddleOCR where the full draw can be verified.
