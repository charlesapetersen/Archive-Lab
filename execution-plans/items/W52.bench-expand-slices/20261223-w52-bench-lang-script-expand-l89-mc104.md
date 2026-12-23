# Queue L89 PaddleOCR first read and consolidate into `mc104-paddle-r100-20261223`

## Summary

Staged the newly frozen `r100` `0-local` Latin-script stratum **`L89`** (20p 18c English Round Hand, 1768–1780, frozen in `3f22e721a`) for `paddle-vl16`, submitted it at `p3 r100` (`T4:standard`, fallback `L4`), and consolidated it with `mc101-paddle-r100-20261223` into **`mc104-paddle-r100-20261223`** (**195p**, 117.9 MB). Kept all Sherlock-lane vLLM families (`ovisocr3`, `lightonocr3-4b`, `bandit-ocr`) off Colab per the 2026-12-22 walkthrough.

## Actions and verification

1. **`l89-paddle-r100-20261223c` → `mc104-paddle-r100-20261223` (`paddle-vl16`, p3 r100, `T4:standard`, fallback `L4`)**
   - Verified `L89` (`20/20 ready`) via `ext_colab_batch.py scan --strata L89`.
   - Built and staged `l89-paddle-r100-20261223c` (20p, 51,118,259 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `863713a4c18e6128e1069b563aaecc0f367caf2fc8937c72e856b27077c1925a`; 0-based pilots `L89:0`, `L89:10`, `L89:19` = `revcity-htr-en-roundhand__rc-apsrevcity-14065`, `revcity-htr-en-roundhand__rc-apsrevcity-1230`, `revcity-htr-en-roundhand__rc-hsprevcity-15679`).
   - Submitted as `20261223-002103657-W52.bench-lang-script-expand-3a0f9c`, then consolidated with `mc101-paddle-r100-20261223` (`8517af`, 175p) via `ext_colab_batch.py consolidate --small-below-pages 190 --apply` into **`mc104-paddle-r100-20261223`** (**195p**, 123,589,076 image bytes: `N115` 20, `L85` 21, `N118` 24, `L86` 20, `N116` 20, `L87` 45, `L88` 25, `L89` 20; `manifest_sha256` `4554bc1e527e2a386eaed256b5de7b1573372756d81fb43c85fae9e68ea655b3`).
   - Queued as **`20261223-002128646-W52.bench-lang-script-expand-090d6a`** (replacing 2 queued jobs).

2. **Audit notes & verification**
   - Verified across all 1 running + 24 queued `W52.bench-lang-script-expand` jobs: **101 `(reader, stratum)` pairs checked, 0 duplicates**.
   - `ext_colab_batch.py plan --batches`: **0 remaining `r100` entries** and **0 remaining non-vLLM entries** across 200 active extension strata (`0-local: 26`, `1-local: 49`, `2-local: 64`, `3+: 61`, `specialists: 13`, pilot holds `N38:sinhala-pali-lightonocr-1b`, `N40:qari-ocr-v03-2b`).
   - Running job `mc75-paddle-r100-20261222` (`16172a`) is still actively retrying `L4` allocation (attempt 20 seen) while `W52.proc-local-compact-managed-ocr` p2 holds the active `T4` runtime; left untouched.

## Queue state & cost

- Colab lane: **1 running / 24 queued**.
- Cost: $0 API spend (Colab subscription CU only).
