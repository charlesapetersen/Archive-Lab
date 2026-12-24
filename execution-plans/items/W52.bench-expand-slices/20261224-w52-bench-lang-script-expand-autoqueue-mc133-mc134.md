# 2026-12-24: Queue autoqueue `paddle-vl16` `r100` packs `mc133` (`59aa98`) and `mc134` (`a62ecf`)

Offline pack build & queue submission, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Checked live Colab lane and `mc106` snapshot progress:**
   - Running: `9fb68f` (`mc106-qari-ocr-v03-2b-r200-20261223`, still at `163/226` total replies: `N15`/`N8`/`N49`/`N48` scored, `N52` `24/40`, `N118` `0/24`, `N120` `0/23`), `44dc04` (`n223-n224-indic-r200-20261224b`, retrying T4 allocation, attempt 5).
   - No new completed Colab result directories to score since `mc130`/`n209`/`n182`.
2. **Queued 2 `paddle-vl16` `r100` first-read packs (`ext_colab_batch.py autoqueue --apply --max-packs 2`):**
   - **`mc133-paddle-r100-auto-20261224`** (`20261224-115659944-W52.bench-lang-script-expand-59aa98`): **173p**, 218.0 MB (`228,578,712` image bytes), `T4-std` fallback `L4`, `p3 r100`. Strata: `L153` (40), `N209` (35), `N211` (13), `N212` (32), `N213` (11), `N214` (12), `N217` (20), `N208` (10). `manifest_sha256: 5f0f1fa0b1fc861bd38b52cfba799f04568f3061436a02b006fa4e88ab16014a`.
   - **`mc134-paddle-r100-auto-20261224`** (`20261224-115708122-W52.bench-lang-script-expand-a62ecf`): **160p**, 211.6 MB (`221,900,981` image bytes), `T4-std` fallback `L4`, `p3 r100`. Strata: `N218` (25), `N220` (12), `N221` (25), `N222` (30), `N223` (12), `N224` (16), `N225` (30), `N227` (10). `manifest_sha256: f1b613fb0402f8c1f8d59a3123cfea0db74df30d16ed16e86d48d60e02ddccd4`.
   - Both jump ahead of the 8 waiting `r200` specialist packs (`107845`, `b7797b`, `ba5cbb`, `326a8b`, `7da84d`, `4ca912`, `dbb53b`, `b399d7`) in the Colab lane.
   - Disk free check before staging: 80 GiB free (92% used).
3. **Post-submit dry run:**
   - 1 additional `paddle-vl16` `r100` pack is ready (`N216`, `N228`, `N229`, `N230`, `N232`, `L148`, `L150`, `L151`; **195p**, 235.5 MB, `oldest_h: 4.5`), plus `waiting` (`L154`, `L155`, `N210`, `N215`, `N219`, `N231`; 140p, `r100`) and `L149` (40p, `r300`).
   - `consolidate` dry run: no small queued Colab packs eligible.
   - Queue now holds **2 running, 10 queued** for `W52.bench-lang-script-expand`.

## Next steps

- Queue the next ready `paddle-vl16` `r100` pack (`195p`: `N216`, `N228`, `N229`, `N230`, `N232`, `L148`, `L150`, `L151`) via `ext_colab_batch.py autoqueue --apply --max-packs 1`.
- Score remaining `mc106` strata (`N52`, `N118`, `N120`) as `9fb68f` snapshots/completes.
- Collect and score `44dc04` (Indic Tamil), `mc133`/`mc134` (`paddle-vl16` `r100`), `dbb53b` (`mc109` BDRC), `7da84d` (`N145` BDRC), `4ca912` (`mc112r` Honkoku), `326a8b` (`b205d` Urdu), and queued QARI packs (`107845`, `b7797b`, `ba5cbb`, `b399d7`).
