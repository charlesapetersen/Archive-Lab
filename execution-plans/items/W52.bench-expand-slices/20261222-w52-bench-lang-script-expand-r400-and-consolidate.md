# Stage r100/r300/r400 gaps and consolidate 4 Colab packs

Checked `colab-job status --item W52.bench-lang-script-expand` (`1 running`: `695550`, `62 queued`) and `ext_colab_batch.py plan --batches`.

## Staged and submitted packs (703 pages)

Every image and reference was SHA-256 verified against `manifest-ext-v1.jsonl` before staging. Queued at priority 3 under the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`), covered by the standing 2026-10-25/11-29/12-13 authorizations confirmed on 2026-12-22.

| Pack | Strata | Pages | GPU / Shape | Priority / Rank | Job ID | Status |
| --- | --- | ---: | --- | --- | --- | --- |
| `l79-paddle-r100-20261222b` | L79 | 20 | T4 Standard | p3 r100 | `20261222-194604246-W52.bench-lang-script-expand-058b27` | replaced by `mc80` |
| `n114-lighton-r300-20261222` | N114 | 20 | L4 | p3 r300 | `20261222-194604305-W52.bench-lang-script-expand-300740` | replaced by `mc81` |
| `l78-ovis-r300-20261222` | L78 | 22 | T4 High-RAM | p3 r300 | `20261222-194604418-W52.bench-lang-script-expand-2f5a66` | replaced by `mc82` |
| `l73-n106-n108-n111-n113-lighton-r400-20261222` | L73, N106, N108, N111, N113 | 188 | L4 | p3 r400 | `20261222-194633055-W52.bench-lang-script-expand-350a15` | queued |
| `l76-lighton-r400-20261222` | L76 | 40 | L4 | p3 r400 | `20261222-194633114-W52.bench-lang-script-expand-fa0f6b` | replaced by `mc83` |
| `l75-l77-n103-n112-l17-n107-n110-n30-paddle-r400-20261222` | L75, L77, N103, N112, L17, N107, N110, N30 | 212 | T4 Standard | p3 r400 | `20261222-194633172-W52.bench-lang-script-expand-ec2689` | queued |
| `n32-n91-l72-l74-paddle-r400-20261222` | N32, N91, L72, L74 | 154 | T4 Standard | p3 r400 | `20261222-194633235-W52.bench-lang-script-expand-eb7405` | queued |
| `n109-n105-ovis-r400-20261222` | N109, N105 | 47 | T4 High-RAM | p3 r400 | `20261222-194633298-W52.bench-lang-script-expand-d8e9e3` | queued |

## Consolidation (`ext_colab_batch.py consolidate --apply`)

Atomically replaced 8 compatible queued jobs with 4 consolidated packs, saving 4 Colab cold-start/model-download cycles:

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Manifest SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- |
| `mc80-paddle-r100-20261222` | `paddle-vl16` | L78 (22), L79 (20) | 42 | 45,227,382 | T4 Standard | p3 r100 | `20261222-194649683-W52.bench-lang-script-expand-d3062b` | `d7ca4193d26c98c613b970ba3d54bf5b54308ab179d4cde4a66c7dd284870613` |
| `mc81-lo-r300-20261222` | `lightonocr3-4b` | N68 (40), N75 (40), N76 (20), N79 (40), N114 (20) | 160 | 350,740,722 | L4 | p3 r300 | `20261222-194651968-W52.bench-lang-script-expand-aa4719` | `925c7304702235845f935ec5b5817bf64a4741eb22886f6efdd6219aec69fff3` |
| `mc82-ov-r300-20261222` | `ovisocr3` | L59 (40), L73 (34), N106 (40), L76 (40), L78 (22) | 176 | 432,707,116 | T4 High-RAM | p3 r300 | `20261222-194654834-W52.bench-lang-script-expand-f10faf` | `4721452f52486ee1a05c8520464d22224bfa3608a5c29178d60fae7c98c90925` |
| `mc83-lo-r400-20261222` | `lightonocr3-4b` | N83 (23), L76 (40) | 63 | 446,361,656 | L4 | p3 r400 | `20261222-194656784-W52.bench-lang-script-expand-65967b` | `32efffce329dc1960ce7aa24d03a994fc52a260f21932c0c2e81b1115cb197c0` |

Queue moved from 1 running / 62 queued to 1 running / 66 queued. Zero Colab CU spent during staging/submission; $0 API spend.

## Next gaps visible in `ext_colab_batch.py plan --batches`

- `r300`: `L79` (`ovisocr3`, T4 High-RAM, 20p)
- `r400`: `N114` (`paddle-vl16`, T4 Standard, 20p), `L78` (`lightonocr3-4b`, L4, 22p)
- `r200` specialists: `qari-ocr-v03-2b` (361p), `honkoku-ocr` (103p), `coptic-all-calamari` (46p), `surya-fidel-hhd-ethiopic` (100p), `urdu-nastaliq-qwen3vl-2b` (40p), `indic-ocr-09b` (21p), `sinhala-pali-lightonocr-1b` (40p)
