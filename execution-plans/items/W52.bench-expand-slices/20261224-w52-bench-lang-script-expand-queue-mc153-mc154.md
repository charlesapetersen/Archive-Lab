# 2026-12-24: Queue `mc153` (`paddle-vl16` `r100`, 155p) & consolidate `mc154` (`indic-ocr-09b` `r200`, 92p)

Staged, submitted, and consolidated (`$0`, standing item stays open).

- **Verified mirrors (155/155 pages):** SHA-256 of image and truth files confirmed on both `~/Models/archive-suite/bench-corpus/extension-v1/kept/` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/` for `N276` (19/19), `N277` (13/13), `L164` (16/16), `N272` (14/14), `N273` (18/18), `N274` (30/30), `N275` (30/30), and `N278` (15/15). `N271` remains missing on both mirrors.
- **Queued `mc153-paddle-r100-auto-20261224`** (`1ceb90`, `p3 r100`, `T4-std` fallback `L4`, `155p`, `48.9 MB`, `paddle-vl16`): `N276`, `N277`, `L164`, `N272`, `N273`, `N274`, `N275`, `N278` via `ext_colab_batch.py autoqueue --apply --max-packs 1`.
  - `manifest_sha256`: `c139b1dcd2c069572ccc044106cd239c22dfe2842eed1ab340143c7530106448`
  - `candidates_sha256`: `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`
  - Pilots: `bn-wikisource-bikrampur-1915__p025`, `bmsf005__f011`, `jps-pikiram-uvea-outliers__v24-p95`.
- **Staged & consolidated `mc154-indic-ocr-09b-r200-20261224`** (`987314`, `p3 r200`, `T4-std` fallback `L4`, `92p`, `26.1 MB`, `altslate/indic-ocr-0.9b`):
  - Built and submitted `n276-indic-r200-20261224` (`a8d479`, 19p newly frozen Tier 1.a 1915 Bengali periodical *Bikrampur*, reusing `n274-n275-n277-indic-r200-20261224/candidates.json`), then ran `ext_colab_batch.py consolidate --apply` to merge `a4bd0f` (73p: `N277`, `N274`, `N275`) + `a8d479` (19p: `N276`) into `mc154-indic-ocr-09b-r200-20261224`. Both superseded jobs marked `rc=consolidated`.
  - `manifest_sha256`: `0435c2f3e333e2f9b4908e270e4536cc009440aa58035fb3a850355a8fdf1a24`
  - `candidates_sha256`: `acb3502ade40ae8f1ae1580f66c64b8cbaa925e717d2760caf27b6590dbf8336`
  - Pilots: `bmsf005__f011`, `sarvam-indic-ocr-bench-brx__brx_210`, `sarvam-indic-ocr-bench-mai__mai_222`.
- **Queue/plan check:** `autoqueue` dry-run shows 0 ready packs (`L149` 40p `r300` waiting; `N271` `not_ready`). `plan` has no unqueued ready `r100`/`r200` packs except `N246` (Persian left off Urdu prompt), `N236` (`mc145` teardown download pending on warm VM now running `dc2573`), and `N271`. Live Colab queue: `2 running` (`dc2573` `mc146` QARI passed pilot 3/3 and running inference; `8415ec` `mc148` retrying T4 allocation), `11 queued`.
