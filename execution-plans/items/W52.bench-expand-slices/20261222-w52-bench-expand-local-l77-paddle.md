# December 22 Mac PaddleOCR slice for English Civil War petitions

Ran cached PaddleOCR-VL 1.6 bf16 locally under the shared Mac heavy lock on
the 20 frozen L77 pages. Verified each image and reference before inference
and rescoring. The paired comparison reused exactly the earlier Apple Vision
draw. PaddleOCR reached 60.29% character similarity and
44.29% exact-word F1 with text on 18/20 pages.
Two offline scoring passes matched byte for byte. The run used $0 and no
Colab units. [Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l77-paddle-mlx-20261222.md).

The private rehearsal cache keeps the input job list, scoring wrapper,
receipts and page scores in `W52.bench-expand-local-l77-paddle_NoBackup.ECE6V5Mz`. Frozen inputs were read in
place. The standing item remains open for later draws and specialist pilots.
