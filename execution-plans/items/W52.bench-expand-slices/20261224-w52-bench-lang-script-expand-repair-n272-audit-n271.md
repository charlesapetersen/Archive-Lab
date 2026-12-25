# 2026-12-24 — Repair `N272` trailing-newline SHA-256 mismatch & audit `N271`/`N278`/Colab queue

- **Repaired `N272` (14p Skidegate Haida 1905 print) on both mirrors (`$0`, 0 CU):**
  - Root cause for `ext_colab_batch.py autoqueue` listing `N272` under `not_ready`: all 14 `.txt` files in `kept/N272/pages/` on both `~/Models/archive-suite/bench-corpus/extension-v1/kept/N272/pages/` and `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/N272/pages/` had one extra trailing `\n` compared to the frozen `manifest-ext-v1.jsonl` and `N272/source-pairs.jsonl` `truth_sha256` (`img_ok=14/14`, `txt_raw=0/14`, `txt_minus1=14/14`).
  - Stripped the single trailing `\n` from each of the 14 `.txt` files on both mirrors, re-verified `14/14` exact SHA-256 matches against `manifest-ext-v1.jsonl`, and confirmed `diff -qr` reports both mirrors identical. Frozen manifest left untouched.
  - Confirmed `ext_colab_batch.py autoqueue --json` (dry-run) immediately moved `N272` into `waiting` alongside newly frozen `N278` (Balinese Aksara Bali print, 15p; verified `15/15` images and `15/15` raw `.txt` SHA-256 matches on both mirrors): `paddle-vl16` `r100` (`N277,L164,N272,N273,N274,N275,N278`, **136p**, `44.3 MB`, `oldest_h: 0.4`). Left un-queued manually (script-owned per 2026-12-23 owner rule).
- **Diagnosed `N271` (30p Dogri Devanagari, `aa99d8574`) — sole remaining `not_ready` stratum:**
  - `kept/N271` does not exist on either `~/Models/archive-suite/bench-corpus/extension-v1/kept/` or `/Volumes/Archive Test/Models/archive-suite/bench-corpus/extension-v1/kept/`, even though `20261224-W52.bench-expand-acquire-1-n271-dogri.md` says 61 files were mirrored there.
  - `~/.cache/huggingface/hub/datasets--sarvamai--indic-ocr-bench/` contains only `refs/main` (no parquet shard). Blocks `N271` `paddle-vl16` `r100` and `indic-ocr-09b` `r200` until re-staged from pinned `test/test-00001-of-00002.parquet` (`41c84f9af43e18462d71cc48a0e15e3b56c8310d01d27c7980a2e5d692209f9f`) via `n271_dogri_sarvam.py`.
- **Live Colab & result-dir audit:**
  - `2 running` (`dc2573` `mc146` QARI active on warm VM `warm-t4-high-mem-99a214` with mid-run snapshots saved; `8415ec` `mc148` retrying T4 allocation), `10 queued` (`551eb9`, `e35a19`, `326a8b`, `330f96`, `5f4b41`, `cc20e8`, `95dd8f`, `a4bd0f`, `c1d1d0`, `8c8169`).
  - Zero newly completed unscored W52 packs on disk (`mc145` `df5eb9`, `rc=0`, `40/40 ok` still has no local result dir after its teardown download timed out on `warm-t4-high-mem-99a214`).
  - `ext_colab_batch.py consolidate --json` (dry-run): no ready merges (`plans: []`).
- **Recovered worktrees:** both manifests (`20261221-144252`, `20261223-152023`) have empty `staged.patch` (0 B) and are superseded by `origin/main`.
- **Scratch cleanup:** no scratch created in `ArchiveSuiteRehearsal`.
