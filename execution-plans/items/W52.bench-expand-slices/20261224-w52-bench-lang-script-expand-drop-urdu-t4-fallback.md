# 2026-12-24: Drop unsafe T4 fallback for `urdu-nastaliq-qwen3vl-2b` & audit Colab queue

Offline, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Audited all 2 running + 9 queued W52 Colab packs** (`colab-job status`, `pack-type.json` / `candidates.json` adapter match):
   - All 9 queued packs match their expected `pack-type.json` and adapter (`b205d` `peft-vlm-ocr-ext`/`peft-vlm`, `mc112r` `honkoku-ocr-ext`/`honkoku`, `mc133`/`mc134`/`mc135`/`mc139`/`mc136`/`mc138` `vllm-ocr-ext`/`vllm`, `mc137` `peft-vlm-ocr-ext`/`transformers`).
   - Verified `mc139` (`caeb29`, 176p `paddle-vl16` `r100`, including newly frozen `N233`) is queued cleanly; `autoqueue` dry-run shows only `L149` (40p `r300` waiting on age/size); `consolidate` dry-run shows no further eligible packs.
   - Checked `mc106` (`9fb68f`) snapshot: still 195/226 replies saved (`N118` 16/24, `N120` 0/23); `44dc04` (`n223-n224-indic` Tamil) retrying T4 allocation (attempt 17).
   - Verified `b205c-urdu-n10-20261223` failed `PILOT_FAILED` on T4 15.6 GiB VRAM OOM, confirming `326a8b` (`b205d` on `L4`, no fallback) is the right replacement.
   - Confirmed `ArchiveOCRBench/build.py --validate` passes for **386** strata.
2. **Removed `'urdu-nastaliq-qwen3vl-2b': 'T4:high-mem'` from `SPECIALIST_FALLBACK_GPU` in `ext_colab_batch.py`:**
   - `--high-mem` only adds CPU RAM, not VRAM, so `T4:high-mem` still has 15.6 GiB VRAM and risks repeating the `b205c` OOM on future `urdu-nastaliq-qwen3vl-2b` runs (e.g., `N222`).
   - Updated `test_ext_colab_batch_plan.py` (`test_specialist_fallback_gpu_and_group_planned_batches`) to assert `fallback_gpu` is `None` for `N10`.
   - Verified: `python3 -m unittest discover -s ArchiveProcessor/scripts/segbench/corpus -p "test_ext_colab*.py" -v` — **22/22 passed**.
3. **Confirmed `N216`/`N218` BDRC exposure exclusion** works automatically via `_is_specialist_excluded(spec_reader, meta['contamination'])` in `ext_colab_batch.py`.

## Next steps

- Watch `9fb68f` (`mc106` QARI) for the remaining `N118`/`N120` pages (or OOM/exit) and score newly snapshotted strata.
- Follow `44dc04` (Indic Tamil) and the 9 queued packs (`59aa98`, `a62ecf`, `5ab715`, `caeb29`, `326a8b`, `4ca912`, `5a5c85`, `330f96`, `52e046`).
