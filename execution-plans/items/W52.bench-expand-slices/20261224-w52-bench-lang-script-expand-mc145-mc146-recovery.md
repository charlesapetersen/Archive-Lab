# 2026-12-24 — Score recovered mc145 and two mc146 strata

| Pack | Stratum | OCR replies | Strict NES | Word F1 | Output caps |
| --- | --- | ---: | ---: | ---: | ---: |
| `mc145` Honkoku-OCR | `N236` | 40/40 | 85.37% | 88.69% | 0 |
| `mc146` QARI-OCR v0.3 2B | `N154` | 10/10 | 33.24% | 6.72% | 1 |
| `mc146` QARI-OCR v0.3 2B | `N159` | 20/20 | 2.84% | 0.16% | 18 |

- `mc145` (`df5eb9`) finished on T4 High-RAM in 254.6 seconds of runner wall time and used 0.31 compute units. The initial transfer timed out. The Colab Contents API recovered all replies and both status files from the existing runtime. The raw files are in the private `artifacts/mc145-honkoku-ocr-r200-20261224` directory. [Honkoku-OCR measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc145-honkoku-ocr-r200-20261224.md).
- `mc146` (`dc2573`) was still running. The snapshot contained complete terminal replies for `N154` and `N159`. The strict scores include capped replies, and the second score reflects severe truncation. [QARI measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc146-qari-ocr-v03-2b-r200-20261224-n154-n159.md).
- The existing offline scorer matched all 70 replies to the staged and frozen image hashes and checked local image and reference hashes. No ground truth was edited. No new Colab job or paid API call was needed. The queue had no eligible consolidation.
- Collect the other eight `mc146` strata after complete replies are available. `N236` needs no retry. The standing item remains open.
- ArchiveOCRBench built and `build.py --validate`, `build.py --check`, and the score-and-site consistency test passed. The generated site refresh is pending. The full publication suite flagged eight pre-existing entries with an empty or absent `review_evidence` field in `gt_review.json`: `N268`, `N270`, `N271`, `N273`, `N274`, `N275`, `N278`, `N280`. The same eight are present on `origin/main` (`981105d61`).
