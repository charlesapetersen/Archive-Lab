# PaddleOCR-VL-1.6 results for L68, L69, L70 and N102

Both completed Colab T4 High-RAM packs passed their three-page pilots. The returned page IDs and image hashes matched the staged manifests. Offline scoring matched all 106 scans and references to the frozen manifest and kept the N102 page that reached the output limit in the headline average.

- `mc64-paddle-r100-20261221` (job `20261221-210146661-W52.bench-lang-script-expand-18f7fb`) returned all 82 pages after a connection loss. Mean normalized edit similarity was 83.50% for German Fraktur (L68), 74.57% for French cursive (L69), and 75.02% for Arabic print (N102). [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc64-paddle-r100-20261221.md).
- `b224d-paddle-l70-20261221` (job `20261221-210308799-W52.bench-lang-script-expand-d332c6`) returned all 24 pages from the English print draw (L70), with 99.22% mean normalized edit similarity. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b224d-paddle-l70-20261221.md).

The existing Colab files and local artifacts were retained for reproducibility. The consolidation check found no eligible queued packs. Scoring incurred $0 in API spend. The standing item remains open for collection and scoring of the remaining queued comparisons.

The site build was blocked by the newly added L73 era key in `build_world_era` (baseline `ef2ad982e`). The concurrently published L74 freeze (`8365c8c5e`) corrected the key to `1000_1500`, so this checkpoint carries only the L70 map entry.

L70's map entry uses Adelaide, the documented place of publication, and identifies the draw as 1879 South Australian print. The public view exposes the benchmark categories and aggregate scores under the sealed-holdout policy.
