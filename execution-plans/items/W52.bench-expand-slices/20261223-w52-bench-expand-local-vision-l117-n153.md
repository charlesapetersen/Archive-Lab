# W52.bench-expand-local · Apple Vision on L117–L124 and N146–N153

All 16 frozen draws without a Vision score (271 pages) were run; text came back on 251. The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-l117-n153-20261223.md) records each draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-l117-n153-20261223` through `ops/autonomous/heavy-run.py` (about one minute of inference), then `report --name …` with the bench Python environment.
- **Checked.** The empty (N148 Old Turkic, N152 Ogham) and near-zero (N147 Yiddish) results are reader output, not missing input: hashes matched and Vision's replies were empty or digit strings.
- **Fixed.** The card template repeated a stall and an N7 page check from the 177-draw sweep; both now appear only when N7 is in the run.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-l117-n153-20261223_NoBackup/` holds the run plan, replies, page scores and logs. Frozen inputs were read in place.
- **Next slice.** Recompute missing Vision coverage. Thirteen of these draws had no verifiable cached PaddleOCR receipts; pair them once the Colab first reads land.
