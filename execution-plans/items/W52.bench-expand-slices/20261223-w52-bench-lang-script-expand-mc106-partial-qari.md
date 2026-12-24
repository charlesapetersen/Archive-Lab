# QARI scores for N15, N8 and N49 from the running mc106 job

The Colab queue held 2 running and 19 queued jobs, so nothing was submitted, and every finished job had already
been scored. The running job `20261223-004333520-W52.bench-lang-script-expand-7fdc9d` had three complete strata in
its mid-run snapshot (99 pages): [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc106-qari-ocr-v03-2b-r200-20261223-n15-n8-n49.md).

**When `mc106` finishes, score only N48, N52, N118 and N120.** A second N15, N8 or N49 row would duplicate these.

No tracked script writes pack reports. The scratch scorer (`score_pack.py`, `write_report.py`, snapshot copy) is kept in
`~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-lang-script-expand-mc106-qari-ocr-v03-2b-r200-20261223/`. It reproduced
the published `b153b` N83 NES and word F1 exactly; `chars_read` and `truth_chars` count non-whitespace characters.

The ArchiveOCRBench build and tests passed. The generated pages were not committed, so the published copy is behind.
