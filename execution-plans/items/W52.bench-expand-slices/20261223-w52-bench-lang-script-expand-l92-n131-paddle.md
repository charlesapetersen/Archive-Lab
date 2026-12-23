# PaddleOCR-VL-1.6 first reads for L92–N131

Job `20261223-015531609-W52.bench-lang-script-expand-267ea2` completed on Colab T4 Standard in 23.8 minutes including setup and result collection. It returned 200 replies across 11 complete strata, with 38 output caps and zero runtime errors. Real API spend was $0. The account balance declined by 0.55 CU during the run with concurrent jobs, so that change cannot be assigned to this pack alone. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l92-n131-paddle-r100-20261223.md).

Matched all reply IDs, strata and image hashes against the staged manifest, and verified the frozen pairs in the private Models store and on Archive Test. The canonical Colab scorer reproduced all nine mean NES and word F1 scores from the previously published mc107 pack before scoring this one. The archived raw replies and staged packs remain private for reproducibility. The 895-page core remains frozen.

Consolidated the waiting L108/L109 and L110/L111 jobs into `mc121-paddle-r100-20261223` (job ending `9c3626`). All 90 page IDs and hashes, the reader configuration and queue priority matched the two replaced jobs. Scores for this combined pack are pending.
