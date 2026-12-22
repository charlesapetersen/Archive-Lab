# LightOnOCR-3-4B on Odia print and Khmer palm-leaf manuscripts

The local snapshot of `mc41-lo-r100-20261221` held every reply for N30, the 1927 Odia edition of *Kathalahari*, and N94, handwritten Khmer leaves from SleukRith-Set. The Colab L4 run passed the three-page pilot. The scorer verified the exact staged rows, image and transcription hashes, and saved reply identities for all 80 pages. Both strata have Tier 1 ground truth.

| Stratum | Replies with text | Mean normalized edit similarity (95% interval) | Word F1 | Output-limit caps |
| --- | ---: | ---: | ---: | ---: |
| N30 Odia print | 40/40 | 3.83% (2.63%–5.27%) | 0.00% | 33 |
| N94 Khmer palm-leaf handwriting | 6/40 | 0.13% (0.02%–0.29%) | 0.00% | 1 |

The headline scores include capped and empty replies. Thirty-four Khmer replies were blank even though the runner recorded zero page errors. Neither result supports recommending this reader on these draws with the tested settings. See the [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc41-lo-r100-20261221-n30-n94.md) for the model revision, settings and score inputs.

Job `20261221-182932416-W52.bench-lang-script-expand-8bdd20` was queued to resume with `--upload-results`. The snapshot also held 18 of 40 N33 replies, none of 23 N95 replies, and one of 40 N100 replies. Recheck coverage after resumption and retain the existing N30 and N94 results if the complete batch uses the same saved replies. The staged pack, frozen inputs and saved replies remain available for reproduction. Offline scoring used zero additional Colab compute units and incurred no API spend.
