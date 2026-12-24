# 2026-12-24: score N186 and N187 from the finished `mc126-paddle-r100-auto-20261224` (PaddleOCR-VL-1.6)

Job `f41e42` finished (128 verified images). Scored only the two remaining strata offline with `ext_colab_score.py` (a filtered copy of the batch manifest as `--work-dir`; image and reference SHA-256 verified):

- **N186** (14 pages, Tier 1): strict NES **6.94%** (95% CI 4.51-9.42%), word F1 0.11%, 14/14 cap. Replies hold 123,833 characters against 43,685 in the reference.
- **N187** (24 pages, Tier 2): strict NES **10.23%** (95% CI 8.59-11.84%), word F1 0.30%, 24/24 cap. 166,819 characters against 114,131.

Every page hit the 8,192-token cap, so there is no non-cap figure. `mc126` is now fully scored. No spend (`$0`). The published ArchiveOCRBench copy is behind.
[Card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc126-paddle-r100-auto-20261224-n186-n187.md).
