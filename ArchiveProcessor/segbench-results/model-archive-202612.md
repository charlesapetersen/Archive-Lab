# December 2026 Colab Fine-Tuning Archive & Offline Restore Verification (`W52.colab-dec27-archive-close`)

**Date:** 2026-12-24  
**Plan closed:** [`execution-plans/colab-dec27-finetune-plan.md`](../../execution-plans/colab-dec27-finetune-plan.md) (Stage `1D`)  
**Machine-readable manifest & receipts:** [`model-archive-202612.json`](model-archive-202612.json)  
**Restore harness:** [`ArchiveProcessor/scripts/segbench/model_archive_restore.py`](../scripts/segbench/model_archive_restore.py)

## Summary

All finite stages of `colab-dec27-finetune-plan.md` are complete, skipped, or superseded. Every kept model bundle, PEFT adapter, base snapshot, merged parent checkpoint, and evaluation/training pack has been consolidated into two independent local locations with zero symlinks and verified SHA-256 inventories:

- **Primary archive:** `/Volumes/Archive Test/ModelArchive-202612/` — 19 top-level folders, 12,187 files (111.27 GB); `shasum -a 256 -c` verified **12,179 OK, 0 bad, 0 symlinks**.
- **Mirror (CrashPlan-backed):** `~/Models/archive-suite/` — 15 top-level folders, 11,905 files (40.71 GB); `shasum -a 256 -c` verified **11,902 OK, 0 bad, 0 symlinks**. Every model file in `~/Models/archive-suite/` is present byte-for-byte in `/Volumes/Archive Test/ModelArchive-202612/`.
- **Google Drive copy:** **Waived by owner (2026-12-24)** — not uploaded (`rclone.conf` is empty, no Drive folder is mounted, and `colab drivemount` requires interactive sign-in). In the 2026-12-24 decisions pass (`W52.model-archive-drive-copy`), the owner waived the Google Drive copy for all remaining folders (`1B-2`, `1B-3`, `1C-2`, `1C-3`, `2C-2`, `note-link-v2-frozen`, `bases/`), matching the earlier waivers for `1C-1`, `1A-1`, and `1B-1`, given the two SHA-256-verified local copies (`~/Models/archive-suite/` under CrashPlan + `/Volumes/Archive Test/ModelArchive-202612/`).
- **Offline restore & re-merge proofs** (all inside isolated empty-cache `sandbox-exec` with `HF_HOME`/`MLX_HOME`/`XDG_CACHE_HOME` empty, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `cached_files: []`):
  - **Smoke inference (`19` builds):** `17/19` passed exact/parse checks; `2` failed text-exact with documented drift (`1A-1/mlx-bitwidth/mlx-mixed-4-8attn` 2/3, 5-unit `y1` drift on one strip; `1B-1/mlx/mlx-4bit` 0/3 text-exact with 40/40 label agreement — unexplained coordinate drift on 4-bit while 8-bit is 3/3 exact).
  - **App worker (`LocalModelWorker.py`, `6` builds):** `5/6` passed `3/3` text-exact with full file-hash verification; `1B-1/mlx/mlx-4bit` exited `0` (14 files hashed) and reproduced the same 0/3 coordinate drift.
  - **Zero-Colab offline re-merge & re-quantize (`6` runs):** `5/6` passed with **0 changed tensors** across every tensor (`1A-1`, `1B-1`, `1B-3`, `1C-1-seed-41`, `1C-1-seed-47`). `1C-2-seed-41` rebuilt and quantized cleanly offline (`exit: 0`, 9.625 bits/weight, `0` unparsed windows on 3 gate-anchor windows) from the archived merged parent + continuation adapter, but its `passed` flag is `false` because its NO-GO `s41-mlx-8bit` weights were not archived so only the raw file digest (`92def59e…` vs recorded `099008ec…`) could be compared rather than per-tensor bytes.
- **Colab clean closure:** `0` active Colab sessions belong to `colab-dec27-finetune-plan.md` (standing `W52.bench-lang-script-expand` T4/CPU workers left running). Final reconciled ledger total: **`123.06 CU`**.

---

## 1. Two-Location Archive Inventory & Checksums

| Folder | Archive Test files | Archive Test GB | `~/Models/archive-suite` folder | `~/Models` files | `~/Models` GB |
|---|---:|---:|---|---:|---:|
| `1A-1` | 329 | 20.85 | `note-link-v3-1a1-localizer-4b` | 205 | 1.17 |
| `1B-1` | 2,311 | 8.54 | `w52-1b-1-definition-seed-42` | 2,282 | 0.31 |
| `1B-2` | 4,580 | 8.70 | `w52-1b-2-dual-seed-42` | 4,551 | 0.47 |
| `1B-3` | 2,312 | 8.54 | `w52-1b-3-definition-seed-137` | 2,283 | 0.31 |
| `1C-1-adapters` | 34 | 0.24 | `seg-1c1-arm-a-seed41` + `seed47` | 25 | 0.18 |
| `1C-2` | 413 | 4.66 | `seg-1c2-continuation` + `seg-2b-shipped-c1-adapter` | 405 | 0.21 |
| `1C-3` | 23 | 0.18 | `seg-scale-96win-20261217` | 23 | 0.18 |
| `2C-2` | 11 | 0.01 | `seg-2c2-teacher-20261217` | 11 | 0.01 |
| `bases` | 25 | 13.46 | *(Archive Test only)* | — | — |
| `eval-scripts` | 9 | 0.00 | `eval-scripts` | 9 | 0.00 |
| `note-link-v2-frozen` | 44 | 11.34 | `note-link-v2-frozen` | 15 | 3.11 |
| `seg-1c1-arm-a-frozen-training-pack` | 11 | 1.27 | *(Archive Test only)* | — | — |
| `seg-1c1-arm-a-gate-inputs-and-dev` | 638 | 0.10 | *(Archive Test only)* | — | — |
| `seg-1c1-arm-a-mlx8` | 47 | 24.68 | `seg-1c1-arm-a-mlx8` | 47 | 24.68 |
| `seg-1c1-arm-a-mlx8-bf16` | 19 | 5.37 | `seg-1c1-arm-a-mlx8-bf16` | 2,039 | 7.40 |
| `seg-1c1-arm-a-reference-panel` | 1,339 | 0.66 | *(Archive Test only)* | — | — |
| `seg-1c1-arm-a-sealed-replay` | 14 | 0.00 | *(Archive Test only)* | — | — |
| `seg-1c1-arm-a-two-run-gate` | 18 | 0.00 | *(Archive Test only)* | — | — |
| `seg-shipped-c1-mlx8` | 10 | 2.68 | `seg-qwen3.5-2b-8bit` | 10 | 2.68 |
| **Total** | **12,187** | **111.27** | **15 folders** | **11,905** | **40.71** |

- Every top-level folder in both locations carries a complete `SHA256SUMS.txt` (an older partial list is preserved as `SHA256SUMS-as-first-archived.txt`).
- Of 1,473 pre-existing recorded hashes on Archive Test, 1,434 matched in place; the remaining 39 were relative paths in a copied receipt (`1A-1/mlx/archive-receipts/SHA256SUMS`) and all 39 hashes exist in the archive. All 1,405 pre-existing recorded hashes in `~/Models/archive-suite/` matched in place.
- Independent `shasum -a 256 -c` checks passed with `0` mismatches and `0` symlinks on both volumes (`12,179` files on Archive Test, `11,902` files in `~/Models/archive-suite/`).

---

## 2. Isolated Empty-Cache Offline Restore & Re-Merge Proofs

All proofs ran via `ArchiveProcessor/scripts/segbench/model_archive_restore.py` inside a `sandbox-exec` network-denied environment with fresh empty `HF_HOME`, `HUGGINGFACE_HUB_CACHE`, `MLX_HOME`, and `XDG_CACHE_HOME` (`cached_files: []` across all runs).

### 2.1 Smoke Inference (`19` builds: `17` passed, `2` drifted)

| Build | Inputs | Text-exact | Passed | Seconds | Notes |
|---|---:|---:|---|---:|---|
| `note-link-v2-frozen/mlx-4bit-local` | 3 | 3 | yes | 396.7 | |
| `note-link-v2-frozen/train-full-ep3/mlx-4bit` | 3 | 3 | yes | 98.6 | |
| `note-link-v2-frozen/train-full-ep3/mlx-8bit` | 3 | 3 | yes | 152.2 | |
| `1A-1/mlx/mlx-4bit` | 3 | 3 | yes | 96.4 | |
| `1A-1/mlx/mlx-8bit` | 3 | 3 | yes | 155.1 | |
| `1A-1/mlx-bitwidth/mlx-6bit` | 3 | 3 | yes | 128.0 | |
| `1A-1/mlx-bitwidth/mlx-mixed-4-8edge` | 3 | 3 | yes | 114.2 | |
| `1A-1/mlx-bitwidth/mlx-mixed-4-8attn` | 3 | 2 | **no** | 121.4 | Unshipped ablation; 5-unit `y1` drift on strip `f8cc58f0e124` (`[493,464,507,510]` vs `[493,464,507,505]`, same label `"3"`, same grid `[1, 22, 48]`). |
| `1B-1/mlx/mlx-4bit` | 3 | 0 | **no** | 97.7 | Unexplained coordinate drift on 4-bit (see below); labels match. |
| `1B-1/mlx/mlx-8bit` | 3 | 3 | yes | 164.4 | Exact match on same strips. |
| `1B-2/mlx/mlx-4bit` | 6 | 6 | yes | 99.2 | |
| `1B-2/mlx/mlx-8bit` | 6 | 6 | yes | 159.1 | |
| `1B-3/mlx/mlx-4bit` | 3 | 3 | yes | 98.5 | |
| `1B-3/mlx/mlx-8bit` | 3 | 3 | yes | 164.2 | |
| `seg-shipped-c1-mlx8` | 3 | 3 | yes | 258.1 | |
| `seg-1c1-arm-a-mlx8-bf16/seed-41` | 3 | 3 | yes | 143.9 | |
| `seg-1c1-arm-a-mlx8-bf16/seed-47` | 3 | 3 | yes | 174.1 | |
| `seg-1c1-arm-a-mlx8/seed-41/mlx-8bit` | 3 | 0* | yes | 452.7 | *No archived FP32 predictions; verified valid JSON/schema parse. |
| `seg-1c1-arm-a-mlx8/seed-47/mlx-8bit` | 3 | 0* | yes | 448.8 | *No archived FP32 predictions; verified valid JSON/schema parse. |

**Note on `1B-1/mlx/mlx-4bit` coordinate drift:** The archived weights are byte-identical to the original build and to our offline CPU re-merge (`0/1,219` tensors changed). A diagnostic rerun on 40 crops matched the 3 smoke outputs `3/3` (today's runs are self-consistent) and matched the archived answers on `14/40` exact texts and `40/40` labels (`116/136` correct now vs `115/136` archived, `0` wrong relabels in both). Its 8-bit sibling (`1B-1/mlx/mlx-8bit`) matches `3/3` text-exact on the same strips. Reported honestly as unexplained 4-bit coordinate drift rather than a pass.

### 2.2 App `LocalModelWorker.py` Snapshot Load (`6` builds: `5` passed, `1` drifted)

| Build | Files hashed | Inputs | Text-exact | Passed | Seconds |
|---|---:|---:|---:|---|---:|
| `note-link-v2-frozen/mlx-4bit-local` | 14 | 3 | 3 | yes | 422.3 |
| `1A-1/mlx/mlx-4bit` | 14 | 3 | 3 | yes | 289.0 |
| `1A-1/mlx/mlx-8bit` | 14 | 3 | 3 | yes | 426.6 |
| `1B-1/mlx/mlx-4bit` | 14 | 3 | 0 | **no** | 275.6 |
| `1B-3/mlx/mlx-4bit` | 14 | 3 | 3 | yes | 154.8 |
| `seg-shipped-c1-mlx8` | 10 | 3 | 3 | yes | 157.9 |

All 6 worker sessions exited `0` with complete SHA-256 verification of every snapshot file before serving.

### 2.3 Zero-Colab Offline Re-Merge & Re-Quantize (`6` runs: `5` bit-identical, `1` rebuilt with unarchived NO-GO digest diff)

| Run | Tool & device | Tensors compared | Changed | Passed | Seconds | Notes |
|---|---|---|---:|---|---:|---|
| `1A-1` | `note_link_vlm_mlx_eval.py merge-convert --mlx-device gpu` | 4-bit: 1,219; 8-bit: 1,219 | **0** / **0** | yes | 1,662.1 | Bit-identical to archived 4-bit and 8-bit tensors. |
| `1B-1` | `note_link_vlm_mlx_eval.py merge-convert --mlx-device cpu` | 4-bit: 1,219; 8-bit: 1,219 | **0** / **0** | yes | 1,386.6 | Originally quantized on CPU (`mx.quantize` GPU vs CPU differs on ~0.065% of scales, 0% of biases). |
| `1B-3` | `note_link_vlm_mlx_eval.py merge-convert --mlx-device cpu` | 4-bit: 1,219; 8-bit: 1,219 | **0** / **0** | yes | 1,386.2 | Originally quantized on CPU; bit-identical on `--mlx-device cpu`. |
| `1C-1-seed-41` | `train_seg.py merge` (fp32) + `mac --bits 8` | merged: 617; 8-bit: 991 | **0** / **0** | yes | 2,043.3 | Exact file & tensor SHA-256 match on both `merged` and `mlx-8bit`; `0` unparsed windows. |
| `1C-1-seed-47` | `train_seg.py merge` (fp32) + `mac --bits 8` | merged: 617; 8-bit: 991 | **0** / **0** | yes | 2,123.4 | Exact file & tensor SHA-256 match on both `merged` and `mlx-8bit`; `0` unparsed windows. |
| `1C-2-seed-41` | `train_seg.py merge` (bf16, from archived merged parent `1C-2/seg-2b-merged`) + `mac --bits 8` | *(NO-GO 8-bit weights not archived)* | n/a | **no** | 616.6 | Rebuilt and quantized cleanly offline (`exit: 0`, 9.625 bits/weight, 2.5 GB, `0` unparsed windows on 3 gate-anchor windows). Raw file digest `92def59e…` differs from recorded `099008ec…` (no archived weights to run per-tensor diff; note `1A-1`/`1B-1`/`1B-3` also have different raw `.safetensors` container hashes with `0` changed tensors). |

**Fixes landed during restore verification:**
- Patched `note_link_vlm_mlx_eval.py` and `train_seg.py` to evaluate loaded tensors before Metal `mx.quantize` and stream per-module weights (`5.5 GB` peak RAM instead of `11.0 GB` overrun and `kIOGPUCommandBufferCallbackErrorTimeout` on external USB storage).
- Added `--mlx-device cpu|gpu` to `note_link_vlm_mlx_eval.py merge-convert` so CPU-quantized builds (`1B-1`, `1B-3`) reproduce bit-for-bit.

---

## 3. Known Gaps & Findings

1. **`note-link-v2-frozen` localizer lineage:** Raw adapter (`508460cd…`) was not found among searched adapters and its training pack is recorded as lost. The 4-bit and 8-bit MLX builds are preserved and pass offline `smoke` and `worker` proofs (`3/3`), but `v2` cannot be re-merged or trained further.
2. **Google Drive copy:** **Waived by owner (2026-12-24, `W52.model-archive-drive-copy`).** Unreachable unattended (`rclone.conf` empty, no mounted Drive folder, interactive `colab drivemount`); owner waived the Drive copy for all remaining folders (`1B-2`, `1B-3`, `1C-2`, `1C-3`, `2C-2`, `note-link-v2-frozen`, `bases/`), matching the earlier waivers for `1C-1`, `1A-1`, and `1B-1`, given the two SHA-256-verified local copies + CrashPlan.
3. **Colab sessions:** `0` active sessions belong to this plan. Live `colab sessions` on 2026-12-24 showed only standing `W52.bench-lang-script-expand` T4/CPU workers, which were left untouched.

---

## 4. Final CU Ledger Reconciliation

Source: `.maintenance/colab-cu-ledger.json` (`spent_cu: 123.06`).

| Stage | Status | Booked CU | Notes |
|---|---|---:|---|
| `P0` | COMPLETED | 5.84 | |
| `1A-0` | GATE_FAILED | 0.42 | |
| `1A-1` | GATE3_FAILED_ARCHIVED | 14.74 | |
| `1A-2`, `1A-3`, `1A-4` | SKIPPED | 0.00 | Owner dropped symbol gating (`1A-2`/`1A-4`); `1A-1` did not beat frozen `v2` (`1A-3`). |
| `1B` (`1B-0`, `1B-1`, `1B-2`, `1B-3`) | COMPLETED | 21.78 | `1B-1` kept, `1B-2` not promoted, `1B-3` confirmed. |
| `1C-1` | COMPLETED_GATE_FAILED | 46.80 | Estimate from `train.json` wall times (28,040 s + 28,085 s) at 3.0 CU/h L4 ceiling; setup/lost slices excluded. |
| `1C-2` | COMPLETED_NO_GO | 10.62 | Seed 41 NO-GO on Box B. |
| `1C-3` | COMPLETED_ON_SHERLOCK | 0.00 | Sherlock fallback; 0 CU booked. |
| `2C-1` | COMPLETED | 15.32 | Upper bound from item report (`95b76a233`). |
| `2C-2` | COMPLETED_ON_SHERLOCK | 0.00 | Sherlock fallback (`49a7e5e01`); 0 CU booked. |
| `2A-2` *(standing)* | IN_PROGRESS | 7.54 | Standing breadth sweep continues under `W52.bench-lang-script-expand`. |
| **Total reconciled** | | **123.06** | Live account balance on 2026-12-24: `2,221.91 CU` (20x plan). |

---

## 5. Optional `ModelDownloads.File` Release Manifest Snippet

> **Dataset-rights clearance required before any public upload** (per [`seg-general-scale.md`](seg-general-scale.md#L127-L130)): Qwen base weights are Apache-2.0, but private training inputs, OCR text, and labels must remain private. Before distributing any user-installable adapter or merged model publicly, clear rights for the training material and include the applicable licence, notices, and identification of changes.

The Swift snippet below matches `ModelDownloads.File` (`packages/VisionOCRKit/Sources/VisionOCRKit/ModelDownloads.swift:18-22`). Complete per-file manifests for all 14 builds are in [`model-archive-202612.json`](model-archive-202612.json) under `model_files`.

```swift
// 1A-1/mlx/mlx-4bit (14 files, 3,108,083,569 bytes / 3.11 GB)
let noteLinkV3_1A1_4bit: [ModelDownloads.File] = [
    ModelDownloads.File(path: "adapter_manifest.json", bytes: 499, sha256: "292b27ce43c24dae2abb196da5b00906d9a9f8d3c5258a6696b3497c7535f394"),
    ModelDownloads.File(path: "chat_template.jinja", bytes: 5292, sha256: "3636d0f0bd6bef02654cdffdc447b79cb2cef8ab02cc75267345946291a489e4"),
    ModelDownloads.File(path: "chat_template.json", bytes: 5502, sha256: "6f8a6a55027e3da5160105556cda5dd69f6423f1c32645f6730d32de7773d0c4"),
    ModelDownloads.File(path: "config.json", bytes: 2443, sha256: "5a6aba88e7faa1b51f6c5e1f24360f33dac7905b9e9865e70307b469707f2d7a"),
    ModelDownloads.File(path: "conversion_meta.json", bytes: 535, sha256: "88ae0ee83ef4e55a2a1bc59430a24c3877ff81c54aba0ab589478a6795e0010e"),
    ModelDownloads.File(path: "generation_config.json", bytes: 269, sha256: "8469742d1fce0de951c8909b26a2c0c0d8490837ce476efb114da9e0cefc4d44"),
    ModelDownloads.File(path: "model.safetensors", bytes: 3093767283, sha256: "f29541a1bc091713d6d4e41bd1fbf42fab7542493bb846eb9793a474965682c2"),
    ModelDownloads.File(path: "model.safetensors.index.json", bytes: 99972, sha256: "14b3dd36bc1f79e2983916d1a48491c271fac6e8261d61c39a99b5c782d6e9e3"),
    ModelDownloads.File(path: "preprocessor_config.json", bytes: 381, sha256: "62e6ea748b2af496cf3e06541f7d1d2943bd7f6bbe463d5b977e07b02ab6123f"),
    ModelDownloads.File(path: "processor_config.json", bytes: 792, sha256: "8b98b30ffed47044751985d8431c7caeb7ab7259e460dd51a02e36c77d5bc3f5"),
    ModelDownloads.File(path: "tokenizer.json", bytes: 11422650, sha256: "be75606093db2094d7cd20f3c2f385c212750648bd6ea4fb2bf507a6a4c55506"),
    ModelDownloads.File(path: "tokenizer_config.json", bytes: 733, sha256: "15d9c5ecb9cfd3c63e5be36629d00b7e21f32ce7c54037fc7fdb02033bca1d13"),
    ModelDownloads.File(path: "video_preprocessor_config.json", bytes: 385, sha256: "7768af27c1fafa9cc9011c1dc20067e03f8915e03b63504550e11d5066986d13"),
    ModelDownloads.File(path: "vocab.json", bytes: 2776833, sha256: "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910"),
]

// 1B-1/mlx/mlx-4bit (14 files, 3,108,083,891 bytes / 3.11 GB)
let noteLinkDef_1B1_4bit: [ModelDownloads.File] = [
    ModelDownloads.File(path: "adapter_manifest.json", bytes: 499, sha256: "bc4e18dbb71549f76585d898bfcf8ad8877951bc1dd23a7bb0ea181e8173a29a"),
    ModelDownloads.File(path: "chat_template.jinja", bytes: 5292, sha256: "3636d0f0bd6bef02654cdffdc447b79cb2cef8ab02cc75267345946291a489e4"),
    ModelDownloads.File(path: "chat_template.json", bytes: 5502, sha256: "6f8a6a55027e3da5160105556cda5dd69f6423f1c32645f6730d32de7773d0c4"),
    ModelDownloads.File(path: "config.json", bytes: 2443, sha256: "5a6aba88e7faa1b51f6c5e1f24360f33dac7905b9e9865e70307b469707f2d7a"),
    ModelDownloads.File(path: "conversion_meta.json", bytes: 583, sha256: "d0aab18ab7456814983be8b24e41d478b5e68bcb735a06f2ccfaa55acb7e6d13"),
    ModelDownloads.File(path: "generation_config.json", bytes: 269, sha256: "8469742d1fce0de951c8909b26a2c0c0d8490837ce476efb114da9e0cefc4d44"),
    ModelDownloads.File(path: "model.safetensors", bytes: 3093767283, sha256: "fa1388a505622e641afe49af966c46d040a00d50e996a1416c7b1bf07a4756c9"),
    ModelDownloads.File(path: "model.safetensors.index.json", bytes: 99972, sha256: "14b3dd36bc1f79e2983916d1a48491c271fac6e8261d61c39a99b5c782d6e9e3"),
    ModelDownloads.File(path: "preprocessor_config.json", bytes: 380, sha256: "537c6eea65dde86506a93bfab3c2d4c48fa3151883363be5f18d6a920c3bd0c6"),
    ModelDownloads.File(path: "processor_config.json", bytes: 1067, sha256: "34d50b9555f16231ea9c124a31cb593a88cb86f50cda315360463a120d946c54"),
    ModelDownloads.File(path: "tokenizer.json", bytes: 11422650, sha256: "be75606093db2094d7cd20f3c2f385c212750648bd6ea4fb2bf507a6a4c55506"),
    ModelDownloads.File(path: "tokenizer_config.json", bytes: 733, sha256: "15d9c5ecb9cfd3c63e5be36629d00b7e21f32ce7c54037fc7fdb02033bca1d13"),
    ModelDownloads.File(path: "video_preprocessor_config.json", bytes: 385, sha256: "7768af27c1fafa9cc9011c1dc20067e03f8915e03b63504550e11d5066986d13"),
    ModelDownloads.File(path: "vocab.json", bytes: 2776833, sha256: "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910"),
]

// 1B-3/mlx/mlx-4bit (14 files, 3,108,083,892 bytes / 3.11 GB)
let noteLinkDef_1B3_4bit: [ModelDownloads.File] = [
    ModelDownloads.File(path: "adapter_manifest.json", bytes: 499, sha256: "65edbb28eecb686247386feb48d0d2af580c053e3700e961cecc9ddc3204aeb2"),
    ModelDownloads.File(path: "chat_template.jinja", bytes: 5292, sha256: "3636d0f0bd6bef02654cdffdc447b79cb2cef8ab02cc75267345946291a489e4"),
    ModelDownloads.File(path: "chat_template.json", bytes: 5502, sha256: "6f8a6a55027e3da5160105556cda5dd69f6423f1c32645f6730d32de7773d0c4"),
    ModelDownloads.File(path: "config.json", bytes: 2443, sha256: "5a6aba88e7faa1b51f6c5e1f24360f33dac7905b9e9865e70307b469707f2d7a"),
    ModelDownloads.File(path: "conversion_meta.json", bytes: 584, sha256: "28d35a916d164f5439ccaffa3e038d543848dea45b626625a1deed332fcaf39a"),
    ModelDownloads.File(path: "generation_config.json", bytes: 269, sha256: "8469742d1fce0de951c8909b26a2c0c0d8490837ce476efb114da9e0cefc4d44"),
    ModelDownloads.File(path: "model.safetensors", bytes: 3093767283, sha256: "f50957fe15444a469e508666eacf27c96662c434ca62cd8dbf2d1303dcabc769"),
    ModelDownloads.File(path: "model.safetensors.index.json", bytes: 99972, sha256: "14b3dd36bc1f79e2983916d1a48491c271fac6e8261d61c39a99b5c782d6e9e3"),
    ModelDownloads.File(path: "preprocessor_config.json", bytes: 380, sha256: "537c6eea65dde86506a93bfab3c2d4c48fa3151883363be5f18d6a920c3bd0c6"),
    ModelDownloads.File(path: "processor_config.json", bytes: 1067, sha256: "34d50b9555f16231ea9c124a31cb593a88cb86f50cda315360463a120d946c54"),
    ModelDownloads.File(path: "tokenizer.json", bytes: 11422650, sha256: "be75606093db2094d7cd20f3c2f385c212750648bd6ea4fb2bf507a6a4c55506"),
    ModelDownloads.File(path: "tokenizer_config.json", bytes: 733, sha256: "15d9c5ecb9cfd3c63e5be36629d00b7e21f32ce7c54037fc7fdb02033bca1d13"),
    ModelDownloads.File(path: "video_preprocessor_config.json", bytes: 385, sha256: "7768af27c1fafa9cc9011c1dc20067e03f8915e03b63504550e11d5066986d13"),
    ModelDownloads.File(path: "vocab.json", bytes: 2776833, sha256: "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910"),
]

// seg-shipped-c1-mlx8 (10 files, 2,682,994,939 bytes / 2.68 GB)
let segShippedC1_8bit: [ModelDownloads.File] = [
    ModelDownloads.File(path: "README.md", bytes: 84, sha256: "9a272b5949a803ab6eadf0703706dab183229952e2b374501d1069d0f6d16557"),
    ModelDownloads.File(path: "archive-seg-mac.json", bytes: 323, sha256: "f2059a140c26f446ea34130bb28493296d2c88611c15e10c929cd765e675506b"),
    ModelDownloads.File(path: "chat_template.jinja", bytes: 7755, sha256: "273d8e0e683b885071fb17e08d71e5f2a5ddfb5309756181681de4f5a1822d80"),
    ModelDownloads.File(path: "config.json", bytes: 3574, sha256: "6d872f9c2cc0026faf268f88d5c51aaa7e31f12e790ba7384ed8f066bc041686"),
    ModelDownloads.File(path: "generation_config.json", bytes: 116, sha256: "62153eb6c69f2e1f426beaa8002b7186437e949c7588167085df14e10e9c0a73"),
    ModelDownloads.File(path: "model.safetensors", bytes: 2662909845, sha256: "0a2c345b730d52631624b52af8282277cb762289bd7cfe251c7d3a5ac4e3a4ee"),
    ModelDownloads.File(path: "model.safetensors.index.json", bytes: 81722, sha256: "83ee945a045012893ec93b0074510f4e581ac4130b7284307137ffeb35ba0ef2"),
    ModelDownloads.File(path: "processor_config.json", bytes: 991, sha256: "0b6914a28baac03bd598699d7223d2df2403a904baded62b7ed1fcb5c3b53205"),
    ModelDownloads.File(path: "tokenizer.json", bytes: 19989339, sha256: "a5cd9732badce41de57e6efce8302930ded1c1188c5f81feb2bd6c24c4a1941f"),
    ModelDownloads.File(path: "tokenizer_config.json", bytes: 1190, sha256: "7d884d6eaf8142a3343a933ca5ab6ccc2fa93d52591cdbbe2ea33559bb2b503a"),
]
```

---

## Measurement Card

- **Truth / reference:** Archived per-example prediction JSONLs (`smoke` and `worker`), archived `.safetensors` per-tensor SHA-256 bytes (`merge` for `1A-1`, `1B-1`, `1B-3`, `1C-1`), recorded `meta.json` `weights_sha256` (`1C-2` NO-GO), and independent `shasum -a 256 -c` manifests on both storage volumes.
- **Selection:** Every kept MLX build (`19` smoke, `6` `LocalModelWorker.py`, `6` adapter-to-MLX offline re-merges) and every file in `/Volumes/Archive Test/ModelArchive-202612/` (`12,187` files) and `~/Models/archive-suite/` (`11,905` files).
- **Environment:** 18 GB M3 Pro Mac; macOS `sandbox-exec` with network denied and fresh empty `HF_HOME`/`MLX_HOME`/`XDG_CACHE_HOME`; `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`; `visionocr-ocrlab` venv for MLX and `segbench/torch-env.sh` for PyTorch merges; all heavy runs under `ops/autonomous/heavy-run.py`.
- **Limitations:** Google Drive copy was waived by the owner on 2026-12-24 (`W52.model-archive-drive-copy`) after confirming both local copies + CrashPlan (unattended Drive auth unavailable); `note-link-v2-frozen` raw adapter and training pack are lost so `v2` was not re-merged; `1B-1/mlx/mlx-4bit` exhibits unexplained 4-bit coordinate drift despite bit-identical weights; `1A-1/mlx-bitwidth/mlx-mixed-4-8attn` (unshipped) showed a 5-unit `y1` drift on 1/3 strips; `1C-2-seed-41` had no archived 8-bit weights for per-tensor diff.
