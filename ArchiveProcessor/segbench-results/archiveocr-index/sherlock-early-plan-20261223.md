# ArchiveOCR-Index v1.0 — Early Sherlock Open-VLM Plan & Shakeout Design (`I00`)

**Item:** `W52.bench-index-sherlock-early-plan` (`I00` of [`execution-plans/archiveocr-index-v1-plan.md`](../../../execution-plans/archiveocr-index-v1-plan.md))  
**Date:** 2026-12-23  
**Mode:** `PREP_ONLY` (zero Sherlock SSH connections; all runtime facts sourced from repo records and `execution-plans/sherlock-access.md`)

---

## 1. Executive Summary & Decisions

1. **Yes — a tiny vLLM config-shakeout pack IS warranted before `I13` freeze.** While `Qwen3-VL-8B`, `Qwen3.5-2B/27B-FP8`, and `Qwen3.6-27B-FP8` are already proven in Sherlock's `$SH_IMG` (`vllm-0.31.0-cu129.sif`), our highest-leverage ECI-linked non-Qwen and large-MoE candidates (`Gemma 4`, `Mistral-Small-3.2-24B`, `Qwen3.5-122B-A10B-FP8`, `GLM-4.6V-FP8`) have **never been loaded in `$SH_IMG`**. We ship a reusable, dry-run- and `batch.check_pack`-verified 6-page `ArchiveOCR-Dev v1.0` shakeout kit under `ArchiveProcessor/scripts/segbench/sherlock/index-shakeout/`.
2. **Yes — a Wave 1 early Sherlock open-VLM pass (after `I03` + shakeout) beats waiting for `I13` freeze for multi-GPU H100 models.** Running already-verified stable clusters (especially Category 3 `Tables & Ledgers`, already scaled in `I06`, plus stable Categories 1/4/5/6) keyed by `(page_sha, prompt_sha)` exploits Winter Break's low H100 queue congestion while allowing `I16` (`W52.bench-index-eval-sherlock`) to skip every unchanged `(page_sha, prompt_sha)` pair at freeze.
3. **Two new 1.0 queue items placed:**
   - **`I00a` — `W52.bench-index-vllm-shakeout`** (`(cluster: sherlock)`, ready for next every-other-day Sherlock Duo pass after staging; **no `I03`/`I13` dependency**).
   - **`I16a` — `W52.bench-index-eval-sherlock-wave1`** (`(cluster: sherlock)`, `(blocked-on: W52.bench-index-cluster-audit, W52.bench-index-vllm-shakeout)`).
   - Existing `I16` (`W52.bench-index-eval-sherlock`) remains blocked on `I13` freeze and runs the delta + remaining 1× L40S baseline models.

---

## 2. ECI-Linked Open-Weight Multimodal VLM Candidate Matrix

> **Honesty & selection note on ECI scores, backends & cache state:**
> - **Merit/ECI first (no vLLM exclusion):** Candidates are evaluated strictly on ECI coverage and OCR/document merit — never excluded merely for lacking vLLM support. Use vLLM (`$SH_IMG`) where supported and `transformers`/overlay fallback (e.g., a lightweight `--system-site-packages` venv over `$SH_IMG`) otherwise.
> - ECI scores marked *unverified* must be checked against the official Epoch AI ECI CSV before locking `I16` freeze; we do not invent point estimates.
> - Sherlock's `$SCRATCH/fs-ocr/hf` (`$HF_HOME`) is purged at 90 days idle and was previously wiped on 2026-11-12 (`execution-plans/sherlock-access.md`). Entries marked *previously cached* may still be present or may require a 5-minute CPU `prepare` download (`$HF_HOME` is declared in `creates` in batch manifests).
> - **Throughput baseline (measured on Sherlock):** `Qwen/Qwen3-VL-8B-Instruct` on `1× L40S (48 GB)` read 30 truth pages in 102 s (**~1,050 pages/hr**, job `49048708`). Larger dense/MoE models are estimated conservatively from parameter/active-parameter ratios and VRAM headroom.

| Priority | Model (Family) | Hugging Face Repo ID | License | Params (Total / Active) | Est. Weight VRAM | Sherlock GPU Config | `$SH_IMG` (`vllm-0.31.0-cu129.sif`) Status | `$HF_HOME/hub/` Status | Published ECI Note | Est. GPU-h on 900 pp (incl. load) |
|---|---|---|---|---|---|---|---|---|---|---|
| **Core** | Qwen3-VL 8B Instruct | `Qwen/Qwen3-VL-8B-Instruct` | Apache 2.0 | 8B dense | ~16 GB BF16 | `1× L40S` (48 GB) | **Proven** (job `49048708`) | Previously cached | Verify against Epoch CSV | **~1.0 GPU-h** (~1,050 pp/h) |
| **Core** | Qwen3.5 9B | `Qwen/Qwen3.5-9B` | Apache 2.0 | 9B dense | ~18 GB BF16 | `1× L40S` (48 GB) | Proven on Colab L4 FP8; same Qwen3.5 arch as proven 2B/27B | Needs CPU `prepare` | Verify against Epoch CSV | **~1.2–1.5 GPU-h** |
| **Core** | Qwen3.5 27B FP8 | `Qwen/Qwen3.5-27B-FP8` | Apache 2.0 | 27B dense | ~28 GB FP8 | `1× L40S` (48 GB) or `1× H100` (80 GB) | **Proven** (`seg-tabme`, `seg-context`, `kit-gate`) | Previously cached | Verify against Epoch CSV | **~2.0–2.5 GPU-h** |
| **Core** | Qwen3.6 27B FP8 | `Qwen/Qwen3.6-27B-FP8` | Apache 2.0 | 27B dense | ~29 GB FP8 | `1× L40S` (48 GB) or `1× H100` (80 GB) | **Proven** (`ent-robust`, `hand-icl`, `mixed-route`) | Previously cached (`e89b16ebf...`, job `52062853`) | Verify against Epoch CSV | **~2.0–2.5 GPU-h** |
| **Core** | Qwen3.6 35B-A3B FP8 | `Qwen/Qwen3.6-35B-A3B-FP8` | Apache 2.0 | 36B / 3B active MoE | ~36 GB FP8 | `1× H100` (80 GB) *(tight on 48 GB)* | **Shakeout** (scored on `895`/`96`, unverified in `$SH_IMG`) | Needs CPU `prepare` | Verify against Epoch CSV | **~1.0–1.5 GPU-h** |
| **Core** | Qwen3.5 122B-A10B FP8 | `Qwen/Qwen3.5-122B-A10B-FP8` | Apache 2.0 | 125B / 10B active MoE | ~125 GB FP8 | `4× H100` (80 GB, TP=4) | **Shakeout** (first multi-GPU MoE FP8 in `$SH_IMG`) | Needs CPU `prepare` | Verify against Epoch CSV | **~4.0–6.0 GPU-h** (1.0–1.5 h wall × 4) |
| **Core** | Gemma 4 12B IT | `google/gemma-4-12b-it` | Apache 2.0 | 12B unified encoder-free | ~24 GB BF16 | `1× L40S` (48 GB) | **Shakeout** (unified arch; `--reasoning-parser gemma4`) | Needs CPU `prepare` | Verify against Epoch CSV | **~1.5–2.0 GPU-h** |
| **Core** | Gemma 4 31B IT | `google/gemma-4-31b-it` | Apache 2.0 | 31B dense | ~62 GB BF16 | `1× H100` (80 GB) | **Shakeout** (flagship dense; check vision tensors in vLLM 0.31) | Needs CPU `prepare` | **~144.1–146.5** *(verify exact rev in Epoch CSV)* | **~2.5–3.5 GPU-h** |
| **Optional** | Gemma 4 26B-A4B IT | `google/gemma-4-26b-a4b-it` | Apache 2.0 | 26B / 4B active MoE | ~52 GB BF16 | `1× H100` (80 GB) | Untested (covered by Gemma 4 12B/31B shakeout pattern) | Needs CPU `prepare` | Verify against Epoch CSV | **~1.5–2.0 GPU-h** |
| **Core** | Mistral Small 3.2 24B | `mistralai/Mistral-Small-3.2-24B-Instruct-2506` | Apache 2.0 | 24B dense multimodal | ~48 GB BF16 | `1× H100` (80 GB) *(tight on 48 GB)* | **Shakeout** (needs `--tokenizer_mode/config_format/load_format mistral`) | Needs CPU `prepare` | Verify against Epoch CSV | **~2.0–2.5 GPU-h** |
| **Optional** | GLM-4.6V FP8 | `zai-org/GLM-4.6V-FP8` | Custom GLM open license *(verify card)* | 106B / 12B active MoE | ~106 GB FP8 | `4× H100` (80 GB, TP=4 + EP) | **Shakeout** (`vLLM` `glm4v_moe` + EP; **`transformers`/overlay fallback** if unsupported in vLLM 0.31) | Needs CPU `prepare` | Verify against Epoch CSV | **~5.0–7.0 GPU-h** (1.25–1.75 h wall × 4) |
| **Optional** | InternVL 3.5 38B | `OpenGVLab/InternVL3_5-38B` | Open (check HF card) | 38B dense | ~76 GB BF16 | `2× H100` (80 GB, TP=2) | Untested (`vLLM --trust-remote-code`; **`transformers`/overlay fallback** if ViR router needs it) | Needs CPU `prepare` | Verify against Epoch CSV | **~3.5–4.5 GPU-h** |
| **Fallback** | Pixtral 12B | `mistralai/Pixtral-12B-2409` | Apache 2.0 | 12B dense | ~24 GB BF16 | `1× L40S` (48 GB) | Untested (older than Mistral Small 3.2) | Needs CPU `prepare` | Verify against Epoch CSV | **~1.2–1.5 GPU-h** |
| **Fallback** | Kimi-VL-A3B Instruct | `moonshotai/Kimi-VL-A3B-Instruct` | MIT | ~16B / 2.8B active MoE | ~32 GB BF16 | `1× L40S` (48 GB) | Untested (`MoonViT` encoder) | Needs CPU `prepare` | Verify against Epoch CSV | **~1.2–1.5 GPU-h** |

### Recommended `ArchiveOCR-Index v1.0` Open-Weight Cohort (7–8 Models, `$0` API)
1. **Qwen3.6 27B FP8** (`1× L40S`/`H100`, proven)
2. **Qwen3.5 122B-A10B FP8** (`4× H100`, shakeout first)
3. **Gemma 4 31B IT** (`1× H100`, shakeout first)
4. **Mistral Small 3.2 24B** (`1× H100`, shakeout first)
5. **GLM-4.6V FP8** (`4× H100`, shakeout first; swap to `InternVL3_5-38B` or `Qwen3.6-35B-A3B-FP8` if `vllm 0.31.0` lacks `glm4v_moe`)
6. **Qwen3.6 35B-A3B FP8** (`1× H100`, shakeout first)
7. **Gemma 4 12B IT** (`1× L40S`, shakeout first — useful small-model ECI anchor)
8. **Qwen3-VL 8B Instruct** (`1× L40S`, proven — already measured baseline)

**Estimated total open-weight 900-page compute on Sherlock:** **~18–24 GPU-hours** across the 8-model matrix (plus ~8.25 GPU-hours ceiling for the shakeout pass, expected ~1.5–2.5 actual GPU-hours).

---

## 3. Shakeout Pack (`W52.bench-index-vllm-shakeout`)

Located in `ArchiveProcessor/scripts/segbench/sherlock/index-shakeout/`:
- `shakeout.py`: builds a 6-page smoke manifest (1 page per category) from `ArchiveOCRBench/dev_harness/dev_manifest.json` using frozen canonical prompts from `canonical_prompts.json` (`plain_text` + `html_table`, 0 overlap with holdouts or `PV-01`..`PV-12`). Records per-model load time, throughput (pages/hr, tok/s), peak VRAM, loop/cap rate, and pass/fail status without letting one incompatible architecture abort the group.
- `job.sh` / `submit.sh`: owner-only submit wrapper (refuses when `ARCHIVE_UNATTENDED=1` unless `--dry-run`). Submits:
  - 1 CPU `prepare` job (`normal`, 4 CPU, 32 GB RAM, 2 h ceiling)
  - 1 `1× L40S` GPU job (`gemma-4-12b-it`, 45 min ceiling = `0.75` GPU-h)
  - 1 `1× H100` GPU job (`gemma-4-31b-it`, `Mistral-Small-3.2-24B-Instruct-2506`, `Qwen3.6-35B-A3B-FP8`, 1.5 h ceiling = `1.5` GPU-h)
  - 1 `4× H100` GPU job (`Qwen3.5-122B-A10B-FP8`, `GLM-4.6V-FP8`, 1.5 h ceiling = `6.0` GPU-h)
  - **Total ceiling: 8.25 GPU-hours.**
- Batch manifest: `ArchiveProcessor/scripts/segbench/sherlock/packs/W52.bench-index-vllm-shakeout.json` (uses plain `plan-edit.sh hold` when ready to submit).
- Tests: `ArchiveProcessor/scripts/segbench/sherlock/index-shakeout/test_index_shakeout.py`.

---

## 4. Queue Placement Analysis: Early Wave 1 vs. Waiting for `I13` Freeze

| Strategy | Pros | Cons | Verdict |
|---|---|---|---|
| **Wait for `I13` freeze** | Zero risk of prompt/cluster churn; single submit | Pushes `4× H100` jobs into mid-January peak queue congestion; discovers `$SH_IMG` vLLM incompatibilities late | Use only for **Category 2** (`I11`-dependent), **new `I07` clusters**, and **delta/1× L40S models** (`I16`) |
| **Shakeout now (`I00a`) + Wave 1 after `I03` (`I16a`)** | De-risks 6 untested ECI configs immediately on `ArchiveOCR-Dev v1.0`; uses Winter Break H100 slack; `(page_sha, prompt_sha)` cache lets `I16` skip all unchanged pages at freeze | Small rework risk if a cluster's `convention_flags` changes between `I03` and `I13` (mitigated by gating `I16a` on `I03`) | **Recommended — queued as `I00a` and `I16a` in 1.0** |

**Exact dependency graph (all 1.0, zero `W50.v2-release` gate):**
- `I00a` (`W52.bench-index-vllm-shakeout`): no dependencies → stage & hold for next every-other-day Sherlock Duo pass.
- `I16a` (`W52.bench-index-eval-sherlock-wave1`): `(blocked-on: W52.bench-index-cluster-audit, W52.bench-index-vllm-shakeout)` → multi-GPU H100 + Gemma 4 / Mistral pass over already-verified stable clusters keyed by `(page_sha, prompt_sha)`.
- `I16` (`W52.bench-index-eval-sherlock`): stays `(blocked-on: W52.bench-index-freeze)` → delta pass skipping cached `(page_sha, prompt_sha)` outputs + remaining 1× L40S baselines.
