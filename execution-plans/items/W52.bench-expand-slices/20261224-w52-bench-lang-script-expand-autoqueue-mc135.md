# 2026-12-24: Queue autoqueue `paddle-vl16` `r100` pack `mc135` (`5ab715`)

Offline pack build & queue submission, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Checked live Colab lane and `mc106` snapshot progress:**
   - Running: `9fb68f` (`mc106-qari-ocr-v03-2b-r200-20261223`, still at `163/226` total replies: `N15`/`N8`/`N49`/`N48` scored, `N52` `24/40`, `N118` `0/24`, `N120` `0/23`), `44dc04` (`n223-n224-indic-r200-20261224b`, retrying T4 allocation, attempt 7).
   - No new completed Colab result directories to score since `mc130`/`n209`/`n182`.
   - `ext_colab_batch.py consolidate` dry run: no small queued Colab packs eligible.
2. **Queued the remaining ready `paddle-vl16` `r100` first-read pack (`ext_colab_batch.py autoqueue --apply --max-packs 1`):**
   - **`mc135-paddle-r100-auto-20261224`** (`20261224-120002917-W52.bench-lang-script-expand-5ab715`): **195p**, 235.5 MB (`246,952,164` image bytes), `T4-std` fallback `L4`, `p3 r100`. Strata: `N216` (40), `N228` (31), `N229` (23), `N230` (28), `N232` (30), `L148` (12), `L150` (18), `L151` (13). `manifest_sha256: cd6a0db77049d33f6e1aa434b97055587462bca5012f38f7642abc5c2ae9b7a3`.
   - `candidates_sha256: fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`.
   - Pilot: `bdrc-tibetan-ocr-benchmark-uchen-bp__bdrc-tibbench-0210`, `ko-yeogeo-yuhae__v1-p020`, `ko-aks-eongan__b0001-20`.
   - Disk free check before staging: 79 GiB free (92% used).
3. **Post-submit dry run & `ext_colab_batch.py plan` check:**
   - 0 more `paddle-vl16` packs are currently ready: `waiting` holds `r100` `156p`, 215.8 MB (`L152`, `L154`, `L155`, `N210`, `N215`, `N219`, `N231`) and `r300` `40p`, 40.8 MB (`L149`).
   - All specialist candidates remain properly gated (`honkoku-ocr` on `4ca912`, `urdu-nastaliq-qwen3vl-2b` on `326a8b`, `bandit-ocr` on Sherlock, `lightonocr3-4b`/`ovisocr3` on Sherlock).
   - Queue now holds **2 running, 11 queued** for `W52.bench-lang-script-expand`.

## Next steps

- Score remaining `mc106` strata (`N52`, `N118`, `N120`) as `9fb68f` snapshots/completes.
- Collect and score `44dc04` (Indic Tamil), `mc133`/`mc134`/`mc135` (`paddle-vl16` `r100`), `dbb53b` (`mc109` BDRC), `7da84d` (`N145` BDRC), `4ca912` (`mc112r` Honkoku), `326a8b` (`b205d` Urdu), and queued QARI packs (`107845`, `b7797b`, `ba5cbb`, `b399d7`).
- Once macOS permissions for background upkeep are resolved or more pages freeze (`L152`, `L154`, `L155`, `N210`, `N215`, `N219`, `N231`), check `ext_colab_batch.py autoqueue`.
