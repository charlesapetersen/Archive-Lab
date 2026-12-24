# 2026-12-24: score `n180-indic-r200-20261224` (N180, Indic-OCR 0.9B)

Scored 20 verified replies offline with `ext_colab_score.py` (job `208869`; image and reference hashes checked).
Strict NES 41.61% (95% CI 27.59–55.20%), word F1 28.47%; 8 of 20 pages hit the 8,192-token cap
(non-cap NES 66.71%). Tier 1 truth. No spend. The published copy is behind.
[Card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-n180-indic-ocr-09b-r200-20261224.md).

Queue was full (3 running, 11 queued) and `autoqueue` (dry run) found no new first read, so nothing was submitted.
Run the scorer as `uv run --with regex --with sacrebleu --with rapidfuzz python3 …`.
