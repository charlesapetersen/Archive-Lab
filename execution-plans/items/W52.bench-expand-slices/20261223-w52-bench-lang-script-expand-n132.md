# Queue N132 non-vLLM Colab reads (`paddle-vl16`, `qari-ocr-v03-2b`)

## Summary

Staged the **1 newly frozen `0-local` extension stratum** since `ffebcf427` (`N132` Wolof Ajami *Manāfiʿu l-Muslim*, 18p, `4305df05f`, bringing active extension strata from 222 to **223**) for both eligible non-vLLM Colab-lane readers: `paddle-vl16` (`r100`, `T4:standard`, fallback `L4`) and `qari-ocr-v03-2b` (`r200`, `max_side=2800`, `T4:high-mem`, fallback `L4`). Kept all Sherlock-lane vLLM families (`ovisocr3`, `lightonocr3-4b`, `bandit-ocr`) off Colab per the 2026-12-22 owner walkthrough.

## Actions and verification

1. **`n132-paddle-r100-20261223b` (`paddle-vl16`, p3 r100, `T4:standard`, fallback `L4`)**
   - Verified `N132 18/18 ready` via `ext_colab_batch.py scan --strata N132`.
   - Built and staged **18p** (`353,422,918` image bytes, RGBA PNGs; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `f26eaf22ac1c9d5bae38bbf9ebf38aef6baaf4901b545713677537b4ee9dd30e`; pilots `ajami-htr-manafiu-l-muslim__manafiu_p01`, `ajami-htr-manafiu-l-muslim__manafiu_p15`, `ajami-htr-manafiu-l-muslim__manafiu_p11`).
   - Queued as **`20261223-020755699-W52.bench-lang-script-expand-154660`** (`cwd=/Users/cp1/Claude/Archive Suite`, `p3`, `r100`, `fallback_gpu=L4`, `/opt/homebrew/bin/python3`).

2. **`n132-qari-r200-20261223b` (`qari-ocr-v03-2b`, `max_side=2800`, p3 r200, `T4:high-mem`, fallback `L4`)**
   - Built and staged **18p** (`353,422,918` image bytes, RGBA PNGs; `candidates_sha256` `e5b324fab6d494cb10d205ffddafbb0fa353687e1d76e31d713b4a6142b4e47b`; `manifest_sha256` `f26eaf22ac1c9d5bae38bbf9ebf38aef6baaf4901b545713677537b4ee9dd30e`; same 3 pilots).
   - Queued as **`20261223-020755771-W52.bench-lang-script-expand-f20d33`** (`cwd=/Users/cp1/Claude/Archive Suite`, `p3`, `r200`, `fallback_gpu=L4`, `/opt/homebrew/bin/python3`).

3. **Consolidation & audit**
   - `ext_colab_batch.py consolidate --max-pages 240 --apply` returned no eligible merges (both packs are 353 MB RGBA PNGs, staying standalone).
   - Verified across all 30 queued `W52.bench-lang-script-expand` jobs by reading each pack's `candidates.json` and `ext_manifest.jsonl`: **132 `(reader, stratum)` pairs checked, 0 duplicates**.
   - `ext_colab_batch.py plan --batches`: **0 remaining `r100` entries** and **0 remaining non-vLLM entries** across **223 active extension strata** (`0-local: 49`, `1-local: 49`, `2-local: 64`, `3+: 61`, `specialists: 13`, pilot holds `N38:sinhala-pali-lightonocr-1b`, `N40:qari-ocr-v03-2b`).
   - Colab status: 2 running (`p2`: `W52.proc-local-compact-managed-ocr` on T4, `W46.layout-by-reader-size` on A100), balance `2272.53 CU` (`rate_cu_per_hr: 1.32`).

## Queue state & cost

- Colab lane: **0 running / 30 queued** for `W52.bench-lang-script-expand` (+2 new jobs for `N132`: `154660`, `f20d33`).
- Cost: $0 API spend (Colab subscription CU only).
