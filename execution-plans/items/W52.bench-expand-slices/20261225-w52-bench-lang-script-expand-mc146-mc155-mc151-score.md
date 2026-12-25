# 2026-12-25 — Score completed `mc146` (remaining 4 strata), `mc155`, and `mc151`; hold `N266:sinhala-pali-lightonocr-1b`

Scored **311 verified replies across 16 strata** offline via `ext_colab_score.py` (all frozen manifest rows, image SHA-256, truth SHA-256, and result SHA-256 verified; real API spend `$0`).

| Pack | Reader | Stratum | OCR replies | Cap | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `mc146` (`dc2573`) | QARI-OCR v0.3 2B (Colab T4) | `N234` | 13/13 | 10 | **3.39%** (1.65%–5.92%) | **0.00%** (0.00%–0.00%) | 6.29% | Tier 1 |
| `mc146` (`dc2573`) | QARI-OCR v0.3 2B (Colab T4) | `N250` | 12/12 | 0 | **44.46%** (37.12%–51.71%) | **27.92%** (25.18%–31.48%) | 44.46% | Tier 1 |
| `mc146` (`dc2573`) | QARI-OCR v0.3 2B (Colab T4) | `N252` | 10/10 | 9 | **7.46%** (5.03%–10.77%) | **0.15%** (0.00%–0.44%) | 20.95% | Tier 1 |
| `mc146` (`dc2573`) | QARI-OCR v0.3 2B (Colab T4) | `N256` | 11/11 | 10 | **9.53%** (8.68%–10.29%) | **0.34%** (0.02%–0.83%) | 10.92% | Tier 1 |
| `mc155` (`a6cbf3`) | QARI-OCR v0.3 2B (Colab T4) | `N205` | 30/30 | 1 | **68.64%** (63.39%–71.80%) | **70.62%** (65.59%–73.63%) | 70.98% | Tier 1 |
| `mc155` (`a6cbf3`) | QARI-OCR v0.3 2B (Colab T4) | `N264` | 12/12 | 2 | **45.03%** (34.48%–53.46%) | **29.93%** (22.47%–36.85%) | 52.17% | Tier 2 |
| `mc155` (`a6cbf3`) | QARI-OCR v0.3 2B (Colab T4) | `N267` | 19/19 | 7 | **13.51%** (9.36%–17.47%) | **0.25%** (0.09%–0.43%) | 20.17% | Tier 1 |
| `mc155` (`a6cbf3`) | QARI-OCR v0.3 2B (Colab T4) | `N270` | 30/30 | 2 | **17.03%** (14.68%–19.27%) | **1.45%** (0.46%–2.66%) | 18.19% | Tier 1 |
| `mc155` (`a6cbf3`) | QARI-OCR v0.3 2B (Colab T4) | `N280` | 12/12 | 11 | **8.61%** (6.62%–11.87%) | **1.75%** (0.75%–3.48%) | 25.34% | Tier 1 |
| `mc151` (`551eb9`) | PaddleOCR-VL-1.6 (Colab T4) | `N264` | 12/12 | 0 | **70.83%** (60.18%–79.29%) | **39.48%** (29.66%–48.13%) | 70.83% | Tier 2 |
| `mc151` (`551eb9`) | PaddleOCR-VL-1.6 (Colab T4) | `N265` | 13/13 | 12 | **2.60%** (1.03%–5.28%) | **0.09%** (0.00%–0.24%) | 17.65% | Tier 1 |
| `mc151` (`551eb9`) | PaddleOCR-VL-1.6 (Colab T4) | `N266` | 30/30 | 23 | **3.80%** (2.86%–4.81%) | **2.49%** (0.89%–4.40%) | 6.19% | Tier 2 |
| `mc151` (`551eb9`) | PaddleOCR-VL-1.6 (Colab T4) | `N267` | 19/19 | 3 | **32.44%** (24.97%–39.14%) | **2.67%** (1.59%–3.88%) | 37.96% | Tier 1 |
| `mc151` (`551eb9`) | PaddleOCR-VL-1.6 (Colab T4) | `N268` | 30/30 | 26 | **0.88%** (0.59%–1.23%) | **0.00%** (0.00%–0.00%) | 1.47% | Tier 1 |
| `mc151` (`551eb9`) | PaddleOCR-VL-1.6 (Colab T4) | `N269` | 28/28 | 0 | **83.19%** (80.92%–85.38%) | **70.86%** (67.60%–73.81%) | 83.19% | Tier 1 |
| `mc151` (`551eb9`) | PaddleOCR-VL-1.6 (Colab T4) | `N270` | 30/30 | 3 | **38.72%** (31.88%–45.14%) | **6.53%** (4.58%–8.48%) | 42.94% | Tier 1 |

- **Measurement cards:**
  - [mc146 remaining (N234, N250, N252, N256)](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc146-qari-ocr-v03-2b-r200-20261224-n234-n250-n252-n256.md) (`input_manifest_sha256: f6a98852d2283bd7a196d9afb2c4f76d4ed298df6833e9f38bdb12fcff68fc7e`; completes all 10 strata / 165p of `mc146`)
  - [mc155 (N205, N264, N267, N270, N280)](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc155-qari-ocr-v03-2b-r200-20261224.md) (`input_manifest_sha256: 787c8489d8daf6b0543f5dea6b0271cf6b2d1d452e8196fa86d7380168ada977`)
  - [mc151 (N264–N270)](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc151-paddle-r100-auto-20261224.md) (`input_manifest_sha256: 24bb100059c7fa9ff16bf80085d6753f9db7ee1ef4f7368634443fc2fb3c2fc4`)
- **Pilot failure diagnosis (`mc150`, `95dd8f`, `rc=1`):** `pathnirvana/sinhala-pali-ocr-lightonocr-1b` on `N266` (`pathnirvana-bjt-pali-test`, the model's Pali target domain) failed `0/3` pilot pages — all three collapsed into an infinite `"lock"` repetition loop to 6,144 tokens (24,576 chars, `finish: length`, `status: cap`) even with `repetition_penalty=1.05`, matching the `N38` failure (`b203b`). The vLLM log flagged the Mistral tokenizer regex warning (`fix_mistral_regex=True`). Added `('N266', 'sinhala-pali-lightonocr-1b')` to `SPECIALIST_PILOT_HOLDS` in `ext_colab_batch.py` (`test_ext_colab_batch_plan.py` 17/17 OK) so `plan` stops re-offering it unchanged.
- **Live Colab status:** 2 running (`8415ec`, `e35a19`), 7 queued (`1ceb90`, `f72f9f` r100; `326a8b`, `330f96`, `5f4b41`, `c1d1d0`, `bfddcc` r200). `consolidate` has no eligible merges; `autoqueue` dry-run waits on `r100` (`N283,L170`, 23p), `r300` (`N284,N285,L171,N271,N282`, 85p), and `r400` (`L149`, 40p).
- **Validation:** `ArchiveOCRBench/build.py --validate` passed (**449** strata); `test_gt_integrity.py` passed (`15/15` OK); `test_ext_colab_batch_plan.py` passed (`17/17` OK). Temporary filtered manifest dir deleted. Real API spend `$0`.
