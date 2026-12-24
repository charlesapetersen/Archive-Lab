# 2026-12-24: Consolidate queued QARI packs into `mc132` (`b399d7`)

Offline, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Consolidated 2 queued `qari-ocr-v03-2b` packs (`ext_colab_batch.py consolidate --apply`):**
   - Replaced `98a93f` (`N171`, 13p) and `683795` (`N217`, 20p; `L155`, 40p) with single staged pack **`mc132-qari-ocr-v03-2b-r200-20261224`** (73p, 130.8 MB, `T4:high-mem` fallback `L4`, `p3 r200`, `manifest_sha256: f230904b8c814e170ef7ad4582cbb632dd0fe34d3d377b03b7e86bc264dc80fd`), queued as **`20261224-115200081-W52.bench-lang-script-expand-b399d7`**.
   - Avoids one redundant Colab runtime spin-up and model load.
2. **Checked live Colab state and upkeep status:**
   - Running: `9fb68f` (`mc106-qari-ocr-v03-2b-r200-20261223`, resume at `64/127`, `163/226` total snapshotted: `N15`/`N8`/`N49`/`N48` scored, `N52` `24/40`, `N118` `0/24`, `N120` `0/23`), `44dc04` (`n223-n224-indic-r200-20261224b`, retrying T4 allocation, attempt 3).
   - Queued (8 `W52.bench-lang-script-expand` jobs): `107845`, `b7797b`, `ba5cbb`, `326a8b`, `7da84d`, `4ca912`, `dbb53b`, `b399d7`.
   - Upkeep `autoqueue` confirmed healthy (`last-upkeep.log` staged/submitted `mc131` at `08:37`), so pending `paddle-vl16` packs remain on scripted upkeep per owner 2026-12-23 rule.
   - No new benchmark results commit since last `ArchiveOCRBench` generated rebuild (`b540e620d`).
3. **Checked remaining `r200` specialist candidates (`ext_colab_batch.py plan --limit 500`):**
   - `honkoku-ocr` (`N175`, `N178`, `N196`, `N198`, `N200`) stays gated behind `4ca912` (`mc112r`).
   - `urdu-nastaliq-qwen3vl-2b` (`N222`) stays gated behind `326a8b` (`b205d`).
   - `bandit-ocr` (`N229`) stays Sherlock-lane (`ovis` group).

## Next steps

- Score remaining `mc106` strata (`N52`, `N118`, `N120`) as `9fb68f` snapshots/completes.
- Collect and score `44dc04` (Indic Tamil), `dbb53b` (`mc109` BDRC), `7da84d` (`N145` BDRC), `4ca912` (`mc112r` Honkoku), `326a8b` (`b205d` Urdu), and queued QARI packs (`107845`, `b7797b`, `ba5cbb`, `b399d7`).
