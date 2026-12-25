# 2026-12-24: Queue `n274-n275-n277-indic-r200-20261224` specialist pack & check live Colab queue

Staged and queued (`$0`, standing item stays open).

- **Queued `n274-n275-n277-indic-r200-20261224`** (`a4bd0f`, `p3 r200`, `T4-std` fallback `L4`, `max-wall-s=3600`, `snapshot-interval-s=600`, `--no-release`, `--upload-results`):
  - Model: `altslate/indic-ocr-0.9b` (`a163620cbcf9e97a8cbc07f84e4b8ee50c82b401`, Apache-2.0; reused `n237-n251-indic-r200-20261224/candidates.json`, `candidates_sha256: acb3502ade40ae8f1ae1580f66c64b8cbaa925e717d2760caf27b6590dbf8336`).
  - Strata (**73 pages**, 22.5 MB, `manifest_sha256: 8191bdacdacaa188554867ba3065bedb039b27ef139eb6fd2a0250446c2cab70`):
    - `N277` (13p, Tier 1.a Bengali handwritten manuscript — domain-transfer probe; newly frozen in `a0fe14893`).
    - `N274` (30p, Tier 3 Bodo Devanagari scanned books, `sarvamai/indic-ocr-bench`).
    - `N275` (30p, Tier 3 Maithili Devanagari scanned books, `sarvamai/indic-ocr-bench`).
  - Pilots: `bmsf005__f021` (`N277:0`), `sarvam-indic-ocr-bench-brx__brx_211` (`N274:0`), `sarvam-indic-ocr-bench-mai__mai_248` (`N275:0`).
  - Verified `ext_colab_batch.py plan` marks all three pairs in-flight.
- **Unready/skipped checks:** `N271` (30p Dogri Devanagari) and `N272` (14p Haida) show `needs reconstruction` (`0/30`, `0/14`) in `ext_colab_batch.py scan`. `autoqueue` and `consolidate` dry-runs show no ready packs (`L164,N273,N274,N275` at 94p `r100` and `L149` at 40p `r300` waiting for batch size/age).
- **Live Colab state (2,201.20 CU, 2.17/hr, 1 active assignment):** 2 running (`dc2573` `mc146` QARI active with mid-run snapshot saved; `8415ec` `mc148` retrying T4 allocation), 8 queued (including `326a8b` Urdu L4 backed off to queued, `551eb9`, `e35a19`, `330f96`, `5f4b41`, `cc20e8`, `95dd8f`, and new `a4bd0f`). No new finished unscored W52 packs (`ArchiveOCRBench` already rebuilt in `703c391b3` from `2a6ac8c89`, covering `ee5b75e7b`).
- **Recovered worktree manifests:** `2cede79ef` (`peft_vlm_ocr_ext_run.py` already landed) and `22ec031b3` (already an ancestor of `origin/main`).
