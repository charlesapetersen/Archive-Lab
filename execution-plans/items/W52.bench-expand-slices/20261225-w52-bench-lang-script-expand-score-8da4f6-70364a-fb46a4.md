# 2026-12-25 — Score `8da4f6` (`N290`+`N309` Qari), `70364a` (`mc140` Honkoku), & `fb46a4` (`mc159` Indic); pilot-hold `N298:qari-ocr-v03-2b`

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab balance `2185.40 CU`, `1` active assignment `1612aa`)

## 1. Scored Colab results (147 pages across 9 strata)

All scored offline via `ArchiveProcessor/scripts/segbench/colab/ext_colab_score.py` (`torch-env/bin/python`, frozen manifest rows, image/truth/result SHA-256 verified):

| Pack (Job ID) | Reader | Stratum | Replies | Cap | Strict NES (95% CI) | Word F1 | Non-cap NES | Cost / Time |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `n290-n309-qari-r200-20261225b` (`8da4f6`, `rc=0`) | QARI-OCR v0.3 2B (Colab T4) | `N290` | 13/13 | 1 | **21.12%** (18.34–23.83%) | **11.46%** | 22.00% | `0.73 CU`, `0.29 h` (`load 270.1 s`, `wall 520.4 s`) |
| `n290-n309-qari-r200-20261225b` (`8da4f6`, `rc=0`) | QARI-OCR v0.3 2B (Colab T4) | `N309` | 12/12 | 5 | **24.92%** (17.00–32.34%) | **8.89%** | 36.14% | (same pack) |
| `mc140-honkoku-ocr-r200-20261224c` (`70364a`, `rc=0`) | Honkoku-OCR (Colab T4) | `N175` | 10/10 | 0 | **8.22%** (7.65–8.76%) | **64.40%** | 8.22% | `0.52 CU`, `0.227 h` (`load 25.2 s`, `wall 680.2 s`) |
| `mc140-honkoku-ocr-r200-20261224c` (`70364a`, `rc=0`) | Honkoku-OCR (Colab T4) | `N178` | 10/10 | 0 | **27.41%** (12.50–43.26%) | **61.69%** | 27.41% | (same pack) |
| `mc140-honkoku-ocr-r200-20261224c` (`70364a`, `rc=0`) | Honkoku-OCR (Colab T4) | `N196` | 35/35 | 0 | **62.22%** (55.99–68.00%) | **72.70%** | 62.22% | (same pack) |
| `mc140-honkoku-ocr-r200-20261224c` (`70364a`, `rc=0`) | Honkoku-OCR (Colab T4) | `N198` | 13/13 | 0 | **68.39%** (60.43–76.11%) | **81.95%** | 68.39% | (same pack) |
| `mc140-honkoku-ocr-r200-20261224c` (`70364a`, `rc=0`) | Honkoku-OCR (Colab T4) | `N200` | 30/30 | 0 | **38.63%** (35.69–41.44%) | **56.79%** | 38.63% | (same pack) |
| `mc159-indic-ocr-09b-r200-20261225` (`fb46a4`, `rc=1`*) | IndicOCR-0.9B (Colab T4) | `N297` | 12/12 | 0 | **75.29%** (70.58–79.50%) | **53.40%** | 75.29% | `load 123.9 s`, `wall 99.1 s` (`ok 23`, `cap 1`, `error 0`) |
| `mc159-indic-ocr-09b-r200-20261225` (`fb46a4`, `rc=1`*) | IndicOCR-0.9B (Colab T4) | `N307` | 12/12 | 1 | **86.98%** (80.89–91.08%) | **79.26%** | 89.68% | (same pack) |

\*`fb46a4` completed 100% (`completed_raw`, all 32 files copied to `/Users/cp1/.local/state/archive-autonomous/artifacts/mc159-indic-ocr-09b-r200-20261225`); `rc=1` occurred only at post-fetch `plan-edit.sh release` because the consolidated source jobs (`c84b97`, `5e398e`) omitted `--no-release`.

## 2. Measurement cards

- [`ext-n290-n309-qari-r200-20261225b.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-n290-n309-qari-r200-20261225b.md) (`.json`)
- [`ext-mc140-honkoku-ocr-r200-20261224c.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc140-honkoku-ocr-r200-20261224c.md) (`.json`)
- [`ext-mc159-indic-ocr-09b-r200-20261225.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc159-indic-ocr-09b-r200-20261225.md) (`.json`)

## 3. Diagnosed `14fcdd` (`n298-qari-r200-20261225c`, `rc=1`) & added pilot hold

- **Job:** `20261225-030037247-W52.bench-lang-script-expand-14fcdd` (`rc=1`, `0.39 CU`, `0.26 h`, T4 `--high-mem`).
- **Cause:** Not a runner error — `qari-ocr-v03-2b` collapsed on `0/3` pilot pages of `N298` (Malay Jawi cursive manuscript, `leiden-or3346-syair-kampung-gelam-1847`), repeating Arabic HTML tokens to the `8192`-token cap (`status: cap`).
- **Action:** Added `('N298', 'qari-ocr-v03-2b')` to `SPECIALIST_PILOT_HOLDS` in `ArchiveProcessor/scripts/segbench/corpus/ext_colab_batch.py` so `plan` stops re-offering it unchanged. Verified `test_ext_colab_batch_plan` + `test_ext_colab_autoqueue`: `23/23 OK` (`3.012 s`).
