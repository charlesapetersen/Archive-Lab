# PaddleOCR-VL-1.6 on English and French handwriting and Bengali print

Scored the three complete strata from the saved T4 Standard snapshot of `mc33-paddle-r400-20261220`. The run passed its three-page pilot. All 120 staged rows matched the frozen manifest, and the verified scan and reference hashes matched the pack and saved replies. All three strata use Tier 1 ground truth.

| Stratum | Pages with text | Mean normalized edit similarity (95% interval) | Word F1 | Output-limit caps |
| --- | ---: | ---: | ---: | ---: |
| L19 English handwriting | 40/40 | 16.31% (12.51%–20.03%) | 15.48% | 18 |
| L58 French handwriting | 40/40 | 58.05% (54.29%–60.67%) | 25.55% | 1 |
| N11 Bengali print | 40/40 | 91.07% (90.13%–91.94%) | 76.99% | 0 |

All 120 pages returned text, and the headline scores include the 19 capped replies. The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc33-paddle-r400-20261220-l19-l58-n11.md) records the exact settings, hashes and runtime. Offline scoring consumed zero additional Colab units and incurred no API spend.

The existing queued job `20261221-182931959-W52.bench-lang-script-expand-55137f` is the next collection point. The snapshot held 11/40 N33 replies and 0/40 each for E16 and L10. Recheck those three strata after the job runs. Compare the complete strata with the saved replies before replacing any published score. Keep the staged pack, original snapshot and frozen inputs for reproducers.
