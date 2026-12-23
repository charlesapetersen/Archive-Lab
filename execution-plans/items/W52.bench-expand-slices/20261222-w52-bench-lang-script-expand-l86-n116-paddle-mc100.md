# Queue L86 and N116 PaddleOCR first reads (consolidated into `mc100-paddle-r100-20261222`)

## Summary

Following the 2026-12-22 walkthrough (keep post-bundle `OvisOCR3`, `LightOnOCR-3`, and `bandit-ocr` vLLM packs off Colab for next week's Sherlock bundle; focus Colab on PaddleOCR/Kraken/Calamari/Qari and non-vLLM specialists), staged the remaining `r100` `paddle-vl16` first reads for **`L86`** (English royal Court Hand, 20p) and **`N116`** (Coptic ostraca, 20p; rotated to `paddle-vl16` by `ext_colab_batch.py plan` after `L86` was queued), and consolidated both with the waiting `mc98-paddle-r100-20261222` pack (65p: `N115`, `L85`, `N118`).

## Actions and verification

1. **`l86-paddle-r100-20261222b` (`paddle-vl16`, p3 r100, T4 Standard with L4 fallback)**
   - Verified `L86` scan status: `20/20 ready`.
   - Built and staged `l86-paddle-r100-20261222b` (20 frozen pages, 10,135,757 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`, byte-identical to `mc98-paddle-r100-20261222`; `manifest_sha256` `08f141d5f0e3d74790050b82aa4aa61bb206145391e845137b0c05e6aac3884b`; pilots `L86:0`, `L86:10`, `L86:19`).
   - Submitted as `20261222-235112965-W52.bench-lang-script-expand-b4c083`, then consolidated with `mc98-paddle-r100-20261222` (`20261222-234624694-W52.bench-lang-script-expand-2ec62f`) into `mc99-paddle-r100-20261222` (85p, 29,735,837 image bytes).

2. **`n116-paddle-r100-20261222` (`paddle-vl16`, p3 r100, T4 Standard with L4 fallback)**
   - Verified `N116` scan status: `20/20 ready`.
   - Built and staged `n116-paddle-r100-20261222` (20 frozen pages, 35,359,658 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `f737dd23fab65a21db4a9b9a57ea81a26c4b08b615503510649016fc4027b838`; pilots `N116:0`, `N116:10`, `N116:19`).
   - Submitted as `20261222-235153485-W52.bench-lang-script-expand-8fcdb9`, then consolidated with `mc99-paddle-r100-20261222` via `ext_colab_batch.py consolidate --apply`.

3. **Final consolidated pack: `mc100-paddle-r100-20261222`**
   - Contains **105 pages** (65,095,495 image bytes: `N115` 20, `L85` 21, `N118` 24, `L86` 20, `N116` 20; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `28de19978f687c16d1d41e0103acc0deecfaf23b6d1d691191ef9a8a3e8ed365`).
   - Pilots: `pgp_cudl_pre1000_geniza__pgpid1669_1r`, `jps-rarotonga-1919__p069`, `atmo_jarring_prov9__prov9_13a`.
   - Queued as **`20261222-235157203-W52.bench-lang-script-expand-ea72fe`** (`p3 r100`, `T4:standard` with `L4` fallback).

## Queue state & remaining work

- Colab lane after changes: **1 running / 26 queued** (`mc75-paddle-r100-20261222` running on `L4` fallback).
- `ext_colab_batch.py plan --batches` shows **0 remaining `r100` entries** and **0 remaining non-vLLM entries** across 197 active extension strata (`0-local: 23`, `1-local: 49`, `2-local: 64`, `3+: 61`, `specialists: 13`, pilot holds `N38:sinhala-pali-lightonocr-1b`, `N40:qari-ocr-v03-2b`). All remaining unqueued plan entries are Sherlock-lane vLLM families (`bandit-ocr`, `ovisocr3`, `lightonocr3-4b`).
- Cost: $0 API spend (Colab subscription CU only).
