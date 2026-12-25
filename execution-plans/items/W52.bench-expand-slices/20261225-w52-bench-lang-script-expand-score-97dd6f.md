# 2026-12-25 — Score `97dd6f` (`n329-honkoku-ocr-r200-20261225b`, 12p `honkoku-ocr`)

- **Date:** 2026-12-25
- **Cost:** `$0` (Colab balance `2182.17 CU`, account delta `0.04 CU` from `2182.21 CU` for `97dd6f`; `0.087 h` on `T4:high-mem` fallback from `L4`)
- **Job ID (`97dd6f`):** `20261225-095641296-W52.bench-lang-script-expand-97dd6f` (`rc=0`, Colab `T4:high-mem`, `load 28.37 s`, `wall 241.675 s`, `12/12` verified images, `15` new files fetched, `ok: 12`, `cap: 0`, `error: 0`, `pilot_passed: 3`)

## Scored results (`n329-honkoku-ocr-r200-20261225b`, 12 pages across 1 stratum)

Scored offline via `ArchiveProcessor/scripts/segbench/colab/ext_colab_score.py` (`torch-env/bin/python`, frozen manifest rows, image/truth/result SHA-256 verified, `extension-v1` profile, 10,000-iteration page bootstrap seed 52):

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `N329` | 12 | 12/12 | 0 | 0 | **18.21%** (11.42%–29.29%) | **81.90%** (72.62%–89.74%) | 18.21% | Tier 1 |

## Measurement card

- [`ext-n329-honkoku-ocr-r200-20261225b.md`](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-n329-honkoku-ocr-r200-20261225b.md) (`.json`)
- Strong bag-of-words recall (`81.90%` Word F1, `21,375` read chars vs `24,159` truth chars) alongside low strict NES (`18.21%`, median `13.53%`), characteristic of reading-order divergence on Tohoku mixed vertical+horizontal Japanese layouts with `honkoku-rtmdet-lines`.
- Zero 8192-token caps, zero errors.

## Live Colab queue state at slice end

- `2 running`: `330f96` (`mc137-bdrc-tibetan-ocr-r200-20261224`, `L4`), `f6749a` (`n331-honkoku-ocr-r200-20261225b`, `T4:high-mem` fallback from `L4`).
- `3 queued`: `668c61` (`n304-bandit-ocr-r200-20261225`, `L4`), `7b1bd2` (`mc161-urdu-nastaliq-r200-20261225`, `L4`), `64dcd1` (`mc169-qari-ocr-v03-2b-r200-20261225`, `T4:high-mem` fallback `L4`).
