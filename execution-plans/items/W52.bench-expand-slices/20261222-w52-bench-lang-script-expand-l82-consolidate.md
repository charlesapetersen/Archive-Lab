# Stage and queue L82 core-3 Colab packs and consolidate 3 batches

Checked `colab-job status --item W52.bench-lang-script-expand` (`1 running`: `695550`, `70 queued`), `ext_colab_batch.py consolidate` (no eligible small queued packs), and `ext_colab_batch.py plan --batches` (one new `r100` gap from newly frozen `L82` *Gazzetta Musicale di Milano* (1842), plus 6 existing `r200` specialist batches).

Confirmed recovered worktree ref `2cede79ef` (`wt/w52-spec-20261220-115715`) remains superseded on `origin/main` (`ArchiveProcessor/scripts/segbench/colab/peft_vlm_ocr_ext_run.py` is already present).

## Staged and submitted packs (L82, 60 model-pages)

Built via `ext_colab_batch.py build` with SHA-256 verification against `manifest-ext-v1.jsonl` (images from `~/Models/archive-suite/bench-corpus/extension-v1/kept/L82/`, reusing the exact pinned `candidates.json` specs: `core-paddle-vl16.candidates.json` `fb0e9c8f…`, `b1s-ov.candidates.json` `f770d3da…`, `b1s-lo.candidates.json` `0fa67b46…`). Pilots: `L82:0` (`gmm1842-p225`), `L82:10` (`gmm1842-p010`), `L82:19` (`gmm1842-p124`). Queued at priority 3 under the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`):

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Status | Manifest SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `l82-paddle-r100-20261222b` | `paddle-vl16` | L82 (20) | 20 | 44,363,615 | T4 Standard | p3 r100 | `20261222-201009774-W52.bench-lang-script-expand-9f682d` | replaced by `mc91` | `6ac71afe07618ccb277a15850190df97abcd954be5a13520418351b18dcc1563` |
| `l82-ovis-r300-20261222b` | `ovisocr3` | L82 (20) | 20 | 44,363,615 | T4 High-RAM | p3 r300 | `20261222-201009833-W52.bench-lang-script-expand-93f71d` | replaced by `mc92` | `6ac71afe07618ccb277a15850190df97abcd954be5a13520418351b18dcc1563` |
| `l82-lighton-r400-20261222b` | `lightonocr3-4b` | L82 (20) | 20 | 44,363,615 | L4 | p3 r400 | `20261222-201009992-W52.bench-lang-script-expand-f2b735` | replaced by `mc93` | `6ac71afe07618ccb277a15850190df97abcd954be5a13520418351b18dcc1563` |

## Consolidation (`ext_colab_batch.py consolidate --apply`)

Atomically replaced 6 compatible queued jobs with 3 consolidated packs, keeping the queue at **1 running / 70 queued** and saving 3 Colab cold-start/model-download cycles:

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Replaces | Manifest SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `mc91-paddle-r100-20261222` | `paddle-vl16` | L78 (22), L79 (20), L80 (40), L82 (20) | 102 | 91,835,440 | T4 Standard | p3 r100 | `20261222-201017159-W52.bench-lang-script-expand-346c55` | `376ce4`, `9f682d` | `70c2f7b9c9c087dcf4166001d5cd31ddd669c6ffcb274aac8a88554effa47c14` |
| `mc92-ov-r300-20261222` | `ovisocr3` | L79 (20), L80 (40), L82 (20) | 80 | 88,301,360 | T4 High-RAM | p3 r300 | `20261222-201018309-W52.bench-lang-script-expand-89be71` | `8053f2`, `93f71d` | `54b00583910c7252e2c22783b2d8d09dc9890fc17550195b48bd18e81c83692f` |
| `mc93-lo-r400-20261222` | `lightonocr3-4b` | L79 (20), L82 (20) | 40 | 86,056,917 | L4 | p3 r400 | `20261222-201019113-W52.bench-lang-script-expand-4c6714` | `3002cb`, `f2b735` | `4ce5b07bd65931e49ffe45ba32eaa69914625c8d97ed74d5e3677f1ed6666136` |

## Remaining gaps in `ext_colab_batch.py plan --batches`

- `r100` / `r300` / `r400`: **none** across all **188** active extension strata (`0-local: 14`, `1-local: 51`, `2-local: 64`, `3+: 59`).
- `r200` specialists (6 batches, unchanged): `qari-ocr-v03-2b` (`N59,N69,N40,N53,N8,N49,N52` 200p; `N54,N77,N74,N15,N48` 161p), `honkoku-ocr` (`E13,E18,N7` 103p), `surya-fidel-hhd-ethiopic` (`N14,N67,N41` 100p), `urdu-nastaliq-qwen3vl-2b` (`N10` 40p), and `sinhala-pali-lightonocr-1b` (`N38` 40p) — previously staged locally; audit against Drive before resubmitting.

Zero Colab CU spent during staging/submission; $0 API spend; 0 subscription OCR calls; 0 heavy-lock use. Standing item stays open.
