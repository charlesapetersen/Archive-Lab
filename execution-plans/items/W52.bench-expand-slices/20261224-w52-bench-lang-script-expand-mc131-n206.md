# PaddleOCR-VL-1.6 snapshot score for N206 (`mc131`)

A newer saved snapshot from running Colab job `28cea4` (`mc131-paddle-r100-auto-20261224`) contained all 15 terminal replies for N206. The offline scorer matched N206 against `manifest-ext-v1.jsonl`, verified image and reference SHA-256 hashes, and wrote the measurement card.

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N206 | 15 | 15/15 | 15 | 0 | **21.24%** (17.17%–24.75%) | **1.76%** (0.62%–3.07%) | 0.00% | Tier 2 |

All 15 replies returned text and all 15 hit the 8,192-token cap. Runtime: Google Colab T4, vLLM 0.31.0, load `84.7` s, wall `258.97` s; real API spend `$0`.
[Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc131-paddle-r100-auto-20261224-n206.md).

`ArchiveOCRBench/build.py --validate` passed for 360 strata. The published copy is behind.
Remaining unscored strata in `mc131` (job `28cea4` at 128/165 when checked): L147 (0/11), N202 (19/27), N203 (0/24), N204 (0/16), N207 (0/10) — 88 pages total.
`ext_colab_batch.py autoqueue` (dry run) shows `r100 T4-std paddle-vl16 108p (N209,N211,N208,L148,L150,N210)` and `r300 T4-std paddle-vl16 40p (L149)` waiting for more pages or age; left for upkeep.

The temporary local scoring subset directory was deleted after scoring.
