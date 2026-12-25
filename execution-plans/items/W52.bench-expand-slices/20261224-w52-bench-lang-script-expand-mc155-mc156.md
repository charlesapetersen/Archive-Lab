# 2026-12-24 — Queue `N279` Indic-OCR & `N280` QARI-OCR specialists (consolidated into `mc155`/`mc156`)

- **Staged & queued two newly frozen rank-200 specialist strata (`$0`, 0 CU):**
  - `n279-indic-r200-20261224b` (`eabb23`, 15p, 14.4 MB, `indic-ocr-09b` `altslate/indic-ocr-0.9b`, `N279` Bengali Serampore Press 1833 print) on `T4:standard` (`fallback L4`, `--no-high-mem`).
  - `n280-qari-r200-20261224b` (`79737a`, 12p, 5.4 MB, `qari-ocr-v03-2b` `NAMAA-Space/Qari-OCR-v0.3-VL-2B-Instruct`, `N280` Javanese Pegon kitab print) on `T4:high-mem` (`fallback L4`, `--high-mem`).
  - Reused pinned `candidates.json` configs from `mc154-indic-ocr-09b-r200-20261224` (`acb3502a...`) and `mc149-qari-r200-20261224c` (`1b1d0cbb...`).
- **Consolidated via `ext_colab_batch.py consolidate --apply` (2 merges, 4 jobs → 2):**
  - `mc155-qari-ocr-v03-2b-r200-20261224` (`20261224-211455609-W52.bench-lang-script-expand-a6cbf3`): **103p**, 49.1 MB, `qari-ocr-v03-2b` on `T4:high-mem` (`fallback L4`) — `N205,N264,N267,N270,N280`.
  - `mc156-indic-ocr-09b-r200-20261224` (`20261224-211458181-W52.bench-lang-script-expand-2708eb`): **107p**, 39.8 MB, `indic-ocr-09b` on `T4:standard` (`fallback L4`) — `N277,N274,N275,N276,N279`.
- **Remaining rank-200 items in `ext_colab_batch.py plan`:**
  - `N271` (30p Dogri `indic-ocr-09b`): still blocked on missing `kept/N271` mirror (already documented in `20261224-w52-bench-lang-script-expand-repair-n272-audit-n271.md`).
  - `N246` (15p Persian `Aran` manuscript `yale-ghani-ms235-giiia`): left unqueued for `urdu-nastaliq-qwen3vl-2b` (validated pack config uses an Urdu-specific prompt; `N10` `326a8b` and `N222` `c1d1d0` already queued).
- **Live Colab status snapshot:** `2199.21 CU` balance (well above 350 CU reserve); `mc146` (`dc2573`, `qari-ocr-v03-2b`) actively running on `warm-t4-high-mem-99a214` (`64/162`, mid-run snapshots saving; 70 replies on disk so far, `N154`/`N159` already scored in `c74d9767a`). `mc148` (`8415ec`) retrying L4 allocation. `551eb9` moved out of queued.
- **No ground truth or app code modified.** Standard `PaddleOCR-VL-1.6` first reads left to `autoqueue`; `OvisOCR3`/`LightOnOCR-3` left off Colab for Sherlock.
