# 2026-12-24: score `mc95-qari-ms2800-r200-20261222` remaining strata (N59, N69, N74, N77, QARI-OCR v0.3 2B)

Job `915301` finished with `rc=0` (`REMOTE_STATE:COMPLETED`, 142/142 terminal, 0 errors; T4, 2.025 h, account delta 4.52 CU across 2 concurrent jobs). N53 (20p) and N54 (40p) were already scored from the mid-run snapshot (`9d303ce53`).

Scored the remaining 82 verified replies offline with `ext_colab_score.py` (image and reference SHA-256 verified against `manifest-ext-v1.jsonl`, `input_manifest_sha256: b0f3a9e1e50571a7a51811ed7c8b78fb97b37ea0af6a56a44a5e6bc7790bd971`; `$0`):

- **N59** (21/21, 17 capped, Tier 1): strict NES **6.05%** (95% CI 2.34–10.88%), word F1 0.74%, non-cap NES 25.16%.
- **N69** (20/20, 18 capped, Tier 1): strict NES **13.87%** (95% CI 13.04–14.70%), word F1 0.13%, non-cap NES 13.10%.
- **N74** (21/21, 14 capped, Tier 1): strict NES **8.01%** (95% CI 5.16–10.97%), word F1 0.22%, non-cap NES 16.61%.
- **N77** (20/20, 20 capped, Tier 1): strict NES **4.99%** (95% CI 4.21–5.71%), word F1 0.00%, non-cap NES 0.00%.

`mc95` is now fully scored (142/142 pages across N53, N54, N59, N69, N74, N77). The published `ArchiveOCRBench` copy is behind.
[Card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc95-qari-ms2800-r200-20261222-n59-n69-n74-n77.md).
