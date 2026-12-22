# December 22 Apple Vision slice for multilingual print and Middle French manuscripts

Verified all 57 frozen image and reference pairs and matched each draw to
the scored PaddleOCR and Gemini inputs. Apple Vision ran under the Mac heavy
lock at $0 and returned text on every page. Exact-word F1 was 98.32% on L70
multilingual print and 12.32% on L71 Middle French manuscripts. Both
offline scoring passes reproduced every aggregate and page score.
[Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l70-l71-apple-vision-20261222.md).

The private rehearsal cache keeps the job lists, scoring wrapper, Vision
observations, timing and page scores in
`W52.bench-expand-local-l70-l71_NoBackup.FRZKDk4w` for replay. Compiler
scratch and duplicate scores were removed. The standing item remains open.
