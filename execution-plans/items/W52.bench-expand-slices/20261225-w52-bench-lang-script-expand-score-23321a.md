# 2026-12-25 — Score `23321a` (`mc164c-paddle-r100-requeue-20261225`, 108p)

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab balance `2183.29 CU`, delta `0.60 CU` from `2183.89 CU` for `23321a`; `0.49 h` on T4)
- **Job ID (`23321a`):** `20261225-092253776-W52.bench-lang-script-expand-23321a` (`rc=0`, Colab T4, `load 156.5 s`, `wall 1233.8 s`, `105/105` remote pages completed, `116` files fetched, `0` error)

## Scored results (`mc164c-paddle-r100-requeue-20261225`, 108 pages across 8 strata)

Scored offline via `ArchiveProcessor/scripts/segbench/colab/ext_colab_score.py` (`torch-env/bin/python`, frozen manifest rows, image/truth/result SHA-256 verified, `extension-v1` profile, 10,000-iteration page bootstrap seed 52):

| Stratum | Lang / Script | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `N303` | Georgian (`Geor`) | 10 | 10/10 | 9 | 0 | **0.50%** (0.21%–0.82%) | **0.00%** (0.00%–0.00%) | 0.00% | Tier 2 |
| `N311` | Greek (`Grek`) | 12 | 12/12 | 12 | 0 | **17.30%** (13.63%–19.83%) | **3.09%** (1.86%–4.50%) | 0.00% | Tier 2 |
| `N312` | Greek (`Grek`) | 12 | 12/12 | 2 | 0 | **73.44%** (56.99%–87.96%) | **60.11%** (45.27%–73.35%) | 84.76% | Tier 1 |
| `N313` | Latin (`Latn`) | 12 | 12/12 | 4 | 0 | **16.98%** (6.63%–28.05%) | **2.46%** (0.27%–5.39%) | 24.73% | Tier 1 |
| `N315` | Greek, Ancient (`Grek`) | 18 | 18/18 | 3 | 0 | **4.69%** (2.87%–6.67%) | **0.00%** (0.00%–0.00%) | 5.52% | Tier 1 |
| `N316` | Greek, Ancient (`Grek`) | 20 | 20/20 | 1 | 0 | **4.00%** (3.39%–4.56%) | **0.00%** (0.00%–0.00%) | 4.21% | Tier 1 |
| `N317` | Russian (`Cyrl`) | 12 | 12/12 | 0 | 0 | **18.22%** (14.64%–24.26%) | **3.46%** (1.33%–6.51%) | 18.22% | Tier 2 |
| `N318` | Greek, 19c diary (`Grek`) | 12 | 12/12 | 12 | 0 | **3.67%** (2.65%–4.86%) | **0.71%** (0.50%–0.97%) | 0.00% | Tier 1 |

## Measurement card

- [`ext-mc164c-paddle-r100-requeue-20261225.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc164c-paddle-r100-requeue-20261225.md) (`.json`)
- Note: `N303`, `N311`, `N317` are Tier 2 (`external-human-unreviewed`); `N312`, `N313`, `N315`, `N316`, `N318` are Tier 1 (`external-human-verified`). Heavy 8192-token capping occurred on `N303` (9/10), `N311` (12/12), and `N318` (12/12).

## Live Colab queue state at slice end

- `3 running`: `330f96` (`mc137-bdrc-tibetan-ocr-r200-20261224`, `L4`), `1cdaa9` (`paddle-vl16`, `r100`, `183p`, `T4:standard`), `c0008e` (`n328-qari-r200-20261225b`, `qari-ocr-v03-2b`, `T4:high-mem` fallback `L4`).
- `4 queued`: `65f922` (`autoqueue r100`, `110p`, `paddle-vl16`), `668c61` (`n304-bandit-ocr-r200-20261225`, `L4`), `7b1bd2` (`mc161-urdu-nastaliq-r200-20261225`, `L4`), `97dd6f` (`n329-honkoku-ocr-r200-20261225b`, `honkoku-ocr`, `L4` fallback `T4:high-mem`).
- Note: `ArchiveOCRBench/rebuild_generated.py` refresh is left for the next rebuild slice.
