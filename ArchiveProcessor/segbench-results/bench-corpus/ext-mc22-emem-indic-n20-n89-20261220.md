# emem-indic-ocr-v1 on N20, N89 (Colab batch `mc22-emem-indic-n20-n89-20261220`)

December 20, 2026 · N20, N89 · 76 frozen pages · Google Colab T4 Standard (`vllm-ocr-ext`)

**emem-indic-ocr-v1 (Colab T4)** (`ememdev/emem-indic-ocr-v1`, revision `9d5592ce6e4abfd0537504f4caa942824fe08e3f`) completed under vLLM on Colab T4 Standard over pack `mc22-emem-indic-n20-n89-20261220` (job `1f7d5c`, `rc=0`, `0.248` T4h, `concurrent_jobs: 2`, `account_delta_cu: 0.33`, `balance_after_cu: 2368.88`, `load_seconds: 155.2`, `wall_seconds: 282.3`).

| Stratum | N | NES (95% CI) | WF1 (95% CI) | Caps | Err | Median NES | Non-cap NES | Read / Truth chars |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **N20** | 36/36 | 33.09% (27.24%–39.10%) | 65.51% (59.12%–70.67%) | 5 | 0 | 31.14% | 37.86% | 79,946 / 33,989 (235.2%) |
| **N89** | 40/40 | 90.65% (90.20%–91.09%) | 73.08% (71.80%–74.31%) | 0 | 0 | 90.83% | 90.65% | 62,685 / 63,286 (99.1%) |

Aggregate scores: [emem-indic-ocr-v1 (Colab T4), N20, N89](ext-mc22-emem-indic-n20-n89-20261220.json).
