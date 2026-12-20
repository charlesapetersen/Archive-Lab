# emem-indic-ocr-v1 on N29–N33 (Colab batch `mc25-emem-indic-n29-n33-20261220`)

December 20, 2026 · N29, N30, N31, N32, N33 · 200 frozen pages · Google Colab T4 Standard (`vllm-ocr-ext`)

**emem-indic-ocr-v1 (Colab T4)** (`ememdev/emem-indic-ocr-v1`, revision `9d5592ce6e4abfd0537504f4caa942824fe08e3f`) completed under vLLM on Colab T4 Standard over pack `mc25-emem-indic-n29-n33-20261220` (job `e0bd83`, `rc=0`, `0.379` T4h, `concurrent_jobs: 4`, `account_delta_cu: 0.55`, `balance_after_cu: 2363.15`, `load_seconds: 161.6`, `wall_seconds: 588.8`, `ok: 196`, `cap: 4`, `error: 0`; recovered in full after a transient disconnect).

| Stratum | N | NES (95% CI) | WF1 (95% CI) | Caps | Err | Median NES | Non-cap NES | Read / Truth chars |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **N29** | 40/40 | 78.91% (75.23%–81.12%) | 41.93% (39.90%–43.97%) | 1 | 0 | 80.84% | 80.53% | 41,979 / 39,602 (106.0%) |
| **N30** | 40/40 | 53.84% (48.86%–58.21%) | 21.03% (19.24%–22.71%) | 3 | 0 | 59.31% | 57.41% | 54,302 / 38,750 (140.1%) |
| **N31** | 40/40 | 90.14% (89.16%–91.03%) | 67.86% (65.86%–69.99%) | 0 | 0 | 90.75% | 90.14% | 48,640 / 47,950 (101.4%) |
| **N32** | 40/40 | 75.86% (71.83%–78.54%) | 30.57% (27.59%–33.59%) | 0 | 0 | 78.61% | 75.86% | 31,499 / 30,359 (103.7%) |
| **N33** | 40/40 | 89.36% (87.26%–90.73%) | 75.19% (73.10%–77.13%) | 0 | 0 | 90.79% | 89.36% | 30,531 / 29,863 (102.2%) |

Aggregate scores: [emem-indic-ocr-v1 (Colab T4), N29–N33](ext-mc25-emem-indic-n29-n33-20261220.json).
