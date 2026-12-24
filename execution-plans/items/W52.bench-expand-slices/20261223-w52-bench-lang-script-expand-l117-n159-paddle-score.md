# PaddleOCR scores for nine frozen extension strata

Colab job `20261223-180510063-W52.bench-lang-script-expand-76d8c4` completed
on T4 Standard. The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l117-l120-l125-l127-n151-n153-n156-n157-n159-paddle-r100-20261223.md)
covers all 164 frozen pages of L117, L120, L125, L127, N151, N153, N156, N157
and N159. The two local result copies were byte-identical. The scorer checked
the batch manifest against the frozen manifest, located hash-verified images
and references, and matched each reply's image hash and stratum.

There were 140 normal replies, 24 replies that reached the output cap (13 of
them in N159) and no errors. Capped replies are included in the strict scores.
Mean normalized edit similarity ranged from 11.01% (N159) to 96.26% (L127).
The job's account change was 0.55 compute units. Scoring ran locally with no
model calls, uploads or API spend. The staging and result copies are kept for
reproduction.

The benchmark build and the ArchiveOCRBench tests (127) passed. The generated
pages were not committed, so the published copy is behind.
