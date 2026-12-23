# Queue L97–L99 non-vLLM Colab reads (`mc110`)

## Summary

Staged all **3 newly frozen `0-local` extension strata** since `35eafdf73` (`L97` Yanesha 36p, `L98` 16c French Renaissance archival cursive 20p, `L99` Rarotongan *Iro-nui-ma-oata* 14p; **70 new model-pages**, bringing active extension strata from 219 to **222**) for `paddle-vl16` (`T4:standard`, fallback `L4`), and consolidated with `l91-n130-paddle-r100-20261223` (`333681`, 123p) into **`mc110-paddle-r100-20261223`** (**193p**). Kept all Sherlock-lane vLLM families (`ovisocr3`, `lightonocr3-4b`, `bandit-ocr`) off Colab per the 2026-12-22 owner walkthrough.

## Actions and verification

1. **`l97-l99-paddle-r100-20261223` → `mc110-paddle-r100-20261223` (`paddle-vl16`, p3 r100, `T4:standard`, fallback `L4`)**
   - Verified `3/3` newly frozen strata `ready` via `ext_colab_batch.py scan --strata L97,L98,L99`.
   - Built and staged `l97-l99-paddle-r100-20261223` (**70p**: `L97` 36, `L98` 20, `L99` 14; 86,578,142 image bytes; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `0a952556c24bdc7c8562e17d156d7bc76286cca24a5f61f2f99b734647a7101f`; submitted as `20261223-020207004-W52.bench-lang-script-expand-3956a1` with `--cwd "/Users/cp1/Claude/Archive Suite"`).
   - Consolidated via `ext_colab_batch.py consolidate --max-pages 240 --apply` with `l91-n130-paddle-r100-20261223` (`333681`, 123p) into **`mc110-paddle-r100-20261223`** (**193p**, 283,462,720 image bytes; `L91` 45, `L94` 20, `N121` 13, `N124` 11, `N127` 14, `N130` 20, `L97` 36, `L98` 20, `L99` 14; `candidates_sha256` `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`; `manifest_sha256` `54b55f67619501bd77c6a0dce7305ec392a7b85f237343a291680367d230faee`; pilots `iapucp-ocr-peru-shipibo__ocrperu_l132_p02`, `hawaii-lca-book2-avakonohiki__lca2-p0383`, `epaveldas-lki-milkus__p033`).
   - Queued as **`20261223-020223870-W52.bench-lang-script-expand-e1e3d5`** (`cwd=/Users/cp1/Claude/Archive Suite`, `p3`, `r100`, `fallback_gpu=L4`, replaces `333681` and `3956a1`).

2. **Audit notes & verification**
   - Verified across all 0 running + 28 queued `W52.bench-lang-script-expand` jobs by reading each pack's `candidates.json` and `ext_manifest.jsonl`: **130 `(reader, stratum)` pairs checked, 0 duplicates**.
   - `ext_colab_batch.py plan --batches`: **0 remaining `r100` entries** and **0 remaining non-vLLM entries** across **222 active extension strata** (`0-local: 48`, `1-local: 49`, `2-local: 64`, `3+: 61`, `specialists: 13`, pilot holds `N38:sinhala-pali-lightonocr-1b`, `N40:qari-ocr-v03-2b`).
   - `colab usage`: `Current balance: 2272.42 compute units`, `Usage rate: 1.32/hr`, `Active assignments: 1` (`warm-t4-standard-0cff52`).

## Queue state & cost

- Colab lane: **0 running / 28 queued** for `W52.bench-lang-script-expand` (net 0 new jobs; absorbed 3 newly frozen strata / 70 new model-pages into `mc110`).
- Cost: $0 API spend (Colab subscription CU only).
