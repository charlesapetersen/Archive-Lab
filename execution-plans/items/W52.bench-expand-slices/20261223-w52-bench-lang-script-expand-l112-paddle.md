# First PaddleOCR read for Toledo letra procesal (L112)

Plan one first read of the 22 frozen manuscript sides from four Toledo city-council documents (1590–1617). This fills the rank-100 gap for a Tier 1.a Spanish handwriting draw. Use the pinned PaddleOCR-VL-1.6 settings on T4 Standard with L4 fallback and the standing Colab compute-unit reserve. The size is 7,623,443 image bytes, and API spend is $0. The queue will combine the draw with a compatible waiting pack if space permits. OvisOCR3 and LightOnOCR-3 follow the Sherlock cadence.

The offline preflight matched all 22 image and reference hashes in the private Models store and on Archive Test. The pack stages images only and keeps the transcriptions local. Choose three pilot pages at the first, middle and final ranks by reference length.

Agent Manager accepted the 22-page job (`20261223-052043357-W52.bench-lang-script-expand-ae44b8`) and atomically combined it with the waiting 156-page pack. The new job, `20261223-052102821-W52.bench-lang-script-expand-3a6458` (`mc123-paddle-r100-20261223`), is queued at rank 100. The 178 image entries and hashes match the two original packs. The combined payload preserves the pinned reader settings, has three valid pilot pages and contains no reference files. Its 186,998,656 image bytes are within the 450 MB ceiling.

At verification, the planner showed no further eligible Colab reads or queued batches to consolidate. Score mc117 and mc123 against their local references as those runs finish.
