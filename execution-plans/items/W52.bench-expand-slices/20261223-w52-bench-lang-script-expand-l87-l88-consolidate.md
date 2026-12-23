# Queue L87/L88 PaddleOCR first reads (`mc101`) and consolidate queued `r200`/`r300` packs (`mc102`, `mc103`)

## Summary

Staged the two newly frozen `r100` `0-local` Latin-script strata (**`L87`** Asháninka 45p, **`L88`** Dharug/English Dawes Notebook B 25p) for `paddle-vl16`, consolidated them with `mc100-paddle-r100-20261222` into **`mc101-paddle-r100-20261223`** (175p, 69.1 MB), and consolidated two additional compatible queued pairs discovered during queue audit (**`mc102-qari-ocr-v03-2b-r200-20261223`** 203p, 238.6 MB; **`mc103-paddle-r300-20261223`** 117p, 26.7 MB). Kept all Sherlock-lane vLLM families (`ovisocr3`, `lightonocr3-4b`, `bandit-ocr`) off Colab per the 2026-12-22 walkthrough.

## Actions and verification

1. **`l87-l88-paddle-r100-20261223` → `mc101-paddle-r100-20261223` (`paddle-vl16`, p3 r100, `T4:standard`, fallback `L4`)**
   - Verified `L87` (`45/45 ready`) and `L88` (`25/25 ready`) in `manifest-ext-v1.jsonl` (both `Latn`, no script specialists).
   - Built and staged `l87-l88-paddle-r100-20261223` (70p, 7,375,322 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `9a0f890ca11797bfcd7279b016142ada6b86d631f5caab47b3d2fe37132c186e`; pilots `iapucp-ocr-peru-ashaninka__ocrperu_l37_p03`, `iapucp-ocr-peru-ashaninka__ocrperu_l27_p04`, `soas-dawes-notebook-b__book-b-page-10`).
   - Submitted as `20261223-001606237-W52.bench-lang-script-expand-83aa1f`, then consolidated with `mc100-paddle-r100-20261222` (`ea72fe`, 105p) via `ext_colab_batch.py consolidate --apply` into **`mc101-paddle-r100-20261223`** (**175p**, 72,470,817 image bytes: `N115` 20, `L85` 21, `N118` 24, `L86` 20, `N116` 20, `L87` 45, `L88` 25; `manifest_sha256` `cb4cec223d54769740ea7e9384dead5c97104bd93f2afde8346768e6e6b80a08`).
   - Queued as **`20261223-001610402-W52.bench-lang-script-expand-8517af`**.

2. **`mc102-qari-ocr-v03-2b-r200-20261223` (`qari-ocr-v03-2b`, p3 r200, `T4:high-mem`, fallback `L4`)**
   - `mc94-qari-ms2800-r200-20261222` (`9d2717`, 179p) and `n118-qari-r200-20261222b` (`bbf21a`, 24p) had identical `candidates.json` (`e5b324fa...`), `family_run.py` (`84aea74647`), GPU slot, fallback, and argv flags, with no local results; `consolidate` had skipped them only because `179 >= 160`.
   - Consolidated via `ext_colab_batch.py consolidate --small-below-pages 190 --apply` into **`mc102-qari-ocr-v03-2b-r200-20261223`** (**203p**, 250,188,809 image bytes: `N15` 40, `N49` 22, `N8` 37, `N48` 40, `N52` 40, `N118` 24; `manifest_sha256` `28e7fd9bffeb98ecb14c7e83ba19edf31213c1d01ae5acd83509b5d1d82c7737`).
   - Queued as **`20261223-001644042-W52.bench-lang-script-expand-054d7c`**.

3. **`mc103-paddle-r300-20261223` (`paddle-vl16`, p3 r300, `T4:standard`, fallback `L4`)**
   - `b234-paddle-n104-20261221` (`a354c1`, 23p `N104`) and `mc88-paddle-r300-20261222` (`7eb393`, 94p `N100,N113,L81`) had identical `candidates.json` (`fb0e9c8f...`), `family_run.py` (`84aea74647`), GPU slot, and fallback, with no local results; `consolidate` had skipped them only because `b234` passed `--upload-results`.
   - Built and staged `mc103-paddle-r300-20261223` (**117p**, 27,983,915 image bytes: `N100` 40, `N104` 23, `N113` 34, `L81` 20; `manifest_sha256` `800ca5222522503a04b6a7bb8f7ecb9f36a84c4c6b9f84d7ad495eb3e9b50998`) and atomically replaced `a354c1` + `7eb393` via `colab-job replace` with **`20261223-001700308-W52.bench-lang-script-expand-a1ad8f`**.

4. **Audit notes & verification**
   - Verified across all 1 running + 24 queued `W52.bench-lang-script-expand` jobs: **100 `(reader, stratum)` pairs checked, 0 duplicates**.
   - Confirmed `b165b-paddle-l54-20261219` (`ae2c1f`, 40p `L54`) differs from `manifest-ext-v1.jsonl` only by legacy unprefixed ID format (`ro-patrascanu-1945-p007` vs `ro-wikisource-patrascanu-1945__ro-patrascanu-1945-p007`); all 40/40 image SHA-256 hashes match.
   - Left recovery packs with partial local results (`mc20c`, `b209e`, `mc38`) untouched.

## Queue state & remaining work

- Colab lane: **1 running / 24 queued** (down from 26 queued while absorbing 70 newly frozen pages; `mc75-paddle-r100-20261222` still retrying `L4` allocation while `W52.proc-local-compact-managed-ocr` p2 holds active `T4`).
- `ext_colab_batch.py plan --batches`: **0 remaining `r100` entries** and **0 remaining non-vLLM entries** across 199 active extension strata (`0-local: 25`, `1-local: 49`, `2-local: 64`, `3+: 61`, `specialists: 13`, pilot holds `N38:sinhala-pali-lightonocr-1b`, `N40:qari-ocr-v03-2b`).
- Cost: $0 API spend (Colab subscription CU only).
