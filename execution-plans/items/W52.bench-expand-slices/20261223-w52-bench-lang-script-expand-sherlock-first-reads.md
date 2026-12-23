# First local-reader comparisons from the imported Sherlock batch

Scored 216 replies from three rank-100 packs in the
[2026-12-22 Sherlock L40S batch](../W52.sherlock-weekly-vllm-batch.md#2026-12-23-mac-import-and-scoring-handoff).
The private Colab results folder holds imported copies. Every scored reply
matched the fetched Sherlock file byte for byte. The staged and returned
manifests matched by page ID, stratum, and image hash, including all
nine pilots. The scorer checked the frozen image and reference hashes
and scored every page in each selected stratum.

| Reader and pack | Strata | Pages | Capped | Empty | Strict NES range |
| --- | --- | ---: | ---: | ---: | --- |
| [OvisOCR3 mc86](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc86-ov-r100-20261222-sherlock.md) | L74, L81, N113, N114 | 114 | 34 | 0 | 3.86%–93.41% |
| [LightOnOCR-3 L77/N112](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l77-n112-lighton-r100-20261222-sherlock.md) | L77, N112 | 41 | 0 | 9 | 2.80%–78.90% |
| [LightOnOCR-3 L75/N107/N110](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l75-n107-n110-lighton-r100-20261222-sherlock.md) | L75, N107, N110 | 61 | 16 | 2 | 27.68%–78.63% |

All pilots passed and the runners recorded zero page errors. The strict
mean normalized edit similarity (NES) includes all 50 capped replies
and all 11 empty replies. OvisOCR3 hit the output limit on 32 of 34 N113
pages. N114 scored 7.95% with zero caps. LightOnOCR-3 had a higher
strict NES than the imported OvisOCR3 rerun on four of the five
shared strata, with N112 very low for both (2.80% and 4.04%).
These are results for these frozen draws.

Offline scoring used no paid API, Colab units, or new model runs.
The private packs and imported replies are retained for reproduction.
Other completed Sherlock packs still await offline scoring. The
separately queued Coptic Calamari rerun awaits its terminal results.
