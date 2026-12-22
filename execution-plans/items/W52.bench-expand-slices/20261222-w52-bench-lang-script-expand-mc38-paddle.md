# PaddleOCR-VL-1.6 on Quechua letterpress and German Kurrent council minutes

Scored the two complete strata in the saved T4 Standard snapshot of `mc38-paddle-r300-20261220`. All 80 archived scan and reference pairs matched the frozen manifest, and the saved reply image hashes matched the staged inputs. Both strata use Tier 1 ground truth.

| Stratum | Pages with text | Mean normalized edit similarity (95% interval) | Word F1 | Output-limit caps |
| --- | ---: | ---: | ---: | ---: |
| L63 Quechua letterpress | 40/40 | 60.55% (53.22%–68.01%) | 92.86% | 0 |
| L65 German Kurrent council minutes | 40/40 | 13.92% (9.44%–18.49%) | 2.93% | 22 |

The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc38-paddle-r300-20261220-l63-l65.md) records the exact runner settings, fingerprints and runtime. The headline scores include the 22 capped replies. Offline scoring used no additional Colab units or API spend.

The snapshot covered 19 of the 80 pages across N97 and N99. Collect both strata from the existing resume job `20261221-153807480-W52.bench-lang-script-expand-f6ae85` after it finishes. Keep the staged pack, original snapshot and frozen inputs for reproduction.
