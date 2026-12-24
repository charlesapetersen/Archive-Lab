# 2026-12-24: score `mc128-paddle-r100-auto-20261224` (L131, L138, L139, L141, N177, N191, N192, N193, PaddleOCR-VL-1.6)

Job `df3fea` finished with `rc=0` (`REMOTE_STATE:COMPLETED`, 145/145 terminal, 129 ok, 16 cap, 0 errors; T4, 0.685 h, account delta 1.11 CU across 4 concurrent jobs).

Scored all 145 verified replies offline with `ext_colab_score.py` (image and reference SHA-256 verified against `manifest-ext-v1.jsonl`, `input_manifest_sha256: 02efb6ee4bf3a8711d03faeca59629b4f5f2854dd8e64e2abc6fd48d5b873e83`; `$0`):

- **L131** (16/16, 0 cap, Tier 2): strict NES **96.28%** (95.62%–97.01%), word F1 96.07%.
- **L138** (16/16, 1 cap, Tier 2): strict NES **77.83%** (62.10%–91.32%), word F1 88.39%, non-cap NES 82.55%.
- **L139** (10/10, 5 cap, Tier 1): strict NES **29.40%** (12.77%–46.81%), word F1 7.46%, non-cap NES 56.00%.
- **L141** (20/20, 0 cap, Tier 1): strict NES **97.17%** (96.66%–97.67%), word F1 90.02%.
- **N177** (9/10, 4 cap, Tier 1): strict NES **15.32%** (2.46%–31.00%), word F1 16.64%, non-cap NES 25.44%.
- **N191** (24/24, 0 cap, Tier 2): strict NES **88.93%** (84.90%–92.50%), word F1 96.48%.
- **N192** (36/36, 0 cap, Tier 2): strict NES **88.61%** (84.09%–91.44%), word F1 72.58%.
- **N193** (13/13, 6 cap, Tier 1): strict NES **5.76%** (1.94%–10.11%), word F1 1.25%, non-cap NES 8.97%.

`mc128` is now fully scored (145/145 pages). The published `ArchiveOCRBench` copy is behind.
[Card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc128-paddle-r100-auto-20261224.md).
