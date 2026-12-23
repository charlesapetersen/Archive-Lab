# Three Sherlock packs with six matched OCR comparisons

Scored 462 replies across 12 frozen extension strata from the
[December 22 Sherlock batch](../W52.sherlock-weekly-vllm-batch.md#2026-12-23-mac-import-and-scoring-handoff).
All nine pilots passed. The staged image hashes matched the frozen manifests,
and each imported reply was byte-identical to its fetched copy. The scorer
checked the local image and reference hashes and included every reply in the
strict score.

| Measurement card | Reader | Replies | Capped | Errors |
| --- | --- | ---: | ---: | ---: |
| [mc05](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc05-lo-r300-20261219-sherlock.md) | LightOnOCR-3 | 140 | 40 | 0 |
| [mc15](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc15-ov-r400-20261219-sherlock.md) | OvisOCR3 | 160 | 100 | 8 |
| [mc18](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc18-ov-n86-n88-l55-l56-20261219-sherlock.md) | OvisOCR3 | 162 | 47 | 0 |

## Matched draws

Mean normalized edit similarity measures how closely the OCR matches the
reference text. Each row uses the same frozen pages for every reader shown.
The PaddleOCR scores come from the earlier [mc19 run](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc19-paddle-n86-n88-l55-l56-20261219.md)
and the [two N68 half-packs](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b122-b123-paddle-n68-20261219.md).
These are descriptive comparisons. The measurement cards report intervals for
individual readers.

| Stratum | Pages | OvisOCR3 | LightOnOCR-3 | PaddleOCR-VL-1.6 |
| --- | ---: | ---: | ---: | ---: |
| L55 | 40 | 98.28% | — | 98.06% |
| L56 | 23 | 91.74% | — | 89.60% |
| N68 | 40 | 10.33% | 31.87% | 44.44% |
| N86 | 40 | 3.98% | — | 4.51% |
| N87 | 21 | 7.62% | — | 10.06% |
| N88 | 38 | 98.61% | — | 97.88% |

Both readers tested on Armenian print (N86) and Arabic papyri (N87) scored
near or below 10%. Every OvisOCR3 and LightOnOCR-3 reply on the Latin bilingual
manuscript (N68) hit its output limit. PaddleOCR hit the limit on two pages
and also scored below 50%. On the three other mc05 draws, LightOnOCR-3
returned text on every page and never hit the limit. It scored 1.87% on
Newar, 97.63% on Belarusian and 98.98% on Ukrainian.

Scoring ran offline on existing Sherlock L40S replies and used zero new model
calls, uploads or compute units. The private inputs and replies remain
available for reproduction. Continue with the remaining imported packs.
