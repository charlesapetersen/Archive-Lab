# 2026-12-25 — Score `a24564` (`mc163-indic-ocr-09b-r200-20261225b`, 36p) & requeue `mc162` (`mc164c`, `23321a`)

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab balance `2183.89 CU`, delta `0.15 CU` from `2184.04 CU` for `a24564`; `b873a5`/`mc162` delta `0.63 CU` from `2184.67 CU` to `2184.04 CU`; `0` active assignments at session start)
- **Job ID (`a24564`):** `20261225-083526467-W52.bench-lang-script-expand-a24564` (`rc=0`, Colab T4, `load 165.7 s`, `wall 121.9 s`, `36/36` pages, `0` error)

## Scored results (`mc163-indic-ocr-09b-r200-20261225b`, 36 pages across 3 strata)

Scored offline via `ArchiveProcessor/scripts/segbench/colab/ext_colab_score.py` (`torch-env/bin/python`, frozen manifest rows, image/truth/result SHA-256 verified):

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `N319` | 12 | 12/12 | 0 | 0 | **82.63%** (81.25%–84.00%) | **62.44%** (60.80%–64.05%) | 82.63% | Tier 1 |
| `N320` | 12 | 12/12 | 1 | 0 | **75.62%** (62.37%–83.05%) | **58.21%** (54.94%–61.49%) | 81.99% | Tier 2 |
| `N322` | 12 | 12/12 | 0 | 0 | **87.55%** (86.68%–88.45%) | **69.40%** (67.46%–71.46%) | 87.55% | Tier 2 |

## Measurement card

- [`ext-mc163-indic-ocr-09b-r200-20261225b.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc163-indic-ocr-09b-r200-20261225b.md) (`.json`)

## `mc162` (`b873a5`) recovery & requeue

- `20261225-082535571-W52.bench-lang-script-expand-b873a5` (`mc162-paddle-r100-auto-20261225`, 108p: `N303,N311,N312,N313,N315,N316,N317,N318`) finished `105/105` on Colab T4 (`rc=0`, `0.63 CU`), but the final download `colab exec --timeout 180` timed out before teardown (`run_status.json` left `RUNNING`, `67/108` OCR JSONs synced from periodic snapshot).
- Re-staged all 8 strata as `mc164c-paddle-r100-requeue-20261225` (`108p`, `92.6 MB`, `manifest_sha256: e06a3e85dc9fb8709900a7f29ced76a8384e838a9519e446bba3e358ff581f71`, pilots `N311:0`, `N312:0`, `N313:0`) and submitted as `20261225-092253776-W52.bench-lang-script-expand-23321a` (`p3`, `r100`, `T4:standard`, `--fallback-gpu L4`, `--upload-results --snapshot-interval-s 600 --max-wall-s 7200 --no-release`).

## Live Colab queue state after slice

- `0 running`, `4 queued`:
  - `23321a` (`mc164c-paddle-r100-requeue-20261225`, `r100`, `T4:standard`, fallback `L4`)
  - `330f96` (`mc137-bdrc-tibetan-ocr-r200-20261224`, `r200`, `L4`)
  - `668c61` (`n304-bandit-ocr-r200-20261225`, `r200`, `L4`)
  - `7b1bd2` (`mc161-urdu-nastaliq-r200-20261225`, `r200`, `L4`)
- `consolidate`: empty (`No small queued Colab packs eligible for consolidation.`).
