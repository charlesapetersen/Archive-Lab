# December 22 Apple Vision slice for fifteenth-century Italian manuscripts

Verified the 34 frozen L73 image and reference pairs and the reviewed draw
digest, then ran whole-page Apple Vision under the Mac heavy lock. All 34
scans returned text. Character similarity was 52.55% and exact-word F1 was
33.32%. Two offline scoring passes matched byte for byte. The run used $0 and
zero Colab units.
[Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l73-apple-vision-20261222.md).

The private rehearsal cache retains the job list, scoring wrapper, observations,
timing log and page scores in
`W52.bench-expand-local-l73_NoBackup.wbKrlAPI` for replay. Compiler scratch and
the duplicate score file were removed. Frozen inputs were read in place.
The standing item stays open. Future slices can measure another verified draw,
score matching cached PaddleOCR receipts, or run a source-disjoint specialist
pilot.
