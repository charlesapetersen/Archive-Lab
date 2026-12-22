# PaddleOCR-VL-1.6 on English ephemera, a Chinese gazette and Japanese earthquake manuscripts

Scored the three complete strata in the saved T4 Standard snapshot of `mc32-paddle-r400-20261220`. Each of the 111 scan and reference pairs matched the frozen manifest, and every saved reply matched its input image hash and stratum.

| Stratum | Pages with text | Mean normalized edit similarity (95% interval) | Word F1 | Output-limit caps |
| --- | ---: | ---: | ---: | ---: |
| E2 English letterpress ephemera | 39/39 | 87.88% (80.75%–93.74%) | 86.92% | 3 |
| E12 Chinese government gazette | 32/32 | 77.16% (71.74%–81.58%) | 94.41% | 0 |
| E13 Japanese handwritten earthquake reports | 40/40 | 30.49% (26.67%–33.92%) | 37.22% | 4 |

The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc32-paddle-r400-20261220-e2-e12-e13.md) records the reader settings, input fingerprint and reference tiers. Scores include the capped replies. The offline scoring used zero additional Colab units and $0 in API spend.

The original job `20261220-082545591-W52.bench-lang-script-expand-05102f` disconnected after about 49 minutes. The snapshot holds 20/33 E7 replies, 0/35 E9 replies and 0/35 L13 replies. The existing queued job `20261221-182931820-W52.bench-lang-script-expand-23ad8d` resumes the same pack. Collect and verify those three strata once they are complete. Retain the staged pack, saved replies and frozen inputs for resumption and reproduction.
