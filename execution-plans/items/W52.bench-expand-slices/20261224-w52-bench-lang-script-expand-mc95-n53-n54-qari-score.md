# 2026-12-24: score `mc95-qari-ms2800-r200-20261222` mid-run snapshot (N53, N54, QARI-OCR v0.3 2B)

Scored 60 verified replies from the saved mid-run snapshot of `mc95-qari-ms2800-r200-20261222` offline with `ext_colab_score.py` (image and reference SHA-256 verified against `manifest-ext-v1.jsonl`; job `915301` is still running for the remaining strata `N59`, `N69`, `N74`, `N77`):

- **N53** (20/20, 14 capped, Tier 1): strict NES **10.07%** (95% CI 7.18–13.42%), word F1 1.19%, non-cap NES 19.05%.
- **N54** (40/40, 4 capped, Tier 1): strict NES **31.92%** (95% CI 27.99–35.39%), word F1 5.79%, non-cap NES 35.02%.

No spend (`$0`). Kept the `mc95` result directory untouched while `915301` completes `N59`, `N69`, `N74`, and `N77` (**when `mc95` finishes, score only N59, N69, N74 and N77**). The published copy is behind.
[Card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc95-qari-ms2800-r200-20261222-n53-n54.md).
