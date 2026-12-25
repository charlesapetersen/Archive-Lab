# 2026-12-25 — Score `1612aa` (`mc160-paddle-r100-auto-20261225`, 107p across 8 strata)

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab balance `2184.67 CU`, delta `0.91 CU` from `2185.58 CU`; `0` active assignments at finish)
- **Job ID:** `20261225-051708035-W52.bench-lang-script-expand-1612aa` (`rc=0`, Colab T4, `load 158.5 s`, `wall 1524.4 s`, `ok 51`, `cap 56`, `error 0`)

## Scored results (107 pages across 8 strata)

Scored offline via `ArchiveProcessor/scripts/segbench/colab/ext_colab_score.py` (`torch-env/bin/python`, frozen manifest rows, image/truth/result SHA-256 verified):

| Stratum | Pages | With text | Cap | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `N258` | 23 | 23/23 | 0 | **90.61%** (82.71%–96.47%) | **85.45%** (79.58%–89.19%) | 90.61% | Tier 2 |
| `N283` | 11 | 11/11 | 10 | **2.97%** (2.13%–3.85%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 1 |
| `N286` | 3 | 2/3 | 2 | **5.62%** (0.00%–15.46%) | **1.58%** (0.00%–4.75%) | 0.00% | Tier 1 |
| `N288` | 20 | 20/20 | 8 | **50.40%** (38.13%–63.10%) | **46.54%** (34.53%–58.32%) | 70.34% | Tier 1 |
| `N290` | 13 | 13/13 | 2 | **23.41%** (17.63%–28.13%) | **18.33%** (11.39%–25.06%) | 27.37% | Tier 2 |
| `N298` | 10 | 10/10 | 8 | **10.82%** (7.31%–15.33%) | **0.10%** (0.00%–0.23%) | 24.01% | Tier 2 |
| `N300` | 15 | 15/15 | 14 | **2.79%** (1.44%–4.86%) | **0.13%** (0.01%–0.34%) | 14.88% | Tier 2 |
| `N302` | 12 | 12/12 | 12 | **5.68%** (4.30%–6.79%) | **0.05%** (0.00%–0.12%) | 0.00% | Tier 2 |

## Measurement card

- [`ext-mc160-paddle-r100-auto-20261225.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc160-paddle-r100-auto-20261225.md) (`.json`)

## Live Colab queue state after scoring

- `1 running`: `330f96` (`mc137-bdrc-tibetan-ocr-r200-20261224`, retrying L4 allocation, attempt 7 on `warm-l4-558634`)
- `2 queued` (`r200`): `668c61` (`n304-bandit-ocr-r200-20261225`), `7b1bd2` (`mc161-urdu-nastaliq-r200-20261225`)
- `consolidate`: empty; `autoqueue` dry-run shows 2 ready `r100` `paddle-vl16` packs (`77p`, `93p`, left for `upkeep.sh` per 2026-12-23 rule).
