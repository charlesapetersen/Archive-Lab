# PaddleOCR scores for eight frozen extension strata

Colab job `20261222-194633172-W52.bench-lang-script-expand-ec2689` completed on
T4 Standard. The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l75-l77-n103-n112-l17-n107-n110-n30-paddle-r400-20261222.md)
covers all 212 frozen pages from L17, L75, L77, N30, N103, N107, N110 and N112.
The 212 replies were byte-identical in the two local result copies. Each
reply matched the frozen image hash, and the offline scorer checked the
staged manifest, image bytes and reference bytes against the frozen inputs.

147 replies reached the output cap and are included in the strict scores.
The run reported 65 normal replies and zero errors. The completed Colab
run reported 4,117.7 seconds of wall time. Scoring used the saved replies
locally with zero new compute units, uploads or API spend. The original
verified staging and result copies are kept for reproduction.

Strict mean normalized edit similarity ranged from 1.04% (N110) to 65.71%
(L77). N103 hit the output cap on all 30 pages, so its 0.00% non-cap field
has no uncapped observations. The strict score for that draw was 24.47%.

The benchmark build and public-map validation passed. The suite passed
115 of 116 tests. The amendment-guard test also fails in isolation using
the unchanged guard and tests from main. Its fixture builds its own
repository and reads none of these measurements.
