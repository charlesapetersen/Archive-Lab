# PaddleOCR-VL-1.6 first reads for mc117

Colab job `20261223-033433148-W52.bench-lang-script-expand-d5be59` completed on T4 Standard (0.42 hours including setup and collection, 0.66 CU, no concurrent job). All 157 pages across eight strata had terminal replies. Real API spend was $0. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc117-paddle-r100-20261223.md).

Verified image and reference hashes for all 157 pages in the private Models store and on Archive Test. The 18 N132 pages were backed up only at `/Volumes/Archive Test/N132/`; copied them to the standard `Models/archive-suite/bench-corpus/extension-v1/kept/N132/` folder and left the first copy in place. The scorer reproduced the nine published mc110 rows before these were recorded. It needs `regex`, `rapidfuzz` and `sacrebleu==2.5.1` (`uv run --with ...`).
