# 2026-12-24: Consolidate queued QARI & BDRC packs into `mc136`/`mc137`/`mc138`

Offline, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Fixed `plan_consolidations` in `ext_colab_batch.py`** to ignore stale `--upload-results` flags when comparing/emitting `extra_flags`:
   - `plan_consolidations` already rejects any pack with `_has_local_results(...) == True`, and `colab_cli_run.py`'s `upload_results_to_session` is a no-op when no local results directory exists.
   - Previously, a stale `--upload-results` flag on one pack prevented merging it with an otherwise identical queued pack (`7da84d` + `dbb53b`, `b7797b` + `ba5cbb`).
   - Updated `test_ext_colab_batch_plan.py` to test mixed `upload_results=True`/`False` packs and assert `('--upload-results', None)` is stripped from the consolidated pack's `extra_flags`.
   - Verified: `python3 -m unittest test_ext_colab_batch_plan.py test_ext_colab_autoqueue.py` — **22/22 passed**.
2. **Added `--fallback-gpu L4` to `107845`** (`n151-n154-n159-n161-qari-r200-20261224b`, 59p `T4:high-mem`) to match the other queued QARI packs.
3. **Ran `ext_colab_batch.py consolidate --apply` (twice), reducing the W52 Colab queue from 11 queued jobs to 8** (3 fewer GPU allocations, model loads, and pip installs):
   - **`mc136-qari-ocr-v03-2b-r200-20261224`** (`5a5c85`, 134p, 128.7 MB, `L142,N176,N193,N199,N201,N205,N206`, `T4:high-mem` fb `L4`, `p3 r200`) — replaces `b7797b` + `ba5cbb`.
   - **`mc137-bdrc-tibetan-ocr-r200-20261224`** (`330f96`, 59p, 182.6 MB, `N145,N103,N123`, `L4`, `p3 r200`) — replaces `7da84d` + `dbb53b`.
   - **`mc138-qari-ocr-v03-2b-r200-20261224`** (`52e046`, 132p, 449.0 MB, `N151,N154,N159,N161,N171,N217,L155`, `T4:high-mem` fb `L4`, `p3 r200`) — replaces `107845` + `b399d7` (`mc132`).
4. **Checked running Colab jobs:**
   - `9fb68f` (`mc106` QARI resume): still at `96/127` (`195/226` snapshotted; logged a `CUDACachingAllocator` OOM warning at 20:11:11 UTC).
   - `44dc04` (`n223-n224-indic` Tamil): retrying T4 allocation (attempt 13).
   - Upkeep `autoqueue` dry-run confirms no pack ready yet (`r100` `156p` waiting, `r300` `40p` waiting).

## Next steps

- Watch `9fb68f` (`mc106` QARI) for the remaining `N118`/`N120` pages (or OOM/exit) and score any newly snapshotted strata.
- Follow `44dc04` (Indic Tamil) and the 8 queued packs (`59aa98`, `a62ecf`, `5ab715`, `326a8b`, `4ca912`, `5a5c85`, `330f96`, `52e046`).
