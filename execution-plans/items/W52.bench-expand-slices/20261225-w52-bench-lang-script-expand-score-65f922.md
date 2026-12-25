# 2026-12-25 — Score `65f922` (`mc168-paddle-r100-auto-20261225`, 110p)

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab balance `2182.46 CU`, delta `0.22 CU` from `2182.68 CU` for `65f922`; `0.119 h` on T4 `warm-t4-standard-87ee28`)
- **Job ID (`65f922`):** `20261225-095108726-W52.bench-lang-script-expand-65f922` (`rc=0`, Colab T4, `load 121.7 s`, `wall 229.1 s`, `110/110` verified images, `118` files fetched, `ok: 109`, `cap: 1`, `error: 0`)

## Scored results (`mc168-paddle-r100-auto-20261225`, 110 pages across 8 strata)

Scored offline via `ArchiveProcessor/scripts/segbench/colab/ext_colab_score.py` (`torch-env/bin/python`, frozen manifest rows, image/truth/result SHA-256 verified, `extension-v1` profile, 10,000-iteration page bootstrap seed 52):

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `L178` | 15 | 15/15 | 0 | 0 | **89.07%** (88.36%–89.83%) | **72.61%** (70.17%–74.83%) | 89.07% | Tier 2 |
| `L179` | 12 | 12/12 | 1 | 0 | **50.55%** (36.28%–65.01%) | **75.11%** (60.94%–85.12%) | 54.78% | Tier 1 |
| `L180` | 22 | 22/22 | 0 | 0 | **94.45%** (93.56%–95.18%) | **91.13%** (89.99%–92.27%) | 94.45% | Tier 2 |
| `L181` | 15 | 15/15 | 0 | 0 | **94.90%** (94.09%–95.65%) | **87.49%** (85.22%–89.75%) | 94.90% | Tier 1 |
| `L182` | 11 | 11/11 | 0 | 0 | **87.10%** (73.67%–96.40%) | **91.15%** (88.15%–93.67%) | 87.10% | Tier 2 |
| `L183` | 13 | 13/13 | 0 | 0 | **96.64%** (95.57%–97.58%) | **91.48%** (89.43%–93.44%) | 96.64% | Tier 2 |
| `L184` | 12 | 12/12 | 0 | 0 | **95.42%** (94.36%–96.36%) | **90.77%** (88.25%–92.83%) | 95.42% | Tier 2 |
| `L185` | 10 | 10/10 | 0 | 0 | **97.30%** (96.45%–97.99%) | **93.28%** (91.97%–94.62%) | 97.30% | Tier 2 |

## Measurement card

- [`ext-mc168-paddle-r100-auto-20261225.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc168-paddle-r100-auto-20261225.md) (`.json`)
- Strongest reads: `L185` (`97.30%` NES, `93.28%` WF1), `L183` (`96.64%` NES, `91.48%` WF1), `L184` (`95.42%` NES, `90.77%` WF1), `L181` (`94.90%` NES, Tier 1), `L180` (`94.45%` NES, `91.13%` WF1), `L178` (`89.07%` NES), `L182` (`87.10%` NES, `91.15%` WF1).
- Only 1 page hit the 8192-token cap (`L179`, Tier 1: `50.55%` NES, `54.78%` non-cap NES, `75.11%` WF1).

## Live Colab queue state at slice end

- `1 running`: `c0008e` (`n328-qari-r200-20261225b`, `qari-ocr-v03-2b`, `T4:high-mem` fallback `L4`).
- `4 queued`: `330f96` (`mc137-bdrc-tibetan-ocr-r200-20261224`, `L4`), `668c61` (`n304-bandit-ocr-r200-20261225`, `L4`), `7b1bd2` (`mc161-urdu-nastaliq-r200-20261225`, `L4`), `97dd6f` (`n329-honkoku-ocr-r200-20261225b`, `honkoku-ocr`, `L4` fallback `T4:high-mem`).
