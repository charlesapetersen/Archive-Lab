# 2026-12-25 — Fix misplaced `--fallback-gpu` on `mc140` (`5f4b41` → `70364a`) & queued-pack audit

## Cost
`$0` (Colab balance `2189.37 CU`, `0` active).

## What changed
- **Diagnosed latent startup crash in queued Colab job `20261224-125917623-W52.bench-lang-script-expand-5f4b41`** (`mc140-honkoku-ocr-r200-20261224c`, 98p `honkoku-ocr` on `N175,N178,N196,N198,N200`):
  - `--fallback-gpu T4:high-mem` had been passed **after** `--` (inside `colab_cli_run.py`'s `argv`) instead of **before** `--` (as a `colab-job` flag).
  - `colab_cli_run.py run` has no `--fallback-gpu` option, so `5f4b41` would have failed immediately with exit 2 on dispatch and was not registered for `T4:high-mem` fallback when `L4` was unavailable.
- **Atomically replaced `5f4b41` via `colab-job replace`** → `20261225-030822773-W52.bench-lang-script-expand-70364a` (`p3 r200`, `L4`, `fallback_gpu: T4:high-mem`, `--snapshot-interval-s 600 --max-wall-s 7200 --no-release --tag W52.bench-lang-script-expand`). Confirmed `5f4b41` is marked `rc=consolidated` and `70364a` is cleanly queued.

## Audits performed
- **All 7 queued Colab jobs audited (`status --json` + `~/Library/Application Support/Archive Suite/ArchiveSuite-Colab/packs/`):**
  - `326a8b` `b205d-urdu-n10-r200-20261224b` (`peft-vlm-ocr-ext`, `fb=None`, exists)
  - `330f96` `mc137-bdrc-tibetan-ocr-r200-20261224` (`peft-vlm-ocr-ext`, `fb=None`, exists)
  - `c1d1d0` `n222-urdu-nastaliq-r200-20261224b` (`peft-vlm-ocr-ext`, `fb=None`, exists)
  - `a7b2c2` `n290-qari-r200-20261225e` (`vllm-ocr-ext`, `fb=L4`, exists)
  - `14fcdd` `n298-qari-r200-20261225c` (`vllm-ocr-ext`, `fb=L4`, exists)
  - `c84b97` `n297-indic-r200-20261225c` (`vllm-ocr-ext`, `fb=L4`, exists)
  - `70364a` `mc140-honkoku-ocr-r200-20261224c` (`honkoku-ocr-ext`, `fb=T4:high-mem`, exists)
  - No other queued job carries misplaced `colab-job` flags (`--fallback-gpu`, `--priority`, `--rank`, `--replaces`) inside `colab_cli_run.py`'s `argv`.
- **Checks:** `ArchiveOCRBench/build.py --check` (`up to date`), `build_strata_index_meta.py --check` (`rc=0`), `ext_colab_batch.py consolidate` (no eligible merges), `ext_colab_batch.py autoqueue` dry-run (2 ready `r100` `paddle-vl16` packs: `87p` and `116p`, left for `upkeep.sh`).
- **`extension-v1/kept/` mirror parity:** `local=446`, `vol=355`, `missing_on_vol=92` (`5.03 GB` historical older strata, not copied here), `missing_on_loc=1` (`L84` Auchinleck Manuscript is present on `/Volumes/Archive Test` with 42 pages + `source-pairs.jsonl`, absent locally).

## Remaining
- Standing item stays `[ ]`.
- Next sessions: collect/score `70364a` (`mc140`), `a7b2c2` (`N290`), `14fcdd` (`N298`), `c84b97` (`N297`), `326a8b` (`N10`), `330f96` (`mc137`), `c1d1d0` (`N222`) as they finish.
