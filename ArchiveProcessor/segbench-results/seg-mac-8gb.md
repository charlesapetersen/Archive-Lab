# W46.seg-mac-8gb — the 2B local segmenter beside the app on an 8 GB Mac

Measured 2026-12-21 on the 18 GB Apple M3 Pro (`macOS 27.2.1`, `mlx 0.32.4`, `mlx-vlm 0.7.4`, Python `3.12.13`) through Archive Processor's own managed worker (`ArchiveProcessor/macOS/Sources/ArchiveProcessor/LocalModels/LocalModelWorker.py`, `mx.set_cache_limit(128 MiB)` + `mx.clear_cache()` after every request) running the shipped 8-bit 2B segmenter (`charlesapetersen/archive-suite-seg-qwen3.5-2b-8bit`, revision `ef0333e7695c39cf810056c5b32f0aeceb2abe4e`, `model.safetensors` SHA-256 `0a2c345b730d52631624b52af8282277cb762289bd7cfe251c7d3a5ac4e3a4ee`, prompt `c3`, `max_tokens = 3000`, thinking off). Raw JSON: [`seg-mac-8gb.json`](seg-mac-8gb.json).

## Verdict

**Does not fit an 8 GB Mac beside Archive Processor.** Keep `seg-qwen3.5-2b-8bit` gated at `mac_gb: 16` (`manual` on 8 GB Macs in Settings, matching `MacLocalModelProfile`'s `< 16 GB` `.belowMinimum` gate).

- On a controlled three-window synthetic run (`1024 px`, 7 pages/window, ~250 words/page), the managed worker alone reached **5,164.7 MB decimal (4.81 GiB)** physical footprint (`ri_lifetime_max_phys_footprint`).
- On real 50-scan archival batches (18 segmentation windows through the same `LocalModelWorker.py`, [`processor-round5-memory.md`](processor-round5-memory.md)), the worker alone reached **5,779–6,070 MB decimal (5.38–5.65 GiB)**.
- Adding Archive Processor's own measured footprint (**195–352 MB** windowless during Boundaries, **217–248 MB** in interactive Segment & Tag / Label confirmation review windows in [`processor-interactive-memory.md`](processor-interactive-memory.md), and **731–855 MB** during earlier Reading/PDF stages) puts the combined app + worker footprint at **~5.4–6.4 GB decimal (5.0–5.9 GiB)** — before macOS itself (~2.0–2.5 GiB baseline for kernel, WindowServer, and system daemons) or any other open app.
- On an **8.00 GiB (8,590 MB decimal)** Apple silicon Mac, macOS Metal's default GPU working-set recommendation (`recommendedMaxWorkingSetSize`) is ~5.33 GiB (~5.73 GB decimal). While MLX GPU peak alone (`4.10–4.15 GiB`) stays under that GPU recommendation, the full managed worker's physical footprint (`5.38–5.65 GiB` on real 18-window batches) plus Archive Processor (`0.20–0.85 GiB`) and macOS baseline (`~2.0–2.5 GiB`) reaches **~7.0–8.4+ GiB** — leaving little headroom on an 8 GiB machine and justifying keeping the conservative `mac_gb: 16` gate (note: no physical 8 GB Mac was tested; Pass 26 qualification, 2026-12-21).
- Shrinking window thumbnails from `1024 px` to `768 px` saves only 164 MB of MLX peak (4,406.5 → 4,242.5 MB) and leaves whole-worker physical footprint at **5,051.3 MB (4.70 GiB)**, so image downsizing does not make 8 GB viable.

## Managed worker measurements (`seg_mac_8gb_probe.py`)

Each row is a fresh `LocalModelWorker.py` process under `ops/autonomous/heavy-run.py` (offline, synthetic archival pages, all replies valid JSON with `finish_reason = "stop"`). Decimal MB (`10^6` B) unless marked GiB (`2^30` B).

| Condition | Windows | Long edge | Words/page | Prompt tokens | Load s | Request s | Peak MLX MB (GiB) | Peak phys footprint MB (GiB) | Post-request phys MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `idle_loaded` | 0 | — | — | — | 2.78 | — | 2,662.8 (2.48) | 3,183.7 (2.97) | 3,169.1 |
| `win7_1024_notext` | 1 | 1024 px | 0 | 7,113 | 2.84 | 17.83 | 4,251.4 (3.96) | 4,793.7 (4.46) | 3,201.9 |
| `win7_1024_typical` | 1 | 1024 px | 250 | 8,904 | 4.03 | 18.62 | 4,406.5 (4.10) | 4,870.5 (4.54) | 3,316.6 |
| `win7_1024_dense` | 1 | 1024 px | 500 | 9,878 | 4.63 | 18.71 | 4,458.3 (4.15) | 4,883.7 (4.55) | 3,284.5 |
| `win7_1024_3windows` | 3 | 1024 px | 250 | 8,904–8,924 | 3.34 | 18.20 / 17.03 / 18.18 | 4,408.4 (4.11) | 5,164.7 (4.81) | 3,646.4 |
| `win7_768_typical` | 1 | 768 px | 250 | 6,552 | 2.77 | 14.20 | 4,242.5 (3.95) | 5,051.3 (4.70) | 3,566.0 |

Across the three consecutive windows in `win7_1024_3windows`, `mx.get_active_memory()` returned to **2,665.1 MB** after every window (`mx.clear_cache()` freed the per-window tensors), while the worker's macOS `ri_lifetime_max_phys_footprint` stepped from **4,820.1 MB** (window 1) to **5,163.9 MB** (window 2) and **5,164.7 MB** (window 3). System memory pressure stayed normal (`level 1`) with no swap growth on the 18 GB host.

## Reconciling `4.4 GB` vs `5.8–6.1 GB` vs `6.8 GB`

Previously, `settings-routes.json` carried the open caveat that `seg-students.md` reported `4.4 GB` while `local-seg-proof-runtime.json` reported `6.8 GB`. These measurements measure three distinct quantities and are consistent with one another:

| Metric | Measured figure | Source | What it includes |
|---|---:|---|---|
| MLX GPU allocation peak (`mx.get_peak_memory()`) | **4.41 GB** (4,406–4,458 MB; 4.10–4.15 GiB) | `seg-mac-8gb.json`, `seg-students.md` (4.4 GB) | MLX arrays only (weights + vision/KV activations); excludes Python, `transformers`, tokenizer, PIL, and Metal runtime overhead (~520 MB at idle). |
| Managed worker physical footprint (`ri_lifetime_max_phys_footprint`), synthetic 3-window | **5.16 GB** (5,165 MB; 4.81 GiB) | `seg-mac-8gb.json` (`LocalModelWorker.py`, 128 MiB cache cap) | Full worker process physical footprint (MLX + Python + Metal runtime) across 3 synthetic 7-page windows. |
| Managed worker physical footprint, real 18-window batch | **5.78–6.07 GB** (5,779–6,070 MB; 5.38–5.65 GiB) | `processor-round5-memory.md` (`LocalModelWorker.py`, 128 MiB cache cap) | Full worker process physical footprint across 18 real archival segmentation windows. |
| Summed app + external server + supervisor footprint | **6.68–6.77 GB** (6,681–6,774 MB; 6.22–6.31 GiB) | `local-seg-proof-runtime.json` (`mlx_vlm.server`, pre-cache-cap) | Summed footprint of `mlx_vlm.server` (without the 128 MiB cache cap) + Archive Processor app + Python supervisor on 21 real pages (8 windows). |

## How to repeat

```sh
PY="$HOME/Library/Application Support/ArchiveProcessor/Local Models/v1/env/bin/python"
python3 ops/autonomous/heavy-run.py run -- \
  "$PY" ArchiveProcessor/scripts/segbench/seg_mac_8gb_probe.py \
  --out ArchiveProcessor/segbench-results/seg-mac-8gb.json
```

## Measurement card

- **Truth.** None needed; this measures memory footprint, latency, and JSON validity, not segmentation accuracy.
- **Selection.** Synthetic 7-page windows at the app's shipped `1024 px` long edge and `c3` prompt (0, 250, and 500 words/page), plus a `768 px` sensitivity arm and a 3-window repeat, paired with the already-measured real-batch 18-window worker footprints (`processor-round5-memory.md`) and VM review-window footprints (`processor-interactive-memory.md`). No real corpus files were touched.
- **Comparison.** All six probe rows ran the same pinned model revision (`ef0333e7695c39cf810056c5b32f0aeceb2abe4e`), same `LocalModelWorker.py`, and same runtime (`mlx 0.32.4`, `mlx-vlm 0.7.4`) sequentially under `mac-heavy-lock` on the 18 GB M3 Pro.
- **Noise.** One run per probe condition. Multi-window physical footprint rose ~345 MB from window 1 to window 2–3 on synthetic pages and another ~600–900 MB on real 18-window batches (`processor-round5-memory.md`); the 8 GB conclusion does not depend on sub-500 MB differences because the worker alone already reaches 4.81–5.65 GiB before the app and macOS.
- **Scope.** No physical 8 GB Apple silicon Mac is in the lab; all runs executed on the 18 GB M3 Pro (`macOS 27.2.1`). Because measured worker + app physical footprint (5.0–5.9 GiB) plus macOS baseline (~2.0–2.5 GiB) totals ~7.0–8.4+ GiB on an 8.00 GiB machine (even though MLX GPU peak alone, 4.10–4.15 GiB, stays below the ~5.33 GiB Metal working-set recommendation), keeping the conservative `mac_gb: 16` gate is defensible without claiming a measured physical 8 GB OOM.
