# December 22 Apple Vision slice for Arabic and Māori–English print

Verified 62 frozen image and reference pairs and matched both draws to the
prior PaddleOCR and Gemini inputs. Apple Vision ran under the Mac heavy
lock at $0. It returned text on every page and scored 80.63% exact-word F1
on N44 Arabic poetry and 97.92% on L62 Māori–English print. Two offline
passes reproduced the scores and the paired intervals against PaddleOCR.
[Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-n44-l62-apple-vision-20261222.md).

The private rehearsal cache keeps the scoring wrapper, job lists, Vision
observations, logs and page scores in
`W52.bench-expand-local-n44-l62_NoBackup.ngfg7YDF` for replay. The frozen
inputs were read in place. The standing item remains open.
