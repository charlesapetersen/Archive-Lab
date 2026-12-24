# Resubmit r100 PaddleOCR batch and score Coptic Calamari strata

1. **Resubmitted lost `r100` PaddleOCR batch on T4:** Job `20261223-095001936-W52.bench-lang-script-expand-232a1a` (`l117-n159-paddle-r100-20261223c`, 164 frozen images across `L117, N153, N156, N159, L127, L120, N151, N157, L125`) failed with `rc=lost` after falling back to L4 (`Allocation refused`). With no `r100` jobs queued, resubmitted the existing hash-verified pack on `--gpu T4 --no-high-mem` (`p3 r100`, `--upload-results`) as job **`20261223-180510063-W52.bench-lang-script-expand-76d8c4`**.

2. **Scored 4 completed Coptic Calamari strata (`N26, N50, N109, N112`):** `b240-coptic-calamari-cachefix-20261223` (`c44173`) saved 124 page replies before ending `rc=lost`, leaving all four of `N26` (40/40, 1 `TimeoutExpired`), `N50` (23/23), `N109` (25/25), and `N112` (21/21) complete. Scored offline via `ext_colab_score.py --calamari-pack` with manifest, image, and reference SHA-256 checks:

| Stratum | Pages | With text | Err | Strict NES (95% CI) | Word F1 (95% CI) |
| --- | ---: | ---: | ---: | ---: | ---: |
| N109 | 25 | 25/25 | 0 | **2.55%** (1.77%–3.39%) | **1.90%** (0.00%–4.30%) |
| N112 | 21 | 21/21 | 0 | **2.12%** (1.24%–3.10%) | **0.00%** (0.00%–0.00%) |
| N26 | 40 | 39/40 | 1 | **39.66%** (33.40%–45.99%) | **10.85%** (9.14%–12.61%) |
| N50 | 23 | 23/23 | 0 | **1.41%** (0.82%–2.15%) | **0.10%** (0.00%–0.30%) |

Measurement card: [ext-b240-coptic-calamari-cachefix-20261223.md](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b240-coptic-calamari-cachefix-20261223.md). All four strata are Tier 1 (`external-human-verified`). API spend: `$0`.

**Remaining from `b240-coptic-calamari-cachefix-20261223`:** `N116` has 15/20 saved replies (5 left) and `N134` has 0/11 saved replies (11 left); keep the saved result directory intact until those 16 pages are completed and scored.
