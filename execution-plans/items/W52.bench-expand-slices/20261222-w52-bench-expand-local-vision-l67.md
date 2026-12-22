# December 22 Apple Vision slice for English cursive fieldnotes

Apple Vision returned text on all 40 frozen L67 pages in 9.12 seconds at $0.
It reached 47.22% character similarity and 43.64% exact-word F1. The matched
PaddleOCR-VL 1.6 read reached 93.83% and 87.86%. Both Gemini runs used the
same frozen scans and references. Two offline passes reproduced the scores
and paired PaddleOCR intervals. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l67-apple-vision-20261222.md).

The private rehearsal cache `W52.bench-expand-local-l67_NoBackup.UYxKpXvK`
keeps the replay script, job list, observations, logs and page scores. The
frozen inputs were read in place. The standing queue item stays open.
