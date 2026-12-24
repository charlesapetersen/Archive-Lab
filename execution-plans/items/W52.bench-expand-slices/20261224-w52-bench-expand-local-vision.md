# W52.bench-expand-local · Apple Vision on 95 unscored strata

All 95 frozen extension strata without a Vision score (2,021 pages) were run; text came back on 1,840, and 65 paired with cached PaddleOCR-VL-1.6. The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-20261224.md) records each draw. $0, zero Colab units.

- **Reproduce.** `ext_vision_sweep.py run --name vision-20261224` through `ops/autonomous/heavy-run.py`, then `report --name vision-20261224` with the bench Python environment.
- **Stall.** N204 (16 pages) produced nothing in two batch attempts (300 s and 600 s timeouts). All 16 succeeded, about a second each, with the same binary and settings run one page per process. The cause in batch mode is unknown.
- **Both OCR sets.** Extension strata only; this slice does not rerun the owner's 96 pages.
- **Retained.** Private cache `bench-corpus/W52.bench-expand-local-vision-20261224_NoBackup/` holds the run plan, replies, page scores, logs and the one-page runner. Frozen inputs were read in place.
- **Next slice.** Recompute missing Vision coverage, and pair the 30 unpaired draws once verifiable PaddleOCR reads exist.
