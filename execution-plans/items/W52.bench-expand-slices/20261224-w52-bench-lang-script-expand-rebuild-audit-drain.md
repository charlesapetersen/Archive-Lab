# 2026-12-24 — `ArchiveOCRBench` rebuild (`10c9fe5a1`), Dec 23–24 `rc=1` / QARI audit, and clean drain handoff

- **Item:** `W52.bench-lang-script-expand`
- **Real spend:** `$0`
- **Drain:** `/Users/cp1/.local/state/archive-autonomous/drain-request.json` appeared at `2026-12-24 12:26:22` (`reason: a doc-fix is pending`), so this session finished its current step and exited cleanly instead of waiting for `mc106` (`9fb68f`).

## What landed

1. **Published `ArchiveOCRBench` generated outputs (`10c9fe5a1`):** ran `python3 ArchiveOCRBench/rebuild_generated.py` from `fed8dd236` (27 commits after `b540e620d`, incorporating `8dc01ecf4` `mc106 N52` QARI score and `91f39b7fd` `N233` Swedish cursive freeze). `build.py --validate` passed for **386** strata.
2. **Audited Dec 23–24 `colab/done/` `rc=1` entries & QARI coverage:**
   - Already scored: `N132` (`ext-n132-qari-r200-20261223b.json`), `N122/N124/N127/N128/N139` (`ext-mc118-qari-ocr-v03-2b-r200-20261223.json`), `N146` (`ext-n146-qari-r200-20261223.json`), `mc106` `N15/N8/N49/N48/N52`.
   - Queued: `N151/N154/N159/N161/N171/N217/L155` in `mc138` (`52e046`).
   - Explicit pilot holds: `N153`, `N163`, `N45`.
   - `ext_colab_batch.py autoqueue` dry-run: only `L149` (40p `r300` `paddle-vl16`) waiting.
   - `ext_colab_batch.py consolidate` dry-run: none eligible.
   - `ext_colab_batch.py plan`: only `L149` (waiting), `honkoku-ocr` (gated on `4ca912`), `urdu-nastaliq-qwen3vl-2b` (`N222`, gated on `326a8b`), `bandit-ocr` (`N229`, Sherlock-lane), and `r300` `ovisocr3`/`lightonocr3-4b` (Sherlock bundle).

## Next session handoff

- **`mc106` (`9fb68f`, `qari-ocr-v03-2b`, T4:high-mem):** started `09:34:05` with `--max-wall-s 10800` (wall limit ~`12:34:05` PST). At `12:28` PST it remains at `195/226` snapshotted (`N118` `16/24`, `N120` `0/23`), with a `CUDACachingAllocator` OOM warning at `20:11:11Z` (`12:11:11` PST) during the final 31-page chunk. Check its completion/exit first: score `N118`/`N120` if saved, or resume the remaining 31 pages.
- **`44dc04` (`n223-n224-indic-r200-20261224b`, 28p):** still running/retrying T4 allocation (attempt 21 at `12:28` PST, `fb:L4`).
- **Queued:** 9 W52 jobs (`59aa98`, `a62ecf`, `5ab715`, `caeb29` autoqueue `r100`; `326a8b`, `4ca912`, `5a5c85`, `330f96`, `52e046` `r200`).
