# December 22 Apple Vision slice for early German Fraktur

Apple Vision returned text on all 33 frozen L68 scans and scored 75.34%
character similarity and 43.64% exact-word F1. The run used the Mac heavy lock
and cost $0. Verified all 33 image and reference pairs against the reviewed
draw, matched both prior Gemini selected manifest digests, and matched the
PaddleOCR batch digest and L68 input pairs. Two offline scoring passes agreed
byte for byte. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l68-apple-vision-20261222.md).

The private rehearsal cache keeps the job list, scoring wrapper, Vision
observations, timing and page-level scores in
`W52.bench-expand-local-l68_NoBackup.6bDZKRVG` for replay. Compiler scratch and
duplicate scores were removed. Frozen inputs were read in place. The standing
item remains open for later local and offline slices.
