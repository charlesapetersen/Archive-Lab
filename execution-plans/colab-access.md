# Google Colab GPU access (owner-authorized 2026-11-27)

<!-- plan-status: reference — standing access runbook for Colab work, not a staged plan (W52.ops-plan-completeness-guard) -->

Owner, 2026-11-27: future GPU benchmark packs may run on **Google Colab** under the owner's **Google AI Ultra** plan
(A100 80 GB / H100 80 GB / L4 24 GB + High-RAM + background execution), as an alternative to Sherlock's Slurm queue.
The [standing materials-access grant](../OWNER_AUTHORIZATIONS.md#archive-materials-access) covers private Colab and Drive staging for all Archive Suite materials, including new collections, labels and training packs. Stage them as needed without requesting access approval. The two original frozen benchmark sets are `public895` and `truth99`.

Use the owner’s personal Google account for Colab and private Drive, as recorded in the shared workspace guide.

## Rules (automated CLI execution — owner-authorized 2026-12-02, Option B)

- **Automated click-free execution via `google-colab-cli`.** Both interactive Gemini orchestration and unattended
  Agent Manager sessions may run Google Colab packs automatically using
  `ArchiveProcessor/scripts/segbench/colab/colab_cli_run.py` (`colab new` + `colab drivemount` + `colab upload` +
  `colab exec` + `colab download` + `colab stop` + `colab_pack.py fetch`), provided `cluster-reach.py check colab`
  (`colab usage`) passes. No browser clicks or download prompts are needed.
- **Same size-and-necessity discipline as Sherlock.** Before running a pack, write the size-and-necessity review in
  `execution-plans/items/<TAG>.md` and run `$0` dry-run checks. Always stop the Colab runtime (`colab stop`, enforced
  in `colab_cli_run.py`'s `finally:` block) when finished or on error so idle GPUs never burn compute units.
- **Auth expiry handling.** If `colab usage` fails (OAuth token expired), `cluster-reach.py` blocks `(cluster: colab)`
  items and `upkeep` writes a once-a-day `[Cluster login]` Daemon Report entry asking the owner to run `colab auth`
  in Terminal. Sherlock remains strictly `PREP_ONLY` (never contacted by unattended sessions).
- **Exact comparability.** `datasets/public895/` and `datasets/truth99/` on Google Drive hold the exact SHA-256-verified
  JPEG bytes from `open-sweep-20261019` and `truth96-20261020`, and `run_pack.ipynb` invokes the same `family_run.py` /
  `boxes_run.py` runner with the same 3-page pilot gate, greedy decoding, context limits, and per-page resume-safe JSONL
  writes.
- **Keep weights off Drive.** `HF_HOME` and `XDG_CACHE_HOME` live on Colab's fast local NVMe (`/content/hf`), never on
  Google Drive. Only manifests, pack configs, and results live on Drive.
- **Slicing & interrupt-safe resume (owner, 2026-12-16).** Every new Colab runtime pays ~2–5 minutes of cold-start
  overhead (boot, Drive mount, `pip install`, and downloading model weights to `/content/hf`), so never chop packs into
  tiny sub-5-minute slices. Instead:
  - **Training and multi-hour packs (>45–60 min):** Always structure as **15–45 minute slices** with checkpoint/resume
    (`resume.pt` / `PAUSED_SLICE`) between slices so Travel mode or a disconnect loses at most one in-flight slice.
  - **OCR / VLM benchmark packs:** Rely on **per-page resume-safe JSONL** written straight to Drive, sized into
    **15–60 minute batches** to amortize cold-start while keeping interruption blast radius small.
  - **Travel-mode teardown contract:** When the owner enables Travel mode, Agent Manager sends `SIGTERM` immediately
    and waits up to **120 s** before `SIGKILL` (`colab_cli_run.py` converts `SIGTERM` to `KeyboardInterrupt`, downloads
    partial results + `resume.pt`, and calls `colab stop`). Keep all new Colab runners checkpoint- and resume-safe under
    that contract (and use **Drain for travel** / `manager.py drive-out` when letting running slices finish naturally).
- **20x plan capacity & expiry (owner, 2026-12-16):** Upgraded to the full 20x Google AI Ultra plan (~2,529 compute units live on 2026-12-16; **2,000 new units expiring January 15, 2027**). All five GPU tiers are eligible (`["H100", "G4", "A100", "L4", "T4"]`, plus TPUs `V6E1`/`V5E1`). Empirical 20x concurrency test (2026-12-16): Colab enforces **one active session per `(GPU, machine shape)` pair** — `T4 Standard` (`--no-high-mem`) allocated alongside `T4 High-RAM` + `L4 Standard`, while a 2nd `L4 Standard` and 2nd `T4 High-RAM` returned `412 Precondition Failed`. Agent Manager's detached Colab lane (`Agent Manager/bin/colab-job`, `colab.max_running: 6` in `projects.json`) tracks concurrency and fast-fail backoff **per `(GPU, shape)` slot** (keeping global backoff only for auth failures), so `T4:standard`, `T4:high-mem`, `L4`, `G4`, `A100`, and `H100` can run concurrently without one congested GPU stalling the others. Continue offloading heavy GPU/Torch/vLLM sweeps, training, and evaluations to Colab so this Mac's `heavy-lock` focuses on Mac-only work (Xcode builds, off-screen Tart VM GUI checks, Apple Silicon/Core ML/MLX parity, and host memory checks).
- **GPU & model selection (Google AI Ultra 20x — breadth over depth; laptop-sized models first, updated 2026-12-16):**
  - **Default to laptop-sized open models (`<= 8B–9B`, ~8–16 GB RAM class)** and compact script/language/genre specialists for `W52.bench-lang-script-expand` (and its split sub-tracks). Very few historians own 32–64 GB computers; defer `26B–27B+` models and datacenter-only models for now.
  - **Exceptions for larger models (`> 9B`):** (1) **the owner's 96 pages** — larger models are fine there when there is reason to believe they may beat the currently recommended models; (2) **sweep-promoted models** — larger models may be tried when a model sweep surfaces a strong candidate worth testing.
  - **`A100` / `G4` 1-week trial for `W52.bench-lang-script-expand` (owner, 2026-12-17 → 2026-12-24):** Supersedes the earlier 2026-12-17 `L4`/`T4`-only restriction. Because `A100`/`G4` availability is transient and `L4`-only burn (`2.39–2.73 CU/hr`) is below the `3.51 CU/hr` pace needed to exhaust the `~2,448 CU` balance by `2027-01-15`, **`A100` and `G4` are authorized alongside `L4`, `T4` High-RAM, and `T4` Standard** for packed `<= 8B–9B` batches on `W52.bench-lang-script-expand` (keeping the `350 CU` reserve floor and P1/P2 priority intact; `H100` remains unentitled). In practice, `0/22` `A100`/`G4` attempts allocated from `2026-12-17` through `2026-12-19`, so `L4`, `T4` High-RAM, and `T4` Standard carry the steady load (`6.22 CU/hr` combined) until `2026-12-24` review (`W52.ops-colab-a100-g4-trial-review-20261224`). Batch **4–6 same-tier strata (~160–220 pages, ~25–45 min, <= 450 MB)** per pack (using `ext_colab_batch.py plan --batches` and automatic consolidation via `ext_colab_batch.py consolidate --apply`, which also runs automatically in `ops/agent/upkeep.sh`) and reuse warm Colab sessions across consecutive same-slot jobs rather than launching dozens of tiny 40-page VMs. Verified T4-compatible `L4` specialists (`urdu-nastaliq-qwen3vl-2b`, `surya-fidel-hhd-ethiopic`, `sinhala-pali-lightonocr-1b`, `honkoku-ocr`) are marked in `ext_colab_batch.py` (`SPECIALIST_FALLBACK_GPU`) for T4 High-RAM fallback once `colab-job --fallback-gpu` is active (keep `LightOnOCR-3-4B` and `bandit-ocr` L4-only). Never burn units merely to burn units.
  - **`A100` / `G4` allocation strategy (`W52.ops-colab-g4-a100-alloc-strategy`, 2026-12-19):** Flat 2-minute polling (~22 requests / 45 min) risks triggering Colab account cooldowns on scarce GPUs without improving capacity odds. `colab_cli_run.py` now keeps **flat 120 s polling unchanged for `L4`/`T4`/CPU** (no reduction in concurrent `L4`/`T4` usage), while scarce GPUs (`A100`, `G4`, `H100`) use:
    - **Adaptive backoff:** escalating `180 → 300 → 480 → 600 → 900 s` (~6 attempts in 45 min instead of ~22) with `±15%` jitter (`COLAB_ALLOC_JITTER`, `COLAB_SCARCE_ALLOC_RETRY_S` to extend the default 45-min window; note Agent Manager's `colab-job` outer cap is `ALLOC_MAX_DURATION_S = 3600` unless `--max-wall-s` is raised).
    - **Fast transport retries:** pure network errors (`SSLError`, `RemoteDisconnected`, etc.) retry in `60 s` without advancing the capacity backoff step.
    - **Phantom-session check:** on `precondition failed`, runs `colab sessions` and stops **only** an exact match for the caller's own session name; other active `L4`/`T4` sessions are logged and never touched.
    - **Off-peak scheduling hint:** during US daytime peak hours (`08:00–20:00 PT`), logs a non-blocking hint suggesting off-peak windows (`00:00–07:00 PT` / `08:00–15:00 UTC`).
  - `T4` (16 GB, float16 only; measured `1.32 CU/hr` Standard, `2.17 CU/hr` High-RAM): `<= 3B` models (`PaddleOCR-VL-1.6`, `Qari-OCR-2B`, `OvisOCR3` FP16, `CHURRO-3B`, compact script specialists); keeps conservative `max_num_seqs` (`3–8`) and `chunk=32`.
  - `L4` (24 GB, BF16; measured `2.73 CU/hr`; single shape): `4B–9B` OCR/VLM models and LoRA fine-tuning (`W52.note-link-colab-1a1-and-1b`, `LightOnOCR-3-4B`, `OvisOCR3`, `Qwen3-VL-8B`, `GLM-OCR`, `Gemma 3`); `family_run.py` auto-scales `max_num_seqs` (`16–24` unless `max_num_seqs_fixed: true`), `gpu_memory_utilization=0.90`, and `chunk<=48`. Prefer **multi-model packs** (2–3 core readers sharing one image upload) when strata need multiple readers on L4.
  - `G4` / `A100` (BF16, 80–96 GB): authorized for `W52.bench-lang-script-expand` packed `<= 8B–9B` batches during the `2026-12-17 → 2026-12-24` trial, plus finite fine-tune items that genuinely need `> 24 GB` VRAM or the two `> 9B` exceptions above. **Never send small 1-model packs to `A100`/`G4`** — feed them large multi-model sweeps (`500–1,000+` pages across 2–3 models in one `candidates.json` pack) or heavy fine-tunes/teacher runs; `family_run.py` automatically scales up to `max_num_seqs=32–64` (unless `max_num_seqs_fixed: true`) and `chunk<=64` on `>= 70 GiB` GPUs to better amortize setup overhead.

## Tooling & tests

- `ArchiveProcessor/scripts/segbench/colab/colab_pack.py` — `stage-datasets`, `pack`, `fetch`.
- `ArchiveProcessor/scripts/segbench/colab/colab_cli_run.py` — click-free `google-colab-cli` orchestrator (`check`, `run`, `upload`, `download`).
- `ArchiveProcessor/scripts/segbench/colab/run_pack_remote.py` — remote runner script invoked by `colab_cli_run.py` via `colab exec`.
- `ArchiveProcessor/scripts/segbench/colab/run_pack.ipynb` — interactive browser fallback notebook.
- `ArchiveProcessor/scripts/segbench/colab/test_colab_pack.py` & `test_colab_cli_run.py` — `$0` unit tests.
