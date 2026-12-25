# 2026-12-25 — Queue `N298` Qari & `N297` Indic `r200` specialists; test & mirror audit

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab balance `2189.37 CU`, usage rate `0.00/hr`, active assignments `0`)

## 1. Queued two newly frozen `r200` specialists (`vllm-ocr-ext`)

`ext_colab_batch.py plan --limit 500 --json` surfaced two newly frozen unqueued `r200` specialist pairs (both passed `ext_colab_batch.py scan` SHA-256 verification and were staged with explicit `--pack-type vllm-ocr-ext` and 0-indexed `--pilot` pages):

| Stratum | Language / Script | Pages | Specialist | Pack name | `manifest_sha256` | Colab job ID | Slot |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| `N298` | Malay (Jawi) / `Arab` (Tier 1.b) | 10 | `qari-ocr-v03-2b` (`b6-spec-qari.candidates.json`) | `n298-qari-r200-20261225c` | `71dda6e9f628ed0eab5d9ce503fb97935ae7e8e9f8c909b373ab2451a5e55958` | `20261225-030037247-W52.bench-lang-script-expand-14fcdd` | `T4 --high-mem` (fb `L4`, `p3 r200`) |
| `N297` | Awadhi / `Deva` (Tier 3 South Asia) | 12 | `indic-ocr-09b` (`b6-spec-indic.candidates.json`) | `n297-indic-r200-20261225c` | `afc88343386f2805dea2f8a3a3f748117635f704dc8ef4644dd8ee45ff79fa77` | `20261225-030037308-W52.bench-lang-script-expand-c84b97` | `T4 --standard` (fb `L4`, `p3 r200`) |

- Verified `pack-type.json = {"pack_type": "vllm-ocr-ext"}` on both staged packs before submission.
- Image max dimensions verified: `N298` max `2370px` (≤ `2800px` Qari limit), `N297` max `1498px`.
- Pilots: `N298:0,4,9` (`p013, p006, p010`) and `N297:0,5,11` (`p111, p116, p113`).
- Re-checked `ext_colab_batch.py plan --limit 500 --json`: remaining unqueued `r200` is solely `N229 bandit-ocr` (`23p`, in Sherlock bundle `20261224b`).

## 2. Checks & audits

- `ArchiveOCRBench` unit tests: **`120/120 OK`** (`77.792 s`); `build.py --check` (`up to date`); `build_strata_index_meta.py --check` (`rc=0`).
- `ext_colab_batch.py consolidate`: no small queued Colab packs eligible.
- `ext_colab_batch.py autoqueue` (dry-run): 2 ready `r100` `paddle-vl16` packs (`87p` and `118p`, left for `upkeep.sh` per 2026-12-23 rule).
- Recent `kept/` mirror parity verified on both `~/Models` and `/Volumes/Archive Test/Models`: `N271` (`61/61`), `L179` (`25/25`), `L180` (`45/45`), `L181` (`31/31`), `L182` (`23/23`), `L183` (`27/27`), `N294` (`29/29`), `N295` (`25/25`), `N296` (`25/25`), `N297` (`25/25`), `N298` (`21/21`).
- Full `kept/` mirror audit: `444` local dirs vs `353` on `/Volumes/Archive Test` (`92` older dirs only local incl. `N161`, `N193`, `N234`, `N258`; `1` only on vol: `L84`; `18` older file-count mismatches: `E1`, `L17`, `L19`, `L21`, `L27`, `L87`, `N158`, `N26`, `N29`–`N35`, `N40`, `N45`, `N66`). Not copied in this slice to keep it bounded.
- Colab queue state: `0` running, `7` queued (`r200`: `326a8b` — hit L4 allocation refusal attempt 21, `330f96`, `5f4b41`, `c1d1d0`, `a7b2c2`, `14fcdd`, `c84b97`).
- Recovered worktree manifests (`2cede79ef` from 2026-12-21 and `22ec031b3` from 2026-12-23) are superseded / already on `main` per prior audit.
