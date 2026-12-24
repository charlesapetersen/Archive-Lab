# 2026-12-24: Complete `mc106` QARI scoring (`N118`, `N120`)

Offline, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Collected completed job `9fb68f`** (`mc106-qari-ocr-v03-2b-r200-20261223`, Google Colab `T4:high-mem`, `rc=0`, `state=completed_raw`, `226/226` terminal: `113 ok, 113 cap, 0 error`, load `250.4` s, wall `8284.1` s, account delta `6.33` CU, `$0` API).
2. **Scored remaining 2 strata (47p, Tier 1) offline with `ext_colab_score.py`** (filtered manifest copy of `manifest-ext-v1.jsonl`, `input_manifest_sha256: eb25d2ed9bb2944ce40a7cd2dedf53b561fc0c1aa1ba77781bd568066f9ae195`, image/truth/result SHA-256 verified):
   - **`N118` (24p):** 24/24 with text, 15 cap, 0 err | strict NES **11.18%** (7.31%–15.32%) | WF1 **0.98%** (0.47%–1.61%) | non-cap NES **23.82%**
   - **`N120` (23p):** 23/23 with text, 15 cap, 0 err | strict NES **6.98%** (4.52%–9.75%) | WF1 **0.00%** (0.00%–0.00%) | non-cap NES **14.90%**
   - `mc106` is now **100% scored** (all 226/226 pages across `N8`, `N15`, `N48`, `N49`, `N52`, `N118`, `N120`).
   - `ArchiveOCRBench/build.py --validate` passed for **386** strata.
3. **Checked Colab queue & maintenance:**
   - 1 running (`4ca912`, `mc112r-honkoku-ocr-r200-20261224b` downloading/loading weights), 9 queued (`r100`: `59aa98`, `a62ecf`, `5ab715`, `caeb29`; `r200`: `326a8b`, `44dc04`, `5a5c85`, `330f96`, `52e046`).
   - `ext_colab_batch.py autoqueue` dry-run: no ready packs (`40p` `r300` `L149` waiting).
   - `ext_colab_batch.py consolidate` dry-run: no small queued Colab packs eligible.

## Next steps

- Monitor `4ca912` (Honkoku OCR) and queued `r100`/`r200` packs as they finish.
- Rebuild `ArchiveOCRBench` generated outputs to pick up `mc106` `N118`/`N120` (plus any newer scored strata).
