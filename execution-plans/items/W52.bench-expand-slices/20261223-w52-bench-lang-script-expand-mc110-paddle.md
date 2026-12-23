# PaddleOCR-VL-1.6 first reads for mc110

Colab job `20261223-020223870-W52.bench-lang-script-expand-e1e3d5` completed on T4 Standard in 17.4 minutes including setup and collection. All 193 pages across nine strata had terminal replies. Twenty hit the output limit, five were empty and there were zero runtime errors. Real API spend was $0. The account balance fell by 0.33 CU with concurrent jobs, so the pack's individual CU cost is unknown. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc110-paddle-r100-20261223.md).

Verified the source and reference hashes for all 193 pages in the private Models store and on Archive Test. Matched all reply IDs, strata and image hashes to the staged manifest. The canonical Colab scorer reproduced the page counts, NES, word F1 and cap/error counts of the nine published mc107 rows before scoring mc110. Kept the archived raw replies and staged packs private for reproducibility.

At the initial queue check, the batch planner showed no additional eligible Colab reads. The consolidation preview found no compatible waiting packs to combine. The remaining planned OvisOCR3, LightOnOCR-3 and BANDIT reads stay on the Sherlock lane.
