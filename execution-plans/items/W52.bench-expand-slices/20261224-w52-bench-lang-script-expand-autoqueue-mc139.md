# 2026-12-24: Queue autoqueue `paddle-vl16` `r100` pack `mc139` (`caeb29`)

Offline pack build & queue submission, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Checked live Colab lane and `mc106` snapshot progress:**
   - Running: `9fb68f` (`mc106-qari-ocr-v03-2b-r200-20261223`, `195/226` snapshotted: `N15`/`N8`/`N49`/`N48`/`N52` already scored, `N118` `16/24`, `N120` `0/23`; log at `96/127` in resume with a single `CUDACachingAllocator` allocation-failure warning before continuing snapshots), `44dc04` (`n223-n224-indic-r200-20261224b`, retrying T4 allocation, attempt 15).
   - No newly completed Colab result directories to score since `mc106` `N52` (`8dc01ecf4`).
   - `ext_colab_batch.py consolidate` dry run: no small queued Colab packs eligible.
2. **Queued the ready `paddle-vl16` `r100` first-read pack (`ext_colab_batch.py autoqueue --apply --max-packs 1`):**
   - **`mc139-paddle-r100-auto-20261224`** (`20261224-121802397-W52.bench-lang-script-expand-caeb29`): **176p**, 224.2 MB (`235,127,989` image bytes), `T4-std` fallback `L4`, `p3 r100`. Strata: `N233` (20, freshly frozen Swedish cursive), `L152` (16), `L154` (23), `L155` (40), `N210` (20), `N215` (15), `N219` (15), `N231` (27).
   - `manifest_sha256: 7d6254592124b5628dbf4b450f36e51abecebd7ca98e9be8988fd7f125f1f8d7`.
   - `candidates_sha256: fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`.
   - Pilot: `sv-isof-folke-cursive__vff00577-193177-5`, `jps-paumotuan-tregear-1895__v4-p83`, `fo-dugvan-1941__p03`.
   - Disk free check before staging: 78 GiB free.
3. **Post-submit dry run & queue check:**
   - 0 more `paddle-vl16` packs are currently ready (`waiting` holds `r300` `40p`, 40.8 MB: `L149`).
   - `lightonocr3-4b` and `ovisocr3` remain held for the Sherlock bundle; specialist candidates remain gated on queued `4ca912` (`honkoku-ocr`) and `326a8b` (`urdu-nastaliq-qwen3vl-2b`), plus `bandit-ocr` on Sherlock.
   - Queue now holds **2 running, 9 queued** for `W52.bench-lang-script-expand`.

## Next steps

- Score remaining `mc106` strata (`N118`, `N120`) as `9fb68f` snapshots/completes.
- Collect and score `44dc04` (Indic Tamil), `mc133`/`mc134`/`mc135`/`mc139` (`paddle-vl16` `r100`), `326a8b` (`b205d` Urdu), `4ca912` (`mc112r` Honkoku), and consolidated `mc136`/`mc137`/`mc138` (`5a5c85`, `330f96`, `52e046`).
