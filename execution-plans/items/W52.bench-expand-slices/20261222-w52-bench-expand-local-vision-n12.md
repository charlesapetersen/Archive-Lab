# December 22 Apple Vision slice for historical Vietnamese print

Apple Vision returned text on all 40 frozen N12 scans and scored 70.73%
character similarity and 74.22% exact-word F1. The run used the shared Mac
heavy lock and cost $0. All 40 image and reference hashes matched the reviewed
draw, and the input fingerprints matched the earlier Gemini, PaddleOCR and
OvisOCR3 comparators. Two offline scoring passes agreed byte for byte.
[Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-n12-apple-vision-20261222.md).

The private rehearsal cache keeps the job list, scoring wrapper, observations,
timing and page-level scores in
`W52.bench-expand-local-n12_NoBackup.JY5IjrHn` for replay. Compiler scratch and
duplicate score files were removed. The backed-up frozen inputs were read in
place. The standing item remains open for later local and offline slices.
