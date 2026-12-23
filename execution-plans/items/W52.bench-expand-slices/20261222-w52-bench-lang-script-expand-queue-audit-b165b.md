# Audit queued W52 Colab packs and fix `b165b-paddle-l54-20261219` Python binary

## Summary

Audited all **27** running/queued `W52.bench-lang-script-expand` Colab packs (1 running `mc75-paddle-r100-20261222`, 26 queued) and verified `ext_colab_batch.py plan --batches` and `consolidate`. Found **0 missing images**, **0 duplicate `(reader, stratum)` pairs**, **0 remaining non-vLLM unqueued entries**, and **1 queued job still using bare `python3`** (Apple Python, which risks `PermissionError` as previously seen on `b239-bdrc-tibetan-n103-20261221`).

## Actions and verification

1. **Full queue audit (27 packs)**
   - Checked `candidates.json`, `ext_manifest.jsonl`, image presence, and `colab_support/family_run.py` SHA-256 across all running and queued `W52.bench-lang-script-expand` jobs.
   - Missing images: **0**. Duplicate `(reader, stratum)` pairs across running+queued: **0**.
   - Six older packs (`4635bc`, `637bc8`, `23ad8d`, `55137f`, `4f27e0`, `389c92`) carry `family_run.py` `af888bb8f75c`, which differs from `84aea7464700` only by casting JSON string `logit_bias` keys to `int` (unused by `paddle-vl16` and `qari-ocr-v03-2b`).
   - `b165b-paddle-l54-20261219` (`4635bc`, 40p `L54`, 21,364,999 image bytes, `candidates_sha256` prefix `fb0e9c8f2154`): verified **40/40** images on disk match `ext_manifest.jsonl` SHA-256.

2. **Atomic replacement of `4635bc` (`b165b-paddle-l54-20261219`)**
   - Old job `20261219-204834277-W52.bench-lang-script-expand-4635bc` used bare `python3` and omitted `--no-high-mem`.
   - Atomically replaced via `colab-job replace` with **`20261222-235550920-W52.bench-lang-script-expand-ae2c1f`** (`p3 r400`, `T4:standard` with `--no-high-mem` and `L4` fallback, pinned to `/opt/homebrew/bin/python3`).
   - Re-ran `ext_colab_batch.py consolidate`: no eligible consolidations.

## Queue state & remaining work

- Colab lane: **1 running / 26 queued** (`mc75-paddle-r100-20261222` running; retrying `L4` allocation while `W52.proc-local-compact-managed-ocr` p2 jobs hold the active `T4` runtime `warm-t4-standard-0cff52`).
- `ext_colab_batch.py plan --batches`: **0 remaining `r100` entries** and **0 remaining non-vLLM entries** across 197 active extension strata (`0-local: 23`, `1-local: 49`, `2-local: 64`, `3+: 61`, `specialists: 13`; pilot holds `N38:sinhala-pali-lightonocr-1b`, `N40:qari-ocr-v03-2b`). All remaining unqueued plan entries are Sherlock-lane vLLM families (`bandit-ocr`, `ovisocr3`, `lightonocr3-4b`), kept off Colab per the 2026-12-22 walkthrough.
- Cost: $0 API spend (audit and queue hygiene only).
