# December 22 Apple Vision slice for historical language reference works

Apple Vision returned text on all 55 verified pages for $0. On L48, its
character similarity was 84.06%, compared with 88.19% for cached PaddleOCR.
On L50, Vision scored 61.55%, compared with 43.89% for PaddleOCR, which hit
its output limit on 11 pages. Two offline scoring passes reproduced both
aggregate and page scores. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l48-l50-apple-vision-20261222.md).

Private rehearsal folder `W52.bench-expand-local-glossaries_NoBackup.on6ShlSR`
keeps the scoring wrapper, job lists, observations, inference logs, and page
scores. The existing frozen inputs were read in place. The standing item
remains open for future eligible slices.
