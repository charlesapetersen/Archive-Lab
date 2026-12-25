# W52.bench-lang-script-expand — Restore `L168` mirrors, fix `L170` `gt_review.json` key, and rebuild `ArchiveOCRBench`

- **Date:** 2026-12-24
- **Cost:** `$0` (no GPU jobs submitted, no paid APIs)
- **Actions:**
  1. **Restored `L168` `kept/` mirrors (`15/15` verified):** `autoqueue --json` flagged `not_ready: ["L168"]` (`ext_colab_batch.py scan --strata L168` reported `0/15 needs reconstruction`). Verified all 15 PNG and 15 TXT files in `/Users/cp1/Library/Caches/ArchiveSuiteRehearsal/l168_kunza/stage/pages` match `manifest-ext-v1.jsonl` SHA-256 hashes, copied `pages/` and `source-pairs.jsonl` to both `/Users/cp1/Models/archive-suite/bench-corpus/extension-v1/kept/L168` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/L168` (`diff -qr` clean). Re-check: `ext_colab_batch.py scan --strata L168` → `15/15 ready`; `autoqueue --json` → `not_ready: []` (1 pending `paddle-vl16` `r100` pack of `118`p awaiting `upkeep.sh`).
  2. **Fixed `L170` placement in `gt_review.json`:** `541d271cd` placed `L170` under a stray top-level `"draws"` key instead of `"strata"`, causing `ArchiveOCRBench/build.py --validate` to fail with `L170: missing reviewed external human gt_origin` and blocking publication of `ae814d7d1` (Sherlock `LightOnOCR-3-4B`, 73 strata, 1520p). Moved `L170` into `"strata"` and removed `"draws"` (1 insertion, 3 deletions). Verified `test_gt_integrity.py` (`15/15 OK`) and `ArchiveOCRBench/build.py --validate` (**443** strata).
  3. **Queue & running-job audit:**
     - Live Colab queue: `1` running (`dc2573` `mc146-qari-ocr-v03-2b-r200-20261224`), `12` queued.
     - `mc146` snapshot: `99` result JSONs (`N154` 10/10, `N159` 20/20, `N161` 16/16, `N171` 13/13, `N217` 20/20 already scored; `L155` 20/40 in progress; `N234/N250/N252/N256` 0/46).
     - `ext_colab_batch.py consolidate --json`: `[]`.
     - `ext_colab_batch.py plan --json --limit 200`: `0` unqueued `rank 200` specialists.
  4. **Next step:** publish decoupled `ArchiveOCRBench/rebuild_generated.py` commit immediately after this source commit.
