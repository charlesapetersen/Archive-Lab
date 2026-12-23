# Stage rank-100/rank-300 gaps and consolidate compatible Colab packs

Checked `colab-job status --item W52.bench-lang-script-expand` (`1 running`: `695550` `l75-n107-n110-lighton-r100-20261222` on warm L4, `61 queued`). Verified that the recovered worktree commit `2cede79ef` (`wt/w52-spec-20261220-115715`) is superseded on `origin/main` (`peft_vlm_ocr_ext_run.py`, `surya_ocr_ext_run.py`, `honkoku_ocr_ext_run.py`, and `calamari_ocr_ext_run.py` are all already present on `origin/main`).

## Staged and submitted packs (277 pages)

Every image and reference was SHA-256 verified against `manifest-ext-v1.jsonl` before staging. Queued at priority 3 under the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`), covered by the standing 2026-10-25/11-29/12-13 authorizations confirmed on 2026-12-22.

| Pack | Strata | Pages | GPU / Shape | Priority / Rank | Job ID | Status |
| --- | --- | ---: | --- | --- | --- | --- |
| `n114-ovis-r100-20261222b` | N114 | 20 | T4 High-RAM | p3 r100 | `20261222-194252363-W52.bench-lang-script-expand-88fb19` | replaced by `mc76` |
| `l78-paddle-r100-20261222` | L78 | 22 | T4 Standard | p3 r100 | `20261222-194252434-W52.bench-lang-script-expand-e0515a` | queued |
| `l73-n106-l76-ovis-r300-20261222` | L73, N106, L76 | 114 | T4 High-RAM | p3 r300 | `20261222-194252556-W52.bench-lang-script-expand-f9221f` | replaced by `mc79` |
| `n109-l74-n105-lighton-r300-20261222` | N109, L74, N105 | 87 | L4 | p3 r300 | `20261222-194252623-W52.bench-lang-script-expand-d1aae4` | replaced by `mc77` |
| `n113-paddle-r300-20261222` | N113 | 34 | T4 Standard | p3 r300 | `20261222-194252696-W52.bench-lang-script-expand-835684` | replaced by `mc78` |

## Consolidation (`ext_colab_batch.py consolidate --apply`)

Atomically replaced 8 compatible queued jobs with 4 consolidated packs, saving 4 Colab cold-start/model-download cycles:

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Manifest SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- |
| `mc76-ov-r100-20261222` | `ovisocr3` | L74 (40), N113 (34), N114 (20) | 94 | 27,177,014 | T4 High-RAM | p3 r100 | `20261222-194306024-W52.bench-lang-script-expand-c918b5` | `33861186cfa69203c7e477d87c7f9caa88f774e6b8061b8dedea48aec6984e5a` |
| `mc77-lo-r300-20261222` | `lightonocr3-4b` | L66 (40), N52 (40), N61 (21), N101 (21), N109 (25), L74 (40), N105 (22) | 209 | 177,161,169 | L4 | p3 r300 | `20261222-194308773-W52.bench-lang-script-expand-f2994e` | `b2dc8a07024e1f173e97827b90f7de8c38baa2347ce1ec533036cada70c49264` |
| `mc78-paddle-r300-20261222` | `paddle-vl16` | N100 (40), N113 (34) | 74 | 15,038,659 | T4 Standard | p3 r300 | `20261222-194309861-W52.bench-lang-script-expand-cce21c` | `4c7f3207665d24e0777feec30b4e8a5a723cdf91bb39f1aea92723c40d1c12fe` |
| `mc79-ov-r300-20261222` | `ovisocr3` | L59 (40), L73 (34), N106 (40), L76 (40) | 154 | 429,173,036 | T4 High-RAM | p3 r300 | `20261222-194312428-W52.bench-lang-script-expand-6510cf` | `9c1e9e0f3ce7e15ed42858f13b996755628de1526d416e9418f725e9b0278bad` |

Queue moved from 1 running / 61 queued to 1 running / 62 queued. Zero Colab CU spent during staging/submission; $0 API spend.

## Next gaps visible in `ext_colab_batch.py plan --batches`

- `r100`: `L79` (`paddle-vl16`, T4 Standard, 20p)
- `r300`: `N114` (`lightonocr3-4b`, L4, 20p), `L78` (`ovisocr3`, T4 High-RAM, 22p)
- `r400`: `lightonocr3-4b` (228p), `paddle-vl16` (366p), `ovisocr3` (47p)
