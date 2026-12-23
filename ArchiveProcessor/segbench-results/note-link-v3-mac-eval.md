# Note-link localizer v3: Mac 0 CU non-symbol head-to-head (`1A-1` vs. frozen `v2`)

**Verdict: Recommend adopting frozen `v2` 4-bit MLX and skipping `1A-3` (`W52.note-link-vlm-v3-confirm`, saving ~19.50 CU).** `W52.note-link-vlm-v3-mac-eval` · 2026-12-19 PT · **0 Colab CU** (Mac-only, subscription-only).

## Executive summary

Following the owner's 2026-12-19 decision to drop symbol strata (`*`/`†`/`‡`/`§`) and run a 0 CU Mac non-symbol head-to-head before deciding whether to spend ~19.50 CU on confirmation seed `1A-3`:

1. **Unseen 268-strip non-symbol validation (125 works, 144 GT boxes, 133 hard negatives; 0 overlap with `v2` train/val or `1A-1` train):** Frozen `v2` 4-bit MLX wins cleanly at **`0.9930` F1** (`100.00%` precision, `98.61%` recall, **`0/133` hard-negative FPs**) vs. `1A-1` 4-bit (`0.9754` F1, `98.58%` P, `96.53%` R, `1/133` HN FP), `1A-1` 6-bit (`0.9691` F1, `3/133` HN FP), and `1A-1` 8-bit (`0.9655` F1, `3/133` HN FP).
2. **Non-symbol `b13_v3_strict` quantization parity (50 non-symbol parity strips, excluding the 10 dropped `symbols` strips):** `1A-1` **4-bit, 6-bit, and 8-bit ALL PASS** (`49/49` paired grid match, `0` newly incorrect hard negatives, `0` catastrophic displacements). Every single 4-bit B13 failure previously observed on `1A-1` (`10` HN FPs) was inside the 10 dropped `symbols` strips.
3. **Diag-7 non-symbol books (all 7 non-symbol works from diag-8, excluding `TGBQ8R69` pure symbols; 223 refs, 65 control pages, 1,609 scored-page tiles, post-`ea017f92d` Swift matcher):** Frozen `v2` 4-bit ties `1A-1` 4-bit on total exact links (`123/223`, `55.2%`) with **`0/123` wrong (`0.00%`)** and higher center recall (`210/223` vs. `208/223`), and leads by two exact links across three diagnostic backmatter books (`103/127` vs. `101/127`). Both additional links and the one wrong link for `1A-1` came from the unsplit spread book. On the one book matching the release layout, both achieved `54/54` exact links with zero wrong. `1A-1`'s only `+2` gain on diag-7 is on `U8TZZ53U` (`symbol_footnotes`, out of 1.0 scope).
4. **6+1 numbered-endnote panel (71 refs, 6 endnote books + 1 no-notes control `LA7HK33N`, post-`ea017f92d` Swift matcher):** `1A-1` 4-bit edges frozen `v2` 4-bit by `+3` exact clicks (`50/71` [`70.42%`] vs. `47/71` [`66.20%`]; duplicate-scan sensitivity `60/71` [`84.51%`] vs. `57/71` [`80.28%`], `0` sensitivity wrong, `0` duplicates, `0` control emissions). **Neither model clears the 90% exact ship bar**, but **both already achieve `95.8%–97.2%` body-marker recall** (`68/71` for `v2`, `69/71` for `1A-1`). The remaining gap to 90% exact is in the Swift backmatter/matcher layer (`ZPQRHR3N` `7/7` localized → `0/7` exact; `4FY94YXY` `1/1` localized → `0/1` exact; `6IUPGATG` `10` duplicate-scan `wrong_scan`; `K4GHSJWZ` chapter gate), not body superscript localization.
5. **Real `LocalModelWorker.py` parity + 4/6/8-bit worker peak memory (per `W52.note-link-vlm-v3-mac-eval-owner-ok`):** Unmodified `LocalModelWorker.py` (`/v1/chat/completions`, `enable_thinking=False`, `max_tokens=512`, `temperature=0.0`) matched the offline eval receipts `12/12` byte-for-byte (`0.0 pt` max delta, `max_tokens=4` cap returns `finish_reason=length`) at **`4.51 GB`** (4-bit), **`5.52 GB`** (6-bit), and **`6.53 GB`** (8-bit) lifetime peak physical footprint with **`0` swap growth**.
6. **Recommendation:** Adopt **frozen `v2` 4-bit MLX** (`2.89 GiB` disk, `4.51 GB` worker peak) and **skip `1A-3` (`W52.note-link-vlm-v3-confirm`)** to save ~19.50 CU. Both owner decisions (bit-width selection and skipping `1A-3`) are filed in the Daemon Report.

---

## 1. Non-symbol `b13_v3_strict` quantization parity & 4/6/8-bit MLX comparison

Per `W52.note-link-vlm-v3-mac-eval-owner-ok`, this table compares 4-bit, 6-bit, and 8-bit MLX across non-symbol `b13_v3_strict` parity (50 non-symbol strips from `parity.jsonl`), unseen 268-strip non-symbol validation accuracy, and real `LocalModelWorker.py` peak physical footprint (`ri_lifetime_max_phys_footprint`) on this 18 GB Apple M3 Pro:

| Model & width | Disk | Non-symbol B13 (`n=50`) | Worst / p90 disp. | Val268 non-symbol F1 (P / R) | Val268 HN FP (`n=133`) | `LocalModelWorker.py` parity (`n=12`) | Worker peak footprint | Swap delta | Headroom to 10.0 GB combined bar* |
|---|---:|---|---:|---|---:|---|---:|---:|---:|
| **Frozen `v2` 4-bit MLX** (`508460cd…`) | `2.89 GiB` | PASS (v2 B7/B13) | — | **`0.9930`** (`100.0%` / `98.61%`) | **`0/133` (`0.00%`)** | `12/12` (`0.0 pt`, cap=`length`) | **`4.514 GB` (`4.204 GiB`)** | `0.0 MB` | `~5.49 GB` |
| `1A-1` 4-bit MLX (`47e7871c…`) | `2.89 GiB` | **PASS** (`49/49`, `0` new HN, `ΔF1 +0.011`) | `0.609 / 0.466 pt` | `0.9754` (`98.58%` / `96.53%`) | `1/133` (`0.75%`) | `12/12` (`0.0 pt`, cap=`length`) | `4.511 GB` (`4.201 GiB`) | `-8.0 MB` | `~5.49 GB` |
| `1A-1` 6-bit MLX (`47e7871c…`) | `3.83 GiB` | **PASS** (`49/49`, `0` new HN, `ΔF1 0.000`) | `0.549 / 0.211 pt` | `0.9691` (`95.92%` / `97.92%`) | `3/133` (`2.26%`) | `12/12` (`0.0 pt`, cap=`length`) | `5.520 GB` (`5.141 GiB`) | `-16.0 MB` | `~4.48 GB` |
| `1A-1` 8-bit MLX (`47e7871c…`) | `4.77 GiB` | **PASS** (`49/49`, `0` new HN, `ΔF1 0.000`) | `0.465 / 0.131 pt` | `0.9655` (`95.89%` / `97.22%`) | `3/133` (`2.26%`) | `12/12` (`0.0 pt`, cap=`length`) | `6.526 GB` (`6.078 GiB`) | `-8.0 MB` | `~3.47 GB` |
| `1A-1` Torch ep3 (ref) | — | ref | `0.000 pt` | `0.9691` (`95.92%` / `97.92%`) | `3/133` (`2.26%`) | — | — | — | — |

\* *Combined concurrent `ArchiveProcessor.app + LocalModelWorker.py` peak memory has not yet been measured live because the localizer is not yet wired into `ArchiveProcessor` (`W52.proc-note-link-vlm-ship` / `W52.proc-note-link-vlm-mac-verify`) and unattended runs do not drive the host GUI. The rightmost column reports remaining headroom under the `10.0 GB` combined bar after subtracting the measured isolated `LocalModelWorker.py` lifetime peak physical footprint.*

### Val268 non-symbol per-stratum breakdown (`v2` 4-bit vs. `1A-1` 4-bit)

| Stratum | Strips | GT boxes | HN strips | Frozen `v2` 4-bit (R / P / HN FP) | `1A-1` 4-bit (R / P / HN FP) |
|---|---:|---:|---:|---|---|
| `anchor` | 220 | 97 | 130 | **`0.990 / 1.000` (`0/130`)** | `0.979 / 0.979` (`1/130`) |
| `split` | 15 | 15 | 0 | `1.000 / 1.000` | `1.000 / 1.000` |
| `multicol` | 14 | 15 | 0 | `1.000 / 1.000` | `1.000 / 1.000` |
| `footnote` | 11 | 8 | 3 | **`1.000 / 1.000` (`0/3`)** | `0.875 / 1.000` (`0/3`) |
| `worn` | 8 | 9 | 0 | **`0.889 / 1.000`** | `0.778 / 1.000` |
| **Total** | **268** | **144** | **133** | **`0.986 / 1.000` (`0/133`)** | `0.965 / 0.986` (`1/133`) |

---

## 2. 6+1 numbered-endnote head-to-head (post-`ea017f92d` Swift matcher)

Evaluated on the exact frozen 6+1 prepared PDFs, shared whole-book Apple Vision evidence, and post-`ea017f92d` Swift matcher binary (`reopen=True`, `strict_box=True`, `preserved=()`). All scored-page tiles (plus all `216` whole-book tiles on `K4GHSJWZ`) were inferred and replayed identically for both models (verified in Checkpoint 1 that scored-page VLM + Vision on unsampled pages reproduces whole-book VLM identically on `EUQ5K2X4`, `6IUPGATG`, and `ZPQRHR3N`).

| Book | Stratum | Tiles | Fixed Vision (`exact` / `wrong` / `rec`) | Frozen `v2` 4-bit (`exact` / `wrong` / `rec`) | `1A-1` 4-bit (`exact` / `wrong` / `rec`) | Diagnosis |
|---|---|---:|---|---|---|---|
| `ZPQRHR3N` | 1col-1 | 162 | `0/7` / `0/0` / `3/7` | `0/7` / `0/0` / `7/7` | `0/7` / `0/0` / `7/7` | Both models localize `7/7`; backmatter unmapped by matcher |
| `K4GHSJWZ` | 1col-2 | 216 | `0/5` / `1/1` / `1/5` | `0/5` / `0/0` / `3/5` | **`2/5`** / `0/2` / `3/5` | Both localize `3/5`; `1A-1` emits 15 whole-book links (`+2` exact) |
| `4FY94YXY` | 1col-3 | 168 | `0/1` / `0/0` / `0/1` | `0/1` / `0/0` / `1/1` | `0/1` / `0/0` / `1/1` | Both localize `1/1`; backmatter unmapped by matcher |
| `U7HX5RUZ` | 1col-4 | 134 | `1/4` / `0/1` / `1/4` | **`4/4`** / `0/4` / `4/4` | **`4/4`** / `0/4` / `4/4` | `100%` exact for both |
| `6IUPGATG` | 2up-1 | 168 | `29/49` / `8/37` / `37/49` | `38/49` / `10/48`* / `48/49` | **`39/49`** / `10/49`* / **`49/49`** | All `10` wrong are `wrong_scan=10` (duplicate scan copy at +39) |
| `EUQ5K2X4` | 2up-2 | 85 | `2/5` / `0/2` / `2/5` | **`5/5`** / `0/5` / `5/5` | **`5/5`** / `0/5` / `5/5` | `100%` exact for both |
| `LA7HK33N` | Control | 0 | `0/0` / `0/0` | `0/0` / `0/0` | `0/0` / `0/0` | `0` control emissions |
| **Pooled (frozen)** | **6+1** | **933** | **`32/71` (`45.07%`)**, `9/41` wrong, `44/71` rec | **`47/71` (`66.20%`)**, `10/57` wrong, **`68/71` (`95.77%`)** rec | **`50/71` (`70.42%`)**, `10/60` wrong, **`69/71` (`97.18%`)** rec | `0` duplicates, `0` control emissions for all arms |
| **Pooled (`6IUPGATG` alt-copy sensitivity)** | **6+1** | **933** | `40/71` (`56.34%`), `1/41` wrong | **`57/71` (`80.28%`)**, **`0/57` wrong (`0.00%`)** | **`60/71` (`84.51%`)**, **`0/60` wrong (`0.00%`)** | All `10` `6IUPGATG` `wrong_scan` clicks land on the alternate scan copy |

---

## 3. Diag-7 non-symbol head-to-head (post-`ea017f92d` Swift matcher)

Evaluated across all 7 non-symbol works from the sealed diag-8 panel (excluding `TGBQ8R69`, pure symbol stratum per owner 2026-12-19): `223` references, `65` control pages, `1,609` pre-rendered scored-page tiles, canonical `note_link_vlm_replay_v2` post-processing (`parse_vlm_markers` → `verify_and_tighten_ink_box` → `dedupe_tile_predictions` → `merge_vlm_markers_with_report`), and post-`ea017f92d` Swift replay (`preserved=()`, `reopen=True`, `strict_box=True`).

| Book | Stratum | Layout | Tiles | Vision (`exact` / `wrong`) | Frozen `v2` 4-bit (`exact` / `wrong` / `ctrl` / `lost`) | `1A-1` 4-bit (`exact` / `wrong` / `ctrl` / `lost`) |
|---|---|---|---:|---|---|---|
| `U8TZZ53U` | `symbol_footnotes` | 1col | 154 | `3/41` / `0` | `7/41` / `0` / `0` / `0` | **`9/41`** / `0` / `0` / `0` |
| `EN2ZHR25` | `symbol_footnotes` | 1col | 24 | `0/1` / `0` | `1/1` / `0` / `0` / `0` | `1/1` / `0` / `0` / `0` |
| `BQ3FE564` | `no_notes_control` | 1col | 83 | `0/0` / `0` | `0/0` / `0` / `0` / `0` | `0/0` / `0` / `0` / `0` |
| `3RWFMFUU` | `2up_numeric_footnotes` | 2up (unsplit) | 566 | `6/54` / `0` | `12/54` / `0` / `0` / `0` | `12/54` / `0` / `0` / `0` |
| `CRK75EWT` | `backmatter_endnotes` | 1col | 176 | `43/54` / `0` | **`54/54`** / `0` / `0` / `0` | **`54/54`** / `0` / `0` / `0` |
| `FA43793C` | `backmatter_endnotes` | 2up (unsplit) | 539 | `18/43` / `0` | **`33/43`** / **`0`** / `0` / `0` | `31/43` / **`1`** / `0` / `0` |
| `QFD5SPQE` | `backmatter_endnotes` | 2col | 67 | `9/30` / `0` | `16/30` / `0` / `0` / `1` | `16/30` / `0` / `0` / `1` |
| **Pooled (diag-7)** | **7 works** | — | **1,609** | **`79/223` (`35.4%`)**, `0/79` wrong, `130/223` rec | **`123/223` (`55.2%`)**, **`0/123` wrong (`0.00%`)**, **`210/223`** rec, `0` dup, `0` ctrl FP, `1` lost | `123/223` (`55.2%`), **`1/124` wrong (`0.81%`)**, `208/223` rec, `0` dup, `0` ctrl FP, `1` lost |
| **Diagnostic backmatter endnotes (mixed layouts)** | **3 works** | — | **782** | `70/127` (`55.1%`), `0` wrong | **`103/127` (`81.1%`)**, **`0` wrong (`0.00%`)** | `101/127` (`79.5%`), **`1` wrong** |

---

## 4. Collision, distractor, and unit test verification

- **Swift `ProcessorCoreTests` (`PrintedNoteLink`):** `swift test --package-path ArchiveProcessor/ProcessorCore --filter PrintedNoteLink` — **19/19 tests passed, 0 failures** (`PrintedNoteLinkBackmatterTests` 5/5 + `PrintedNoteLinkDefinitionTests` 14/14, covering chapter-restart collisions, bare-duplicate veto, 2-up spread splitting, label-less footnotes, mid-page openers, and unlinked target bounding).
- **Python `test_note_link_*.py` (12 modules):** **168 passed** under `uv` + **51 passed** under `torch-env` (0 failures).

---

## Measurement card

- **Truth.** Val268 uses the frozen 1A-1 non-symbol validation strips (verified 0 work overlap with `v2_train` [66 works], `v2_val` [8 works], and `1A-1` train). Non-symbol B13 uses the 50 non-symbol strips from frozen `parity.jsonl` (a subset of `val268`, Pass 24 Finding 16) against `1A-1` Torch ep3 receipts. 6+1 uses the frozen blind Claude Sonnet 5.5 reference (`3fb3abc3…`; **Pass 25/26 caveat:** post-`ea017f92d` 6+1 is diagnostic-only after in-sample tuning and `6IUPGATG` duplicate-scan splitting). Diag-7 uses the 7 non-symbol frozen references from `sealed_fresh_panel_refs.json` (`DISJOINT_OK`, excluding pure-symbol `TGBQ8R69`).
- **Selection.** All strips, books, and tile plans were frozen before this head-to-head. Both models saw the exact same strip images, whole-book Apple Vision evidence, and post-`ea017f92d` Swift replay binary. **Pass 26 caveats (2026-12-21):** (a) `LA7HK33N` control ran `0` VLM tiles (`selected_tiles: 0`, so neither VLM was invoked on it); (b) `BQ3FE564` (`1col`, 1,374 pp.) ran only `83` tiles across 20 pages and emitted `2` whole-book links across all arms; (c) `FA43793C` (`2up`, 250 pp.) and `3RWFMFUU` (`2up`, 252 pp.) ran as unsplit 2-up spreads (Table 3 layout labels corrected in Pass 26), and `FA43793C` accounts for the entire `103/127` vs `101/127` diag-7 backmatter difference.
- **Comparison.** Identical `mlx-vlm` runtime, prompt, `enable_thinking=False`, `max_tokens=512`, greedy decoding (`temperature=0.0`), canonical `note_link_vlm_replay_v2` ink verification and deduplication, and `exact.replay(..., preserved=(), strict_box=True, reopen=True)`. Offline eval pinned processor bounds (`3,136–500,192 px`, patch 16) in `note_link_vlm_mlx_eval.py:2143–2148`; **Pass 26 caveat:** frozen `v2`'s archived `processor_config.json` still differs from `preprocessor_config.json` (`3,136–500,192`) and `LocalModelWorker.py:63–71` relies on the snapshot config — synchronize `v2`'s `processor_config.json` (or pin in `LocalModelWorker.py`) before shipping (`W52.proc-note-link-vlm-mac-verify` / `W52.proc-note-link-vlm-ship`).
- **Noise.** Deterministic greedy decoding (`temperature=0.0`); single seed per model (`v2` seed 42 vs. `1A-1` seed 42). On 6+1 (`n=71`), the `+3` exact difference comes from `K4GHSJWZ` (`+2` via chapter gate activation on identical `3/5` scored-page recall) and `6IUPGATG` (`+1`). On diag-7 (`n=223`), the `backmatter_endnotes` difference (`103/127, 0 wrong` vs. `101/127, 1 wrong`) is on `FA43793C`.
- **Scope.** Covers non-symbol body superscript localization on archival printed books (`0 CU` Mac evaluation). Does not include symbol strata (dropped 2026-12-19) or live concurrent `ArchiveProcessor.app + LocalModelWorker.py` RAM (deferred to `W52.proc-note-link-vlm-mac-verify` / `W52.proc-note-link-vlm-ship`).

## 6. Archived receipts

- Local: `~/Models/archive-suite/note-link-v3-1a1-localizer-4b/receipts/mac-eval/` (`v2-4bit-val268-nonsym.json`, `v2-4bit-val268-nonsym_summary.json`, `worker_parity_and_ram.json`, `6plus1_head2head_summary.json`, `diag7_head2head_summary.json`).
- Archive Test mirror (SHA-256 verified): `/Volumes/Archive Test/ArchiveSuite-W52-mlx/note-link-v3-1a1-e214de59734c/archive-receipts/mac-eval/`.
- Rebuildable scratch in `~/Library/Caches/ArchiveSuiteRehearsal/W52.note-link-vlm-v3-mac-eval/` deleted before commit (per `W40.cache-budget`).
