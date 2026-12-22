# Priority 1B-2 — Dual-Prompt `[Task A + Task B]` Consolidation LoRA (Seed 42) — **NOT PROMOTED**

**Item:** `W52.note-link-def-reader-1b2-1b3` (2026-12-20)  
**Pack:** `w52-1b-2-dual-seed-42` (`input_id: b652faee29c398587cd34023d91b427fbf3a0493f799aa8d2315bdf2b15c7fcf`)  
**Base model:** `Qwen/Qwen3-VL-4B-Instruct` @ `ebb281ec70b05090aa6165b016eac8ec08e71b17` (`llm_only`, `r=16`, `α=32`, 2 epochs / **1000/1000 optimizer steps**, `grad_accum=8`, `lr=1e-4`, `seed=42`, `min_pixels=3136`, `max_pixels=500192`, `patch_size=16`, `enable_thinking=False`)

## Decision

**NOT PROMOTED (archive as non-promoted; keep standalone Task A and Task B separate).**

Per `execution-plans/colab-dec27-finetune-plan.md` §4.2 and owner Option A (`9c7596ac7`), **1B-3 confirmation seed (`seed=137`, `<= 11.00 CU` L4) proceeds on standalone Task B (`--mode standalone --seed 137`)**.

## Training & Colab Spend Summary

- **Slice 1** (`w52-1b2-s1`, L4, `SLICE_OK`, `1` foreign assignment): trained `0 → 683/1000` steps (`PAUSED_SLICE`), downloaded `resume.pt` cleanly. Own CU estimate: `4.08 CU` (`4895.0s` billed).
- **Slice 2** (`w52-1b2-s2`, L4, `NEEDS_INSPECTION`, `0` foreign assignments): repeated L4 allocation refusals (`rc=1`). Own CU estimate: `0.00 CU` (`0.99 CU` account balance-delta allowance noted).
- **Slice 3** (`w52-1b2-s3`, L4, `NEEDS_INSPECTION`, `0` foreign assignments): allocated after ~38 min of flat 120s retries (attempt 19), resumed at `683/1000`, completed all **1000/1000 steps** (`PAUSED_SLICE` heartbeat at `1740s`). Hit the `6000s` allocation-through-download wall-clock deadline (`rc=-15`) while downloading chunk `0101` of `results.tar.gz` (inside `resume.pt`). **All final artifacts (`adapter/`, `processor/`, `definition-reader.json`) were completely intact inside the downloaded tarball before `resume.pt`** and passed exact SHA-256 verification against `adapter_manifest.json` and `definition-reader.json` (`504` `llm_only` tensors verified readable by `safetensors`). Own CU estimate: `3.01 CU` (`3612.5s` billed).
- **Cumulative 1B-2 spend:** **`7.09 CU`** booked (`4.08 + 0.00 + 3.01`; `8.08 CU` including slice 2's `0.99 CU` balance-delta allowance) of the `18.00 CU` 1B-2 stage cap. Total 1B tier booked: `16.75 / 45.00 CU` (`9.66` 1B-1 + `7.09` 1B-2).
- **Note on Torch eval:** `torch-predictions.jsonl` was not produced remotely because slice 3 hit `PAUSED_SLICE` right after saving step 1000/1000. Local 0-CU MLX 4/8-bit evaluation covers the full `val518` dual validation set (268 Task A + 250 Task B + 4 identical-crop controls).

## Local MLX Conversion (0 Colab CU)

Converted directly from `/Volumes/Archive Test/ArchiveSuite-W52-hf` (`ebb281ec...`) + recovered `adapter/` using `note_link_vlm_mlx_eval.py merge-convert --direct-mlx-merge --bits 4 8 --min-pixels 3136 --max-pixels 500192` on CPU (`mx.set_default_device(mx.cpu)`):

- `mlx-4bit`: **`2.8946 GiB`** (`3,108,083,309` bytes), `252` LoRA tensors merged, `5.577` bits/weight, `330.68s`.
- `mlx-8bit`: **`4.7676 GiB`** (`5,119,219,825` bytes), `252` LoRA tensors merged, `9.202` bits/weight, `377.82s`.
- Output directory: `/Volumes/Archive Test/ArchiveSuite-W52-mlx/note-def-1b2-b652faee29c3/`.

## Full `val518` Dual-Task Validation Results (0 Colab CU)

Evaluated locally with `eval_1b2_mlx.py` (`temp=0.0`, `max_tokens=512`, `enable_thinking=False`) against `packs/w52-1b-2-dual-seed-42/`.

| Metric | Standalone Baseline | §4.2 + Option A Bar | `1B-2` Dual `mlx-4bit` (`880.7s`) | `1B-2` Dual `mlx-8bit` (`1264.5s`) | Verdict |
|---|---:|---:|---:|---:|---|
| **Task A** (`val268`) center-F1 (diag. 12px) | `1A-1`: `0.9754` / `v2`: `0.9930` | `ΔF1 >= -0.005` | **`0.9428`** (`TP=140, FP=13, FN=4, inv=1`) | **`0.9342`** (`TP=142, FP=18, FN=2, inv=1`) | **FAIL** |
| **Task A** HN FPs (`N=133`) | `1A-1`: `1/133` (`0.75%`) | `0` extra HN FPs | **`4/133` (`3.01%`)** | **`6/133` (`4.51%`)** | **FAIL** |
| **Task A** `IoU >= 0.5` recall (diag.) | — | — | `131/144` (`90.97%`) | `133/144` (`92.36%`) | Diagnostic |
| **Task B** Option A recall (`N=575`) | `1B-1` 4b: `557` (`96.87%`) / 8b: `554` (`96.35%`) | `>= 552` / `>= 549` (`Δ >= -0.010`) | **`526/575` (`91.48%`)** (`inv=8`) | **`560/575` (`97.39%`)** (`inv=1`) | 4b **FAIL** / 8b **PASS** |
| **Task B** strict (`IoU >= 0.5`) recall | `1B-1` 4b: `482` (`83.83%`) / 8b: `477` (`82.96%`) | — | `453/575` (`78.78%`) | **`491/575` (`85.39%`)** | 8b +2.43 pp |
| **Task B** wrong relabels (raw) | `1B-1`: `1` (teacher typo) | `<= 1.0%` | `1/555` (`0.180%`) | `1/595` (`0.168%`) | Pass |
| **Task B** HN FPs (`N=80`) | `1B-1`: `1/80` (`1.25%`) | — | **`2/80` (`2.50%`)** | **`2/80` (`2.50%`)** | Worse (+1) |
| **Identical-crop cross-task controls** | `4/4` | `4/4` (`[]` on A, valid on B) | `body_none: 4/4`, **`passed: 2/4`** | `body_none: 4/4`, **`passed: 3/4`** | **FAIL** |

### Identical-Crop Cross-Task Control Details (`body_empty_control`, `N=4`)
- `mlx-4bit`: `body_none: 4/4`; Task B failed on `3e280b4f...` (`line_ink`) and `9401e0e5...` (`malformed`). Passed `2/4`.
- `mlx-8bit`: `body_none: 4/4`; Task B failed on `3e280b4f...` (`line_ink`). Passed `3/4`.

### Attribution
Joint dual-prompt training **improved 8-bit Task B** (`+1.04 pp` Option A, `+2.43 pp` strict vs. standalone `1B-1`), confirming that mixed-task supervision helped 8-bit definition localization, **but degraded Task A severely on both bitwidths** (`4/133` and `6/133` HN FPs vs. `1/133` for `1A-1`; center-F1 `0.9428`/`0.9342` vs. `0.9754`/`0.9930`), dropped 4-bit Task B by `-5.39 pp` with `8` invalid outputs, and failed identical-crop controls (`2/4` and `3/4`). Keeping standalone models separate preserves Task A quality (frozen `v2` / `1A-1`) and avoids the 4-bit Task B collapse.

## Artifacts & Checksums

- **CrashPlan-backed adapter + receipts (primary + mirror verified, `9/9 SHA-256 OK` on both):**
  - `~/Models/archive-suite/w52-1b-2-dual-seed-42/`
  - `/Volumes/Archive Test/Models/archive-suite/w52-1b-2-dual-seed-42/`
- `adapter/adapter_config.json`: `2919d54ffe46c32a4a33c6a693fa5d38722df02b5febb088effdc03fe6397ba5`
- `adapter/adapter_model.safetensors`: `79a6f3139ae740cc402cf7285f22c49efabecc62386f4f56a7b83783dcfeeee4`
- **MLX bundles (non-promoted):** `/Volumes/Archive Test/ArchiveSuite-W52-mlx/note-def-1b2-b652faee29c3/` (`mlx-4bit`, `mlx-8bit`).
- **Evaluation logs & predictions:** `/Volumes/Archive Test/ArchiveSuiteRehearsal-offload/W52.note-link-def-1b-pack/results/w52-1b-2-dual-seed-42-s3-recovered/eval/`.
- **Personal Google Drive copy:** Not uploaded (non-promoted; matching the owner's 2026-12-19 waiver pattern for 1A-1/1B-1 — both CrashPlan-backed local zones are verified).

## Measurement card

- **Truth.** Task A `val268` non-symbol body-marker strips (`144` targets, `133` hard negatives); Task B 250 `1col` backmatter-endnote validation crops (single-family Claude Sonnet 5.5 labels, no owner adjudication); 4 identical-crop cross-task controls.
- **Selection.** Combined dual-prompt pack `w52-1b-2-dual-seed-42` (`seed=42`). The historical admission receipt covered Task B only. The corrected preflight audits both tasks and rejects this pack. Task A includes work identities from reserved pools and lacks parent-page fingerprints on 32 training and 61 validation rows. The archived run retains its original receipt and non-promotion decision.
- **Comparison.** **Pass 26 caveat:** Task A attribution is confounded — 1B-2 trained with halved LoRA capacity (`rank=16`, `epochs=2`, `dropout=0.0` vs standalone `1A-1` `rank=32`, `epochs=3`, `dropout=0.05`) and was scored at `12 px` crop tolerance against standalone `1A-1`/`v2` baselines scored at `7×5` PDF points. Non-promotion independently stands on the failed identical-crop controls (`2/4` and `3/4`) and 4-bit Task B regression (`91.48%`, `8` invalid outputs).
- **Noise.** Single seed (`seed=42`), deterministic greedy decoding (`temperature=0.0`).
- **Scope.** Crop-level dual-prompt feasibility check only; non-promoted and archived.
