# W52.colab-jan15-p2-surplus (2C-1): Surya OCR 2.5 Full `owner96` + `public895`

December 21, 2026 · W52.colab-jan15-p2-surplus (checkpoint 20)

Full offline-scored evaluation of **Surya OCR 2.5** (`datalab-to/surya-ocr-2.5@00c843e9cae45611dca0a6dc2c9bbbf2dadaaed3`, 1.38 GB, 689M, modified OpenRAIL-M) on the frozen `owner96` (`truth99` minus the 3 agreement letters) and `public895` benchmarks. Machine receipt: [`p2-surplus-2c1-surya-full-20261221.json`](p2-surplus-2c1-surya-full-20261221.json).

- **Runtime:** vLLM BF16 (`VLLM_USE_FLASHINFER_SAMPLER=0` PyTorch sampling fallback) + `surya-ocr` `RecognitionPredictor`, `batch_size=8`, Colab L4.
- **Jobs:**
  - `20261220-005712681-W52.colab-jan15-p2-surplus-60136f` (`rc=1` websocket disconnect after `truth99` 99/99 + `public895` 544/895; `1.537 hr`, `account_delta_cu: 2.70`, `concurrent_jobs: 5`).
  - `20261220-133233757-W52.colab-jan15-p2-surplus-bc3d92` (`rc=0` resume, remaining 351/895 `public895` pages; `0.604 hr`, `account_delta_cu: 1.48`, `concurrent_jobs: 2`).
- **Scorer:** `ocr_panel_score.score` (`strict_NES` counts empty/error as `0.0%`), paired against `ArchiveProcessor/segbench-results/ocr-scorers-pages.csv` (10,000 paired bootstrap draws, seed `20261221`).

## 1. `owner96` (`n=96`, 96/96 `ok`, median `1.690s`/page)

- **strict NES:** **`92.22%`** (`answered_NES = 92.22%`, `0` empty/capped/error)
- Note: the 3 excluded agreement letters (`p086`, `p094`, `p096`) also completed `ok` in `truth99.jsonl`.

| Route on `owner96` | n | Incumbent NES | Surya 2.5 diff (95% paired bootstrap CI) |
|---|---:|---:|---:|
| `surya-ocr-2.5` (Colab L4, BF16) | 96 | **92.22%** | — |
| `apple-vision` | 96 | 83.07% | **+9.15 pp [+4.93, +13.63]** |
| `paddleocr-vl1.5` | 96 | 83.80% | **+8.42 pp [+3.82, +13.58]** |
| `lightonocr3-0.8b` | 96 | 88.03% | **+4.19 pp [+1.74, +7.02]** |
| `paddleocr-vl1.6-bf16` | 96 | 88.81% | **+3.41 pp [+0.23, +7.20]** |
| `paddleocr-vl1.6` | 96 | 88.90% | **+3.33 pp [+0.05, +7.16]** |
| `fs-churro` | 96 | 89.11% | **+3.11 pp [+0.46, +6.41]** |
| `lightonocr-3-4b-mlx8` | 96 | 89.17% | **+3.05 pp [+0.58, +5.90]** |
| `lightonocr3-4b` | 96 | 89.43% | **+2.79 pp [+0.33, +5.60]** |
| `qwen3.5-9b` | 96 | 89.44% | +2.78 pp [−1.59, +7.64] |
| `glm-ocr` | 96 | 90.93% | +1.29 pp [−0.99, +3.55] |
| `qwen3.5-4b` | 96 | 91.01% | +1.22 pp [−1.07, +3.48] |
| `qwen3.5-9b-mlx4` | 96 | 91.93% | +0.29 pp [−1.95, +3.07] |
| `qwen3.6-35b-a3b` | 96 | 93.02% | −0.80 pp [−3.07, +1.28] |
| `gemini3.5-flash` | 96 | 93.45% | −1.22 pp [−4.10, +2.12] |
| `qwen3.6-27b` | 96 | 94.35% | −2.13 pp [−4.77, +0.89] |
| `gemini3.8-flash` | 96 | 94.43% | −2.21 pp [−5.64, +1.47] |
| `qwen3.5-27b` | 96 | 95.35% | **−3.13 pp [−5.16, −1.43]** |
| `gemini3.7-flash-gw` | 96 | 96.73% | **−4.50 pp [−7.01, −2.45]** |

## 2. `public895` (`n=895`, 891/895 `ok`, 4 `empty`, median `1.716s`/page, mean `2.614s`/page)

- **strict NES:** **`67.95%`** (`answered_NES = 68.26%`, `0` errors/capped)
- **Empty outputs (4/895 = 0.45%):**
  - `L7`: `koenigsfelden__U-17_0154_v`, `koenigsfelden__U-17_0421_v`
  - `N5`: `omnidoc__newspaper_02912feb79994ae24665509d964ad9ce_1`, `omnidoc__newspaper_a105e3b0ddb10be6a596f76407c79180_1`

| Route on `public895` | n | Surya 2.5 NES | Incumbent NES | Diff (95% paired bootstrap CI) |
|---|---:|---:|---:|---:|
| `paddleocr-vl1.5` | 895 | 67.95% | 38.85% | **+29.10 pp [+27.26, +30.92]** |
| `apple-vision` | 320 | 63.06% | 39.30% | **+23.76 pp [+21.81, +25.72]** |
| `paddleocr-vl1.6` | 895 | 67.95% | 44.45% | **+23.50 pp [+21.84, +25.19]** |
| `glm-ocr` | 895 | 67.95% | 48.61% | **+19.34 pp [+17.62, +21.13]** |
| `qwen3.5-4b` | 895 | 67.95% | 51.04% | **+16.91 pp [+15.33, +18.54]** |
| `lightonocr3-0.8b` | 895 | 67.95% | 56.66% | **+11.29 pp [+10.02, +12.59]** |
| `qwen3.5-27b` | 895 | 67.95% | 62.18% | **+5.77 pp [+4.42, +7.11]** |
| `lightonocr3-4b` | 895 | 67.95% | 62.88% | **+5.07 pp [+3.98, +6.18]** |
| `qwen3.6-27b` | 895 | 67.95% | 63.26% | **+4.69 pp [+3.39, +5.98]** |
| `qwen3.6-35b-a3b` | 895 | 67.95% | 63.90% | **+4.05 pp [+2.86, +5.24]** |
| `churro-3b` | 895 | 67.95% | 67.80% | +0.15 pp [−1.47, +1.83] |
| `fs-churro` | 440 | 61.15% | 69.92% | **−8.77 pp [−10.66, −6.86]** |
| `gemini3.7-flash-gw` | 895 | 67.95% | 76.87% | **−8.92 pp [−10.08, −7.74]** |
| `gemini3.8-flash` | 440 | 61.15% | 70.28% | **−9.13 pp [−11.27, −6.96]** |

### Per-stratum `public895`

| Stratum | n | strict NES | Status |
|---|---:|---:|---|
| L1 | 80 | 87.14% | 80 ok |
| L2 | 80 | 76.29% | 80 ok |
| L3 | 80 | 95.01% | 80 ok |
| L4 | 80 | 63.30% | 80 ok |
| L5 | 80 | 62.33% | 80 ok |
| L6 | 80 | 53.40% | 80 ok |
| L7 | 80 | 48.74% | 78 ok, 2 empty |
| L8 | 80 | 87.79% | 80 ok |
| L9 | 15 | 92.83% | 15 ok |
| N1 | 40 | 62.18% | 40 ok |
| N2 | 40 | 25.25% | 40 ok |
| N3 | 40 | 60.31% | 40 ok |
| N4 | 40 | 45.67% | 40 ok |
| N5 | 40 | 75.95% | 38 ok, 2 empty |
| N6 | 40 | 68.27% | 40 ok |

## 3. Summary & Next Steps

- **2C-1 is COMPLETE inside budget** (conservative upper bound **`<= 15.32 CU`** vs `20.00 CU` cap; actual lower due to concurrent sessions).
- At **1.38 GB (689M)**, Surya OCR 2.5 beats `lightonocr3-0.8b` (`+4.19 pp` owner96, `+11.29 pp` public895), `lightonocr3-4b` (`+2.79 pp` owner96, `+5.07 pp` public895), and every 4B–35B Qwen/Paddle/GLM route on `public895` (`+4.05` to `+29.10 pp`), tying `churro-3b` (`+0.15 pp`).
- Any future app-shipping integration should check modified OpenRAIL-M licensing terms and Mac MLX conversion/speed.
- **2C-2 (`seg-2c2-teacher-20261217`, `<= 30.00 CU`)** remains at `0.00 CU` spent, pending G4/A100 capacity on Colab (or W49 Sherlock fallback).

## Measurement card

- **Truth and selection:** Frozen `owner96` (`truth99` minus the 3 agreement letters `p086`, `p094`, `p096`; all 96/96 `ok`) and all 895 frozen `public895` pages (`891/895` `ok`, `4` empty in `L7` and `N5`).
- **Reader and settings:** Exact `datalab-to/surya-ocr-2.5@00c843e9cae45611dca0a6dc2c9bbbf2dadaaed3` (1.38 GB, 689M, modified OpenRAIL-M) via vLLM BF16 (`VLLM_USE_FLASHINFER_SAMPLER=0` PyTorch sampling fallback) + `surya-ocr` `RecognitionPredictor`, `batch_size=8`, Colab L4.
- **Scoring and intervals:** Scored offline with `ocr_panel_score.score` (`strict_NES` counts empty/error as `0.0%`), paired against `ArchiveProcessor/segbench-results/ocr-scorers-pages.csv`. 95% intervals use 10,000 paired page-level bootstrap draws (seed `20261221`).
- **Runtime and spend:** Two Colab L4 runs (`60136f` `1.537 hr`, `bc3d92` `0.604 hr`); median `1.690 s/p` on `owner96`, `1.716 s/p` (`2.614 s/p` mean) on `public895`. Conservative upper bound `<= 15.32 CU` vs `20.00 CU` cap; `$0` direct API spend. Machine receipt: [`p2-surplus-2c1-surya-full-20261221.json`](p2-surplus-2c1-surya-full-20261221.json).

