# 2026-12-24: Rebuild ArchiveOCRBench, score N48 from mc106 QARI snapshot, and queue QARI + Indic `r200` specialists

Offline, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Rebuilt and published `ArchiveOCRBench` generated outputs** from `origin/main` (`b33e343cf`) via `python3 ArchiveOCRBench/rebuild_generated.py` (clears the lag noted after `6d68d9fec`).
2. **Scored `N48` (40p, Tier 1) from running `mc106` (`9fb68f`) QARI snapshot** using `ext_colab_score.py` (all frozen manifest rows, image/truth/result SHA-256 verified): strict NES **9.94%** (7.40%–12.69%), word F1 **0.37%** (0.13%–0.65%), non-cap NES **21.64%**, 28/40 cap, 0 err, wall `3369.88` s, load `250.4` s. `ArchiveOCRBench/build.py --validate` passed for **385** strata. (`mc106` still running: `N52` 24/40, `N118` 0/24, `N120` 0/23; `N15`, `N8`, `N49` already scored.)
3. **Staged and queued two validated `r200` specialist packs** (`bin/colab-job submit`, `p3 r200`):
   - `n217-l155-qari-r200-20261224` (`20261224-114324513-W52.bench-lang-script-expand-683795`): `qari-ocr-v03-2b` (`vllm-ocr-ext`, `max_side: 2800`), 60 pages (`N217` 20p Arabic 1915 print, `L155` 40p Old Spanish Aljamiado), `130,845,095` image bytes, `T4 --high-mem --fallback-gpu L4`. (`N195` excluded automatically by `ext_colab_batch.py build`: Qari training inventory is not cleared for the ten PGP shelfmarks.)
   - `n223-n224-indic-r200-20261224b` (`20261224-114324574-W52.bench-lang-script-expand-44dc04`): `indic-ocr-09b` (`vllm-ocr-ext`), 28 pages (`N223` 12p Tamil 1921 print, `N224` 16p Tamil 1944–1948 *Dravida Nadu*), `66,024,210` image bytes, `T4 --no-high-mem --fallback-gpu L4`.
4. **Exposure / gating checks respected:**
   - Excluded `bdrc-tibetan-ocr` from `N216`/`N218` (`BDRC/tibetan-ocr-benchmark`, per slice rule).
   - Left `honkoku-ocr` (`N196`, `N198`, `N200`) waiting for `4ca912` (`mc112r`) to validate `det_input_size: 1024`.
   - Left `urdu-nastaliq` (`N222`) waiting for `326a8b` (`b205d` on `N10`) to validate `sdpa` + `max_long_edge: 2048` on L4.
   - Did not hand-queue `PaddleOCR-VL-1.6` first reads (autoqueue territory).

## Next steps

- Score remaining `mc106` strata (`N52`, `N118`, `N120`) as `9fb68f` completes/snapshots.
- Collect and score `925dc5` (`mc109` BDRC), `7da84d` (`N145` BDRC), `4ca912` (`mc112r` Honkoku), `326a8b` (`b205d` Urdu), queued QARI packs (`107845`, `b7797b`, `98a93f`, `ba5cbb`, `683795`), and `44dc04` (Indic Tamil).
- Rebuild `ArchiveOCRBench` after publishing this commit.
