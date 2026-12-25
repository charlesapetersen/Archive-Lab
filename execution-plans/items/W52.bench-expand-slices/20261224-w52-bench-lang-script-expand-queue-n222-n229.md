# 2026-12-24 — Queue `n222-urdu-nastaliq` and `n229-bandit-ocr` specialist packs

- Staged and queued two L4-only `rank 200` specialist packs (`$0`, `p3 r200`, `--upload-results --snapshot-interval-s 600 --max-wall-s 7200`):
  - **`n222-urdu-nastaliq-r200-20261224b`** (`c1d1d0`, `peft-vlm-ocr-ext`, `L4` only — no T4 fallback per `69b32bc24`, `30p`, `87.2 MB`, `OmgItsAmmer/urdu-nastaliq-ocr-qwen3vl-2b-GGUF` on `Qwen/Qwen3-VL-2B-Instruct`, `sdpa`): `N222` (1910 *Phul* Lahore Urdu lithograph). Pilots: `N222:0`, `N222:15`, `N222:29`.
  - **`n229-bandit-ocr-r200-20261224b`** (`8c8169`, `vllm-ocr-ext`, `L4` only — `bfloat16`, `23p`, `81.7 MB`, `dhchoi/bandit-ocr`): `N229` (19th-century Joseon Hangul brush letter). Pilots: `N229:0`, `N229:11`, `N229:22`.
- Verified `ext_colab_batch.py plan` marks both `N222:urdu-nastaliq-qwen3vl-2b` and `N229:bandit-ocr` in-flight.
- Remaining `rank 200` items on `plan`:
  - `N246` (15p, Persian Qajar handwritten Shikaste-Nastaliq): intentionally excluded from the Urdu-prompted `urdu-nastaliq-qwen3vl-2b` pack.
  - `N236` (40p, `honkoku-ocr`): already completed `40/40 ok` in `mc145` (`df5eb9`, `rc=0`); teardown download timed out on warm VM `warm-t4-high-mem-99a214` (now running `dc2573`), left un-requeued.
  - `N271` (30p, `indic-ocr-09b`): `0/30 needs reconstruction` in `ext_colab_batch.py scan`.
- Live Colab queue after submission: `2 running` (`dc2573` `mc146`, `8415ec` `mc148`), `10 queued` (`2,201.02 CU` remaining, `2.17 CU/hr`, 1 active assignment).
- `ext_colab_batch.py autoqueue --json` (dry run): `waiting` holds `paddle-vl16` `r100` (`N277,L164,N273,N274,N275`, `107p`, `0.3h`) and `r300` (`L149`, `40p`, `8.5h`); not manually queued (script-owned).
- Removed nothing from `ArchiveSuiteRehearsal`; no new unscored W52 results on disk.
