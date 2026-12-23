# Stage and queue Colab-lane packs for N115–N118 and L83; consolidate r100/r200

Checked `colab-job status --item W52.bench-lang-script-expand` (`0 running, 24 queued` — down from `76 queued` in `c4f423dd0`) and confirmed via `colab-job show` and [`W52.sherlock-weekly-vllm-batch.md`](../W52.sherlock-weekly-vllm-batch.md) that the missing `ovisocr3`, `lightonocr3-4b`, and `bandit-ocr` jobs were bulk-cancelled at `2026-12-22 20:41:15` PST when those vLLM families moved to Sherlock. Did **not** re-queue any `ovisocr3`, `lightonocr3-4b`, or `bandit-ocr` pack on Colab (including `N116` `ovisocr3` / `N118` `lightonocr3-4b` and the cancelled post-bundle `mc76..mc93` packs).

## Newly staged, submitted, and consolidated Colab-lane packs (124 new model-pages)

Built via `ext_colab_batch.py build` with SHA-256 verification against `manifest-ext-v1.jsonl` from the primary checkout (`/Users/cp1/Claude/Archive Suite`), using existing pinned `candidates.json` specs (`mc91-paddle-r100-20261222`, `n109-n112-calamari-r200-20261222b`, `mc94-qari-ms2800-r200-20261222`). Checked `N118` image dimensions (`max_dim=800`, 0 images `> 2800`).

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Manifest SHA-256 | Candidates SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| `l83-n117-paddle-r100-20261222b` | `paddle-vl16` | L83 (20), N117 (40) | 60 | 33,534,748 | T4 Standard | p3 r100 | `74c727` (replaced by `mc96`) | `18696bc738c901b1a326274e3010b473d8f5e55ad8ee3822049d0af2fc43389f` | `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14` |
| `n115-paddle-r100-20261222b` | `paddle-vl16` | N115 (20) | 20 | 8,294,858 | T4 Standard | p3 r100 | `20261222-210812298-W52.bench-lang-script-expand-557f60` | `58214d6f714b448f2247f5599ca299319e87c2396b2c9b73c67f7bc422f5ea74` | `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14` |
| `n116-calamari-r200-20261222b` | `coptic-all-calamari` | N116 (20) | 20 | 35,359,658 | T4 Standard | p3 r200 | `edbbd4` (replaced by `mc97`) | `f737dd23fab65a21db4a9b9a57ea81a26c4b08b615503510649016fc4027b838` | `f66d571f63e6565228163663976ed8af254a5bdae76513364f7d0788dc379918` |
| `n118-qari-r200-20261222b` | `qari-ocr-v03-2b` | N118 (24) | 24 | 3,073,781 | T4 High-RAM | p3 r200 | `20261222-210746848-W52.bench-lang-script-expand-bbf21a` | `326276cb044d93421aa4e4cf2ad4b4e78c18b4774d0e1055d3131167bb77bb73` | `e5b324fab6d494cb10d205ffddafbb0fa353687e1d76e31d713b4a6142b4e47b` |

Ran `ext_colab_batch.py consolidate --apply`, which atomically replaced 4 queued jobs with 2 consolidated packs:

| Consolidated Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Manifest SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- |
| `mc96-paddle-r100-20261222` | `paddle-vl16` | L78, L79, L80, L82, L83, N117 | 162 | 125,370,188 | T4 Standard | p3 r100 | `20261222-210757678-W52.bench-lang-script-expand-36751f` | `abe1377306bb0cfc6eb6da3650b0572a47a0968c1438d0a843c16339b8e91ee0` |
| `mc97-coptic-all-calam-r200-20261222` | `coptic-all-calamari` | N109, N112, N116 | 66 | 44,420,890 | T4 Standard | p3 r200 | `20261222-210758637-W52.bench-lang-script-expand-b49934` | `be414b7420c2c3dc70dbc9d2a429ac89abab2a30e4655f46767c00c2cb13c8a9` |

`N103` (`bdrc-tibetan-ocr`) remains `inflight: 1` (`b239-bdrc-tibetan-n103-20261221` under `W52.proc-local-compact-managed-ocr`). `N38` (`sinhala-pali-lightonocr-1b`) and `N40` (`qari-ocr-v03-2b`) remain on explicit `SPECIALIST_PILOT_HOLDS`.

Queue ended at **0 running / 26 queued** for `W52.bench-lang-script-expand` (non-Sherlock Colab lane only). No Colab CU spent during staging/submission; $0 API spend.
