# Score the mc105 PaddleOCR pack (nine strata)

Collected the finished job `20261223-004323695-W52.bench-lang-script-expand-b64dce` (225/225 replies, 47 capped, 0 errors) and scored L78, L79, L80, L82, L83, N117, L84, N119 and L90: [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc105-paddle-r100-20261223-l78-l79-l80-l82-l83-n117-l84-n119-l90.md).

No tracked script writes these pack reports. A scratch wrapper around `ocr_panel_score.score(..., 'extension-v1')` and `ext_colab_batch.locate` reproduced all six published `mc75` rows exactly before scoring this pack. Recipe: references under `BENCH_CORPUS_EXT_KEPT=~/Models/archive-suite/bench-corpus/extension-v1/kept`; page bootstrap `random.Random(52)`, 10,000 `randrange` resamples, bounds at sorted indices `int(.025*n)` and `int(.975*n)-1`; replies under the artifact folder's `results/ocr/<reader>/` (skip `summary.json`); dependencies from `ocr-panel-requirements.txt`.

The queue already held 1 running and 28 queued jobs, so nothing was submitted. The published ArchiveOCRBench pages are behind this result.
