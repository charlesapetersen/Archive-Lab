# 2026-12-24: Score completed `mc112r` Honkoku-OCR (`E13`, `E18`, `L103`, `N7`)

Offline, `$0` API, 0 subscription OCR calls, 0 heavy-lock use. Standing item stays open.

## Actions taken

1. **Collected completed job `4ca912`** (`mc112r-honkoku-ocr-r200-20261224b`, Google Colab `T4:high-mem` fallback from `L4`, `rc=0`, `139/139` terminal: `139 ok, 0 cap, 0 error, pilot_passed: 3`, load `30.07` s, wall `825.78` s, account delta `0.58` CU, `$0` API).
   - This **validates** the `det_input_size: 1024` / `resolve_det_input_size()` fix in `honkoku_ocr_ext_run.py` on Colab.
2. **Scored all 4 strata (139p) offline with `ext_colab_score.py`** (filtered manifest copy of `manifest-ext-v1.jsonl`, `input_manifest_sha256: c3e47f9d6b49d5a196bd3affdf2a16d0d3ddc95ce39e181836bf14f7b2053cf7`, image/truth/result SHA-256 verified; [report](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc112r-honkoku-ocr-r200-20261224b.md)):
   - **`E13` (40p, Tier 1, `utokyo-earthquake-l000455`):** 40/40, 0 cap, 0 err | strict NES **86.04%** (82.55%–88.98%) | WF1 **91.70%** (89.97%–93.10%)
   - **`E18` (40p, Tier 1, `ndl-yosano-paris-dispatches`):** 40/40, 0 cap, 0 err | strict NES **51.38%** (49.93%–52.77%) | WF1 **69.38%** (68.29%–70.49%)
   - **`L103` (36p, Tier 1, `ndl-konoe-sengo-obei-1920`):** 36/36, 0 cap, 0 err | strict NES **81.43%** (80.37%–82.39%) | WF1 **88.38%** (87.62%–89.09%)
   - **`N7` (23p, Tier 2, `jawikisource-kokkaron-1905`):** 23/23, 0 cap, 0 err | strict NES **77.34%** (73.31%–80.88%) | WF1 **87.77%** (85.73%–89.62%)
   - **Overlap caveat:** `E13` uses Minna de Honkoku collaborative transcriptions (`yuta1984/honkoku-data`); audit `E13`/`E18`/`L103`/`N7` work IDs against `yuta1984/honkoku-ocr` training data before treating scores as strictly disjoint.
3. **Validation & queue audit:**
   - `ArchiveOCRBench/build.py --validate` passed for **386** strata.
   - `ext_colab_batch.py autoqueue` dry-run: no ready packs (`40p` `r300` `L149` waiting).
   - `ext_colab_batch.py consolidate` dry-run: no small queued Colab packs eligible.
   - Remaining unscored `honkoku-ocr` strata now unblocked by `4ca912`: `N175` (10p), `N178` (10p), `N196` (35p), `N198` (13p), `N200` (30p) = **98p**.
4. **Staged and queued `mc140-honkoku-ocr-r200-20261224c` (`5f4b41`):**
   - `pack_type: honkoku-ocr-ext`, **98p** (`N175`: 10, `N178`: 10, `N196`: 35, `N198`: 13, `N200`: 30), `139,691,485` image bytes.
   - `candidates_sha256: 6f1949f52b8e8cfc850ac45bde8c6f5cf23842cc424ccaffd12273c1acca9ab6`, `manifest_sha256: 99b3d402cc4b09cf1ad7037f4fe6ed34a774e1c4737199b56e2c1f28aeae0495`.
   - Pilots: `princeton-komonjo__awazu-07`, `princeton-komonjo__tannowa-3-18`, `meiji-gakuin-ibuka-diary__1924-01-20`.
   - Submitted via `bin/colab-job submit` as `20261224-125917623-W52.bench-lang-script-expand-5f4b41` (`p3 r200`, `L4 --fallback-gpu T4:high-mem`, `--max-wall-s 7200`, `--snapshot-interval-s 600`, `--no-release`).

## Next steps

- Monitor `5f4b41` (`mc140-honkoku-ocr-r200-20261224c`, 98p) and the other running/queued W52 Colab jobs as they finish.
- Rebuild `ArchiveOCRBench` generated outputs to incorporate `mc112r` Honkoku-OCR results.
