# Queue L85/N118 PaddleOCR (consolidated with N115) and requeue BDRC Tibetan & Urdu specialists

## Summary

Following the 2026-12-22 walkthrough (keep post-bundle `OvisOCR3`, `LightOnOCR-3`, and `bandit-ocr` vLLM packs off Colab for next week's Sherlock bundle; focus Colab on PaddleOCR/Kraken/Calamari/Qari and non-vLLM specialists), staged the new `L85` and `N118` `paddle-vl16` first reads, consolidated them with the queued `N115` pack, and requeued two unqueued `r200` specialist packs after SHA-256 verification.

## Actions and verification

1. **`mc98-paddle-r100-20261222` (`paddle-vl16`, p3 r100, T4 Standard with L4 fallback)**
   - Built and staged `l85-n118-paddle-r100-20261222` (45 frozen pages: `L85` Cook Islands Māori 21p, `N118` Eastern Turki / Jarring Prov. 9 24p; 11,305,222 bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`, byte-identical to `mc96b-paddle-r100-20261222`; `manifest_sha256` `da0eaaeaa8501935edd18594f6afd635c604355bd52bcc360ca5f92a4e719cfd`).
   - Submitted as `20261222-234610904-W52.bench-lang-script-expand-b937a9`, then ran `ext_colab_batch.py consolidate --apply` to atomically merge it with waiting `n115-paddle-r100-20261222b` (`20261222-210812298-W52.bench-lang-script-expand-557f60`, 20p).
   - Replacement pack `mc98-paddle-r100-20261222` contains **65 pages** (19,600,080 image bytes: `N115` 20, `L85` 21, `N118` 24; `manifest_sha256` `b7b8f31ceccb7c08b7eceab1adab9344392bf73bba5f1689ec9b94bf7990cc01`; pilots `pgp_cudl_pre1000_geniza__pgpid1669_1r`, `jps-rarotonga-1919__p069`, `atmo_jarring_prov9__prov9_13a`), queued as **`20261222-234624694-W52.bench-lang-script-expand-2ec62f`**.

2. **`b239-bdrc-tibetan-n103-20261221` (`bdrc-tibetan-ocr`, p3 r200, L4)**
   - Prior job `20261221-212733454-W52.bench-lang-script-expand-943834` exited `rc=1` immediately with `PermissionError` under `/usr/bin/python3` when opening `colab-pack.json` in `~/Library/Application Support/...`.
   - Re-verified all **30/30** staged images against `ext_manifest.jsonl` SHA-256 (0 bad, 0 missing).
   - Resubmitted using `/opt/homebrew/bin/python3` as **`20261222-234610970-W52.bench-lang-script-expand-3b5146`**.

3. **`b205b-urdu-n10-20261221` (`urdu-nastaliq-qwen3vl-2b`, p3 r200, L4 with T4:high-mem fallback)**
   - Prior job `20261222-201507350-W52.bench-lang-script-expand-a335e7` was cancelled (`rc=-15`) after L4 allocation retries timed out.
   - Re-verified all **40/40** staged images against `ext_manifest.jsonl` SHA-256 (0 bad, 0 missing).
   - Resubmitted as **`20261222-234611036-W52.bench-lang-script-expand-3fa5bb`**.

## Queue state & remaining work

- Colab lane after changes: **1 running / 26 queued** (`mc75-paddle-r100-20261222` running; balance 2,275.61 CU).
- `ext_colab_batch.py plan --batches` shows 197 active extension strata (`0-local: 23`, `1-local: 51`, `2-local: 64`, `3+: 59`, `specialists: 13`), with `N38:sinhala-pali-lightonocr-1b` and `N40:qari-ocr-v03-2b` in `SPECIALIST_PILOT_HOLDS`.
- Non-vLLM remaining for the next slice: **`L86`** (20p English royal Court Hand, `paddle-vl16`, `r100`). All other unqueued plan entries are Sherlock-lane vLLM families (`ovisocr3`, `lightonocr3-4b`, `bandit-ocr`).
- Rehearsal scratch kept: `~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-lang-script-expand-l85-n118-paddle-r100-20261222c/source` (referenced by staged pack metadata); two empty failed-build directories were removed.
- Cost: $0 API spend (Colab subscription CU only).
