# 2026-12-24: Score mc141 PaddleOCR-VL-1.6 and finish the N235 withdrawal

Offline scoring, `$0`. Standing item stays open.

- `mc141` (job `27d155`, `rc=0`): scored `N234`, `N236`, `N246`, `N248`, `N250`, `N252`, `N253` (114p). Card: `ext-mc141-paddle-r100-auto-20261224.md`.
- `4ea882684` had not added `N235` to `withdrawn_strata`, so the scorer stopped on its pages. Added.
- Scorer needs: `uv run --with regex --with rapidfuzz --with sacrebleu python3 .../ext_colab_score.py`.
- Still out: QARI `mc141` (`7616fe`) was waiting for a T4 High-RAM slot; no new packs submitted (lane full).
- Unrelated, open: `test_live_requested_leads_carry_a_complete_request` fails on `tatar-yasalma-ocr-benchmark.json` (`bench_progress.py --audit` passes).
