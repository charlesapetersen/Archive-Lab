# 2026-12-24: score `mc126-paddle-r100-auto-20261224` mid-run snapshot (L142, N173, N175, N178, N180, N184; PaddleOCR-VL-1.6)

Scored 90 verified replies across six completed Tier-1 strata from the saved mid-run snapshot of `mc126-paddle-r100-auto-20261224` offline with `ext_colab_score.py` (job `f41e42` still running for `N186` and `N187`; image and reference SHA-256 verified against `manifest-ext-v1.jsonl`):

- **L142** (20/20, 0 cap): strict NES **91.80%** (95% CI 87.61–94.20%), word F1 80.65%.
- **N173** (10/10, 10 cap): strict NES **5.91%** (95% CI 5.25–6.55%), word F1 5.49%.
- **N175** (10/10, 1 cap): strict NES **85.74%** (95% CI 66.31–96.07%), word F1 89.12%, non-cap NES 95.26%.
- **N178** (10/10, 0 cap): strict NES **83.07%** (95% CI 78.06–87.41%), word F1 89.16%.
- **N180** (20/20, 5 cap): strict NES **38.70%** (95% CI 28.98–47.50%), word F1 20.02%, non-cap NES 50.37%.
- **N184** (18/20 with text, 3 cap): strict NES **1.34%** (95% CI 0.65–2.11%), word F1 0.00%, non-cap NES 1.57%.

No spend (`$0`). Kept the `mc126` result directory untouched while `f41e42` finishes `N186` and `N187` (**when `mc126` finishes, score only N186 and N187**).
[Card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc126-paddle-r100-auto-20261224-l142-n184.md).
