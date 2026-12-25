# W52.bench-lang-script-expand — Scope `urdu-nastaliq-qwen3vl-2b` to Urdu & Colab Queue Check

Date: 2026-12-24
Cost: `$0` (zero Colab units, zero API spend).

- **Fixed spurious `rank 200` specialist offer on `N246`:** `ext_colab_batch.py` previously mapped all `Aran`-script strata to `urdu-nastaliq-qwen3vl-2b`, even though `b6-spec-urdu-nastaliq.candidates.json` uses an Urdu-specific prompt (`"Read all the Urdu text in this image exactly as written."`). Four consecutive sessions had to manually skip `N246` (15p Persian Qajar Shikaste-Nastaliq manuscript). Added `SPECIALIST_LANGUAGES = {'urdu-nastaliq-qwen3vl-2b': frozenset({'Urdu'})}` and enforced it in `compute_plan()`.
- **Verification:** Added `test_compute_plan_scopes_urdu_nastaliq_to_urdu` in `test_ext_colab_batch_plan.py` (`17/17 OK`). `ext_colab_batch.py plan` now emits zero spurious `rank 200` offers (`N246` excluded; `N10` Urdu remains eligible).
- **Queue & result check:**
  - `ext_colab_batch.py consolidate` (dry-run): no small queued packs eligible for consolidation.
  - `ext_colab_batch.py autoqueue --json`: `0` ready packs (`N279, N281, N280, N271` 77p `r100` and `L149` 40p `r300` waiting for upkeep).
  - Running (`3`): `dc2573` (`mc146` QARI, 67/165 json in snapshot: `N154` 10, `N159` 20, `N161` 16, `N171` 13 already scored; `N217` 8/20 in progress), `8415ec` (`mc148` retrying L4 allocation, attempt 21), `551eb9` (`mc151` retrying T4 allocation, attempt 11).
  - `mc143` (`6d6ab5`, `rc=1` connection lost): 67 json held locally (`N238` 16, `N254` 25, `N256` 11 already scored; `N240` 15/19 incomplete and already requeued in `mc152b` `e35a19`).
  - Queued (`10`): `e35a19`, `1ceb90`, `326a8b`, `330f96`, `5f4b41`, `95dd8f`, `c1d1d0`, `8c8169`, `a6cbf3`, `bfddcc`.
  - `strata_index_meta.json`: `N271..N281` all present (`True`).
