# Score the mc75 PaddleOCR pack (six strata)

Collected the finished job `20261222-193815731-W52.bench-lang-script-expand-16172a` (219/219 replies, 45 capped, 0 errors) and scored all six strata: [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc75-paddle-r100-20261222-n108-n111-l76-l73-n106-n109.md).

No tracked script writes these pack reports. The session used a scratch wrapper around `ocr_panel_score.score(..., 'extension-v1')`, `ext_colab_batch.locate` (with `BENCH_CORPUS_EXT_KEPT=~/Models/archive-suite/bench-corpus/extension-v1/kept`) and a seed-52 page bootstrap. It reproduced the published `L65` means exactly and its intervals to four places; `chars_read`/`truth_chars` count normalized characters without spaces.

The queue already held 1 running and about 29 queued jobs, so nothing was submitted. The published ArchiveOCRBench pages are behind this result.
