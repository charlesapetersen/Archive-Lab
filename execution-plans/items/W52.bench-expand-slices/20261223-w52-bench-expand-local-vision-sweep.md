# W52.bench-expand-local: Apple Vision sweep, December 23, 2026

Ran Apple Vision (automatic language, accurate, language correction) on 177 frozen extension strata, 5,155 pages. Text came back on 4,962. 116 strata paired with cached PaddleOCR-VL-1.6: PaddleOCR led 39, Vision led 33, 44 inconclusive (95% paired interval included zero). $0, 0 Colab units.

- [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-vision-sweep-20261223.md)
- Rerun: `ext_vision_sweep.py run --name vision-sweep-20261223`, then `report --name vision-sweep-20261223` under the torch-env Python (needs `regex`). A second report reproduced the scores.
- Kept: replies, plan, page scores and logs in the private bench cache, `bench-corpus/W52.bench-expand-local-vision-sweep-20261223_NoBackup/`. The compiled helper was moved to the Trash.
- One N97 page hung idle inside Vision for about 17 minutes; the process was stopped and a per-stratum timeout added. The page succeeded on rerun. Cause unknown, so no speed figure is reported.
