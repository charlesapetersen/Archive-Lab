# ArchiveOCR-Dev v1.0 vLLM Shakeout (`W52.bench-index-vllm-shakeout`, `I00a`)

Collected from Sherlock batch `20261223-223637` (`$AGENT_STATE/artifacts/index-vllm-shakeout-20261223-dev`), container `$SH_IMG` (`vllm-0.31.0-cu129.sif`), 6 pinned openly licensed `ArchiveOCR-Dev v1.0` images (1 per category). Full machine-readable record: [`vllm-shakeout-20261223-dev.json`](vllm-shakeout-20261223-dev.json).

## Completed Jobs (`sacct`)

| Job ID | Group | State | Elapsed | Resources |
| --- | --- | --- | --- | --- |
| `56919072` | `prepare` (CPU) | `COMPLETED` | `00:00:10` | `cpu=5,mem=32G,node=1` |
| `56919073` | `l40s-1x` (`gemma-4-12b-it`) | `COMPLETED` | `00:08:56` | `cpu=8,gres/gpu=1,mem=64G,node=1` |
| `56919694` | `h100-1x` (`mistral-small-3.2-24b`, `qwen3.6-35b-a3b-fp8`) | `COMPLETED` | `00:09:51` | `cpu=8,gres/gpu=1,mem=64G,node=1` |
| `57065823` | `h100-4x` (`gemma-4-31b-it`, `qwen3.5-122b-a10b-fp8`, `glm-4.6v-fp8`) | `COMPLETED` | `00:22:53` | `cpu=16,gres/gpu=4,mem=220G,node=1` |

Superseded jobs: `56851209` (synthetic-page `4× H100`, cancelled while pending), `56919074` (`cmd_run` missing `pack` arg, fixed in `b3847177c`, replaced by `56919694`), and `56919076` (collided on hardcoded localhost port `18000` with another server returning HTTP 404; preserved under `shakeout/collided-56919076/`, replaced by `57065823` using dynamic localhost ports).

## Candidate Results (Pinned Dev Pages, `max_model_len=16384`, `max_tokens=2048`)

All **6/6** candidates reached `server_ready` inside `$SH_IMG` (`vllm 0.31.0`).

| Model | Group / TP | Load (s) | Answered | Capped | Per-page latency (s) | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| `gemma-4-12b-it` | `l40s-1x` (`tp=1`) | 231.4 | 6/6 | 4/6 | 5.0–70.2 | Collapsed into `[illegible]` repetition loops on Cat 3 (224 `<th>`, 0 `<td>`), Cat 5, and Cat 6; capped on Cat 2/3/5/6 |
| `mistral-small-3.2-24b` | `h100-1x` (`tp=1`) | 115.8 | 6/6 | 2/6 | 2.4–37.4 | Capped at 2,048 on dense Cat 2 & Cat 3; Cat 3 emitted 23 `<tr>` / 200 `<td>` |
| `qwen3.6-35b-a3b-fp8` | `h100-1x` (`tp=1`) | 345.0 | 4/6 | 1/6 | 2.2–10.1 | HTTP 400 context overflow on Cat 1 (16,443 > 16,384) & Cat 2 (16,466 > 16,384); Cat 3 emitted 19 `<tr>` / 254 `<td>` |
| `gemma-4-31b-it` | `h100-4x` (`tp=4`) | 341.8 | 6/6 | 2/6 | 2.3–22.5 | Capped at 2,048 on dense Cat 2 & Cat 3; Cat 3 emitted 28 `<tr>` / 386 `<td>` |
| `qwen3.5-122b-a10b-fp8` | `h100-4x` (`tp=4`) | 725.1 | 4/6 | 1/6 | 2.2–12.0 | HTTP 400 context overflow on Cat 1 (16,443 > 16,384) & Cat 2 (16,466 > 16,384); Cat 3 emitted 20 `<tr>` / 232 `<td>` |
| `glm-4.6v-fp8` | `h100-4x` (`tp=4`) | 160.0 | 6/6 | 2/6 | 1.4–16.3 | Flags: `--enable-expert-parallel --mm-encoder-tp-mode data --reasoning-parser glm45`; Cat 3 emitted 10 `<tr>` / 156 `<td>` |

## Table-Mode Check (`3_tables_ledgers`, `AD075DP_D2M8_307_0018_right_page`, 1250×1936)

Every candidate hit `finish_reason=length` at `max_tokens=2048` (`has_html_table_closed=false` for all 6):

| Model | `<table` | `</table>` | `<tr>` | `<td>` | `<th>` | Output chars |
| --- | --- | --- | --- | --- | --- | --- |
| `gemma-4-12b-it` | yes | no | 2 | 0 | 224 | 6,158 |
| `gemma-4-31b-it` | yes | no | 28 | 386 | 26 | 5,779 |
| `glm-4.6v-fp8` | yes | no | 10 | 156 | 1 | 4,492 |
| `mistral-small-3.2-24b` | yes | no | 23 | 200 | 11 | 6,251 |
| `qwen3.5-122b-a10b-fp8` | yes | no | 20 | 232 | 16 | 4,039 |
| `qwen3.6-35b-a3b-fp8` | yes | no | 19 | 254 | 16 | 4,041 |

## Prompt-Token Scaling by Model Family

| Category | Page ID | Pixels | Gemma 4 | Mistral 3.2 | GLM-4.6V | Qwen 3.5 / 3.6 |
| --- | --- | --- | --- | --- | --- | --- |
| 1. Historical print | `506281272_0023` | 3560×5120 | 483 | 2,403 | 6,320 | **16,443 (400)** |
| 2. Degraded microfilm | `reichsanzeiger-1870_244_0431-left` | 4856×6584 | 489 | 2,513 | 6,307 | **16,466 (400)** |
| 3. Tables/ledgers | `AD075DP_D2M8_307_0018_right_page` | 1250×1936 | 622 | 2,382 | 3,454 | 2,707 |
| 4. Handwriting/cursive | `071_185_004` | 2731×4096 | 483 | 2,293 | 6,290 | 11,105 |
| 5. Paleography | `0001_94` | 3020×4390 | 483 | 2,348 | 6,320 | 13,103 |
| 6. Underrepresented | `s2js1_epic07_296` | 1880×3128 | 475 | 2,128 | 6,270 | 6,007 |

## Earlier Runs (Kept Separate)

- `index-vllm-shakeout-20261223` (first run): health checks only (`server_ready` for Gemma 4 12B, Mistral Small 3.2 24B, Qwen3.6 35B A3B FP8).
- `index-vllm-shakeout-20261223b` / `c` (rerun): synthetic-page serving checks (6/6 on Gemma 4 12B, Mistral 3.2 24B, Qwen3.6 35B A3B FP8; Gemma 4 31B failed on 1× H100 due to KV cache shortfall, resolved by moving to `tp=4`).

## Wave 1 Configuration Takeaways

1. **Raise `--max-model-len` to `32768`** for Qwen3.5/3.6 (and Wave 1a/1b generally) to accommodate high-MP archival scans (16,443–16,466 prompt tokens at 3560×5120 / 4856×6584).
2. **Raise `max_tokens` to `8192`** so dense microfilm pages and full HTML census tables can emit closing `</table>` without truncation.
3. **Allocate dynamic free localhost ports** per vLLM server (fixed for `57065823` and Wave 1b).
4. **Watch `gemma-4-12b-it` repetition loops** on dense/hard scans when scoring Wave 1a outputs (`~475–622` image tokens regardless of scan resolution).

All four Wave 1a/1b mitigations are already applied in `ArchiveProcessor/scripts/segbench/sherlock/index-eval/index_eval.py` (`b9f359ad0`).
