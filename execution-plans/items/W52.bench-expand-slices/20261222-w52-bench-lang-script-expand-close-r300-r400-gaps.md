# Close remaining r300/r400 gaps and consolidate 2 Colab packs

Checked `colab-job status --item W52.bench-lang-script-expand` (`1 running`: `695550`, `66 queued`) and `ext_colab_batch.py plan --batches`.

## Staged and submitted packs (82 pages)

Every image and reference was SHA-256 verified against `manifest-ext-v1.jsonl` before staging. Reused the exact pinned `candidates.json` specs from `mc80` (`paddle-vl16`), `mc81` (`lightonocr3-4b`), and `mc82` (`ovisocr3`). Queued at priority 3 under the primary checkout (`cwd: /Users/cp1/Claude/Archive Suite`), covered by the standing 2026-10-25/11-29/12-13 authorizations confirmed on 2026-12-22.

| Pack | Strata | Pages | GPU / Shape | Priority / Rank | Job ID | Status |
| --- | --- | ---: | --- | --- | --- | --- |
| `l79-ovis-r300-20261222` | L79 | 20 | T4 High-RAM | p3 r300 | `20261222-195014742-W52.bench-lang-script-expand-059187` | queued |
| `n114-paddle-r400-20261222` | N114 | 20 | T4 Standard | p3 r400 | `20261222-195014805-W52.bench-lang-script-expand-315b53` | replaced by `mc84` |
| `l78-lighton-r400-20261222` | L78 | 22 | L4 | p3 r400 | `20261222-195014867-W52.bench-lang-script-expand-b5959b` | replaced by `mc85` |
| `l79-lighton-r400-20261222` | L79 | 20 | L4 | p3 r400 | `20261222-195035861-W52.bench-lang-script-expand-3002cb` | queued |

## Consolidation (`ext_colab_batch.py consolidate --apply`)

Atomically replaced 4 compatible queued jobs with 2 consolidated packs, saving 2 Colab cold-start/model-download cycles:

| Pack | Reader | Strata | Pages | Image Bytes | GPU / Shape | Priority / Rank | Job ID | Manifest SHA-256 |
| --- | --- | --- | ---: | ---: | --- | --- | --- | --- |
| `mc84-paddle-r400-20261222` | `paddle-vl16` | L59 (40), L66 (40), N89 (40), N114 (20) | 140 | 220,867,099 | T4 Standard | p3 r400 | `20261222-195017525-W52.bench-lang-script-expand-8e9e46` | `8d2555306ed3593eed969091a979160f945c2da39a6d394dd0b7c7fd3f82f8e7` |
| `mc85-lo-r400-20261222` | `lightonocr3-4b` | N83 (23), L76 (40), L78 (22) | 85 | 449,895,736 | L4 | p3 r400 | `20261222-195020302-W52.bench-lang-script-expand-a16563` | `d7299718f1c44fe4b0aff82f4ce2b01080807e8c71f6945cd54346b8996ef669` |

Queue moved from 1 running / 66 queued to 1 running / 68 queued. Zero Colab CU spent during staging/submission; $0 API spend.

## Remaining gaps visible in `ext_colab_batch.py plan --batches`

- `r100` / `r300` / `r400`: **none** across all 185 active extension strata (0-local: 11, 1-local: 51, 2-local: 64, 3+: 59).
- `r200` specialists (8 batches, 13 strata):
  - `qari-ocr-v03-2b` (`N59,N69,N40,N53,N8,N49,N52` 200p; `N54,N77,N74,N15,N48` 161p)
  - `honkoku-ocr` (`E13,E18,N7` 103p)
  - `coptic-all-calamari` (`N109,N112` 46p)
  - `surya-fidel-hhd-ethiopic` (`N14,N67,N41` 100p)
  - `urdu-nastaliq-qwen3vl-2b` (`N10` 40p)
  - `indic-ocr-09b` (`N110` 21p)
  - `sinhala-pali-lightonocr-1b` (`N38` 40p)
