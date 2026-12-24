# 2026-12-24 — Resolve `L149` rank difference (`autoqueue` vs `plan`) & queue check

- **Item:** `W52.bench-lang-script-expand` (standing; `$0` API spend)
- **Finding:** `L149` appears as `r300` in `ext_colab_batch.py autoqueue` and `r100` in `plan` because staged Sherlock pack `ext-lo-73strata-20261224` already claims `('L149', 'lightonocr3-4b')`. `_taken_pairs()` (used by `autoqueue`) includes recently staged packs to avoid duplicating Sherlock bundles, while `_load_inflight_pairs()` (used by `plan`) only queries the live Colab lane. Both are working as intended.
- **Colab queue state:** 3 running total (`4ca912` for W52, plus `65e4f8` and `7748f9` for `W46.layout-by-reader-size` at `p2 r100`), 9 W52 queued (`59aa98`, `a62ecf`, `5ab715`, `caeb29`, `326a8b`, `44dc04`, `5a5c85`, `330f96`, `52e046`). `4ca912` (`mc112r-honkoku-ocr-r200-20261224b`, `T4:high-mem` warm session) has loaded `550/550` weights and is still running with no errors.
- **Recovered work / prior worktree check:** Both retired manifests (`20261221-144252`, `20261223-152023`) and `suite-wt-w52-lse-20261224-083335-52547` (clean, 128 commits behind `origin/main`) are already landed.
- **Dry-runs:** `autoqueue` shows only `L149` waiting at `r300` (40p, 40.8 MB); `consolidate` shows no eligible packs. `ArchiveOCRBench` rebuild already published at `49d1fc164`.
- **Next session:** monitor `4ca912` (`honkoku-ocr-ext` gate for `N200,N198,N196,N178,N175`) and `326a8b` (`urdu-nastaliq-qwen3vl-2b` gate for `N222`), and collect/score newly completed packs.
