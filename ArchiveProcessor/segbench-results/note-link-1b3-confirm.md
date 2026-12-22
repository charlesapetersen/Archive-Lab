# Priority 1B-3 — Standalone 4B Note-Definition Reader Confirmation Seed (`note_def_first_line_v1`, seed 137) — **CONFIRMED**

**Item:** `W52.note-link-def-reader-1b2-1b3` (2026-12-21)  
**Pack:** `w52-1b-3-definition-seed-137` (`input_id: 83ec7e3eacd5164d13c704c5aba8c071970c43e0a5aaff45061843d9655a58ed`, `mode: standalone`, `seed: 137`)  
**Base model:** `Qwen/Qwen3-VL-4B-Instruct` @ `ebb281ec70b05090aa6165b016eac8ec08e71b17` (`llm_only`, `r=16`, `α=32`, 2 epochs / **500/500 optimizer steps**, `grad_accum=8`, `lr=1e-4`, `min_pixels=3136`, `max_pixels=500192`, `patch_size=16`, `enable_thinking=False`)

## Decision & Summary

**CONFIRMED (seed 137 replicates and slightly improves upon seed 42 `1B-1` under owner Option A `9c7596ac7`).**

Because **1B-2 dual-prompt consolidation** (`w52-1b-2-dual-seed-42`) was **NOT PROMOTED** (see [`note-link-1b2-non-promoted.md`](note-link-1b2-non-promoted.md) — degraded Task A center-F1 and HN FPs on both bitwidths and failed identical-crop controls), **1B-3 ran on standalone Task B (`note_def_first_line_v1`, `seed=137`)**. Standalone Task A stays frozen on `v2` / `1A-1`; standalone Task B (`1B-1` / `1B-3`) is archived separately.

- **`1B-3` Colab spend:** **`5.03 CU`** ceiling estimate (`3.52` slice 5 + `1.51` slice 6; slices 1–4 `0.00 CU` on preflight fix / L4 allocation refusal) of the `11.00 CU` stage cap.
- **Total 1B tier booked:** **`21.78 / 45.00 CU`** (`9.66` 1B-1 + `7.09` 1B-2 + `5.03` 1B-3; `23.22 CU` under cap).

## Training & Colab Spend Summary (`slices-1b3.jsonl`)

- **Slices 1–4** (`w52-1b3-s1..s4`, `0.00 CU` booked): slice 1 caught `freeze.json` hash mismatch on `colab-pack.json` after cloning `seed: 137` (`13.7s`, fixed at checkpoint 9); slices 2–4 hit repeated `Allocation refused (precondition failed)` while another assignment held GPU capacity (`0.00 CU` own estimate).
- **Slice 5** (`w52-1b3-s5`, L4, `SLICE_OK`, `1` foreign assignment): trained and paused cleanly (`PAUSED_SLICE`, `billed_wall_s=4224.0`, `wall_s=5218.0`, `own_cu_ceiling_estimate=3.52 CU`, `session_gone=true`).
- **Slice 6** (`w52-1b3-s6`, L4, `SLICE_OK`, `0` foreign assignments): resumed from `resume.pt`, completed **500/500 optimizer steps**, exported `adapter/`, `processor/`, `definition-reader.json`, `training-metrics.json`, and scored **all 250/250 validation rows in Torch** (`billed_wall_s=1806.3`, `wall_s=1831.3`, `own_cu_ceiling_estimate=1.51 CU`, exact account delta `1.26 CU`, `balance_after_cu=2351.51`, `session_gone=true`).
- **Final training loss:** `0.2695` (`task_loss: 0.26952033443983`).

## Local MLX Conversion (0 Colab CU)

Converted directly from `/Volumes/Archive Test/ArchiveSuite-W52-hf` (`ebb281ec...`) + `~/Models/archive-suite/w52-1b-3-definition-seed-137/adapter` using `note_link_vlm_mlx_eval.py merge-convert --direct-mlx-merge --bits 4 8 --min-pixels 3136 --max-pixels 500192` on CPU (`mx.set_default_device(mx.cpu)`):

- `mlx-4bit`: **`2.8946 GiB`** (`3,108,083,308` bytes), `252` LoRA tensors merged, `5.577` bits/weight, `367.38s`.
- `mlx-8bit`: **`4.7676 GiB`** (`5,119,219,824` bytes), `252` LoRA tensors merged, `9.202` bits/weight, `487.63s`.
- Output directory: `/Volumes/Archive Test/ArchiveSuite-W52-mlx/note-def-1b3-83ec7e3eacd5/`.

## Full 250-Crop Validation Results (`val.jsonl`, 0 Colab CU)

Evaluated locally with `eval_1b1_mlx.py` (`temp=0.0`, `max_tokens=512`, `enable_thinking=False`) against `packs/w52-1b-3-definition-seed-137/` with full 250-row `--torch-preds` parity comparison.

| Metric | Option A Bar | `1B-1` (s42) `mlx-4bit` | `1B-1` (s42) `mlx-8bit` | `1B-3` (s137) `torch` | `1B-3` (s137) `mlx-4bit` (`927.1s`) | `1B-3` (s137) `mlx-8bit` (`1052.5s`) |
|---|---:|---:|---:|---:|---:|---:|
| **Recall (`IoU >= 0.3`, Option A)** | `>= 93.0%` | `549/575` (`95.48%`) | `550/575` (`95.65%`) | `553/575` (`96.17%`) | `547/575` (**`95.13%`**) | **`556/575` (`96.70%`)** |
| **Recall (`vIoU >= 0.5`, Option A)** | `>= 93.0%` | `543/575` (`94.43%`) | `535/575` (`93.04%`) | `543/575` (`94.43%`) | `532/575` (`92.52%`) | **`546/575` (`94.96%`)** |
| Recall (`IoU >= 0.5`, strict) | — | `482/575` (`83.83%`) | `477/575` (`82.96%`) | `478/575` (`83.13%`) | `457/575` (`79.48%`) | **`479/575` (`83.30%`)** |
| Recall (`IoU >= 0.2`, diagnostic) | — | `562/575` (`97.74%`) | `565/575` (`98.26%`) | `567/575` (`98.61%`) | `559/575` (`97.22%`) | **`569/575` (`98.96%`)** |
| Label-only recall (diagnostic) | — | `567/575` (`98.61%`) | `569/575` (`98.96%`) | **`572/575` (`99.48%`)** | `568/575` (`98.78%`) | **`572/575` (`99.48%`)** |
| Wrong relabels (raw / adjudicated)* | `<= 1.0%` | `1/582` (`0.17%`) / `0` | `1/592` (`0.17%`) / `0` | `1/593` (`0.17%`) / `0` | `1/587` (`0.17%`) / `0` | **`1/591` (`0.17%`) / `0`** |
| Hard-negative FPs** | accepted | `1/80` (`1.25%`) | `1/80` (`1.25%`) | `1/80` (`1.25%`) | `1/80` (`1.25%`) | `1/80` (`1.25%`) |
| Invalid outputs | — | `1/250` (`malformed`) | `1/250` (`line_ink`) | **`0/250`** | `1/250` (`line_ink`) | **`0/250`** |

\* Sole wrong relabel across Torch, `mlx-4bit`, and `mlx-8bit` is the **exact same confirmed teacher typo** `b726e96a4210` (`exp: "95"` vs printed `45.`). **Adjudicated wrong relabels: `0.000%` across all three runs.**  
\*\* Sole hard-negative FP across Torch, `mlx-4bit`, and `mlx-8bit` is the **exact same accepted frontmatter book-series list** `8cbd7d5e22a9` (`13.–16.`).  
Invalid output (`mlx-4bit` only): exact same `685123c26d83` (`line_ink`, predicted `33, 34, 35, 36` accurately). **`mlx-8bit` and `torch` had `0/250` invalid outputs.**

## Full 250-Row Torch ↔ MLX Parity

| Comparison (`val.jsonl`, `N=250`) | `image_grid_thw` | Exact Label Lists | Exact Raw JSON |
|---|---:|---:|---:|
| **`1B-3` Torch vs `mlx-4bit`** | **`250/250` (`100.0%`)** | **`243/250` (`97.2%`)** | `79/250` (`31.6%`) |
| **`1B-3` Torch vs `mlx-8bit`** | **`250/250` (`100.0%`)** | **`248/250` (`99.2%`)** | `123/250` (`49.2%`) |

On the **only 2 rows** where `mlx-8bit` label lists differed from Torch:
- `81ba1748c75e`: Torch `['99', '100', '101', '102', '103']`, `mlx-8bit` `['100', '101', '102', '103']`, expected `['100', '101', '102']` (`mlx-8bit` dropped spurious Torch `'99'`).
- `b47e0b2a565d`: Torch `['94', '95', '96', '97']`, `mlx-8bit` `['95', '96', '97']`, expected `['95', '96', '97']` (`mlx-8bit` matched ground truth exactly).

**Note on `b13_v3_strict`:** Because `1B-2` dual-prompt was **NOT PROMOTED**, `1B-3` is a standalone Task B (`note_def_first_line_v1`) model only. Full `val.jsonl` 250-row Torch↔MLX parity is reported above; `b13_v3_strict` is a Task A body-marker parity set, and Task A remains frozen on `v2` / `1A-1`.

## Recommendation

Prefer **`1B-3` (`w52-1b-3-definition-seed-137`) `mlx-8bit`** for standalone Task B (`note_def_first_line_v1`) deployment: it clears both Option A bars (`96.70%` `IoU >= 0.3`, `94.96%` `vIoU >= 0.5`), achieves **`99.48%`** label-only recall, **`0/250`** invalid outputs, **`0/591`** adjudicated wrong relabels, and **`248/250` (`99.2%`)** exact label parity with Torch (`250/250` grid parity).

## Artifacts & Checksums

- **CrashPlan-backed adapter + receipts (primary + mirror verified, `17/17 SHA-256 OK` on both):**
  - `~/Models/archive-suite/w52-1b-3-definition-seed-137/`
  - `/Volumes/Archive Test/Models/archive-suite/w52-1b-3-definition-seed-137/`
- `adapter/adapter_config.json`: `2919d54ffe46c32a4a33c6a693fa5d38722df02b5febb088effdc03fe6397ba5`
- `adapter/adapter_model.safetensors`: `8edd37d82aec29d4c1fd45d83c86947822cb295d0073c5329f2c417cd05875f5`
- **MLX bundles:** `/Volumes/Archive Test/ArchiveSuite-W52-mlx/note-def-1b3-83ec7e3eacd5/` (`mlx-4bit`, `mlx-8bit`).
- **Working results & logs:** `/Volumes/Archive Test/ArchiveSuiteRehearsal-offload/W52.note-link-def-1b-pack/results/w52-1b-3-definition-seed-137/`.
- **Personal Google Drive copy:** Not uploaded (matching the owner's 2026-12-19 waiver pattern for 1A-1/1B-1 — both CrashPlan-backed local zones are checksum-verified).

## Measurement card

- **Truth.** Single-family Claude Sonnet 5.5 labels and visual review with no owner adjudication (sole raw wrong relabel `b726e96a4210` was a confirmed Sonnet 5.5 typo `"95"` vs `45.`).
- **Selection.** Cloned from `w52-1b-1-definition-seed-42` (`source-registry.json`: 15 train + 3 validation works, 100% `1col` `backmatter_endnotes`, 0 footnotes, 0 2-up, 0 2-column, 0 symbols); 250 validation crops (`575` targets, `80` hard negatives).
- **Comparison.** Confirmation seed (`seed=137`) vs `1B-1` (`seed=42`) on the identical 250-crop validation set across Torch, `mlx-4bit`, and `mlx-8bit` (`248/250` exact label parity for `mlx-8bit`). Offline rescore of the frozen predictions with the corrected Option A matcher (2D IoU ≥ 0.3 or vertical IoU ≥ 0.5 with positive horizontal overlap) yielded 556/575 correct, 556/593 precision (93.76%) and 36 unmatched for Torch, 551/575 correct, 551/587 precision (93.87%) and 35 unmatched for MLX 4-bit, and 558/575 correct, 558/591 precision (94.42%) and 32 unmatched for MLX 8-bit. The 8-bit result had 111 unmatched at strict IoU ≥ 0.5 and 34 at IoU ≥ 0.3 alone. These figures use the original frozen labels.
- **Noise.** Second training seed (`seed=137`), deterministic greedy decoding (`temperature=0.0`), 3 validation works.
- **Scope.** Crop-level `1col` backmatter-endnote validation only. **Pass 26 caveat:** before adopting `1B-3 mlx-8bit` (`4.77 GiB`, `7.66 GiB` combined with `v2` 4-bit), run the footnote diagnostic (`>= 90%`), untouched whole-book replay, and `LocalModelWorker.py` combined RAM/parity checks (riders on `W52.proc-note-link-def-and-router` and `W52.proc-note-link-vlm-mac-verify`).
