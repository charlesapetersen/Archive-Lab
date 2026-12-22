# Recover the complete Coptic stratum from the interrupted PaddleOCR pack

Job `20261221-153807411-W52.bench-lang-script-expand-045d72` lost its Colab connection during `mc31-paddle-r300-20261220`. Its saved snapshot contains all 40 frozen Sahidic Coptic print pages in N26. The offline scorer checked the frozen manifest rows, each image and reference hash, and each result's image hash before scoring.

PaddleOCR-VL-1.6 on T4 Standard scored **9.28% strict normalized edit similarity** (95% interval 8.00%–10.43%) and **0.00% word F1**. All 40 replies contained text, five hit the output limit, and none were marked as errors. Mean similarity among the 35 uncapped replies was 10.53%. The result is for this print set and the pinned reader settings in the [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc31-paddle-r300-20261220-n26.md).

The snapshot also has 3 of 40 L17 records, 1 of 40 N30 records, 0 of 40 N32 records and 0 of 34 N91 records. Keep the cached snapshot and staged manifest for reproducing N26 and resuming the unfinished comparisons. Check benchmark coverage before rebuilding any PaddleOCR follow-up so N26 is omitted from redundant work. Offline scoring used zero new Colab compute units and incurred no API spend. The standing item remains open.

The benchmark site built and included the N26 result. Seventy-four of 75 tests passed. The scratch-repository amend-guard test also failed with the new result files removed.
