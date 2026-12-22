# PaddleOCR-VL 1.6 and Apple Vision on English Civil War petitions

December 22, 2026 · 20 frozen pages · Mac only · $0

| Reader | Pages with text | Character similarity (95% interval) | Exact-word F1 (95% interval) |
|---|---:|---:|---:|
| PaddleOCR-VL 1.6 bf16 (Mac, MLX) | 18/20 | 60.29% (49.87%–68.42%) | 44.29% (36.30%–50.93%) |
| Apple Vision (automatic languages) | 20/20 | 30.27% (25.25%–35.57%) | 14.05% (10.46%–18.21%) |

Character similarity changed by +30.02 percentage points (95% interval +18.09 to +39.47). Exact-word F1 changed by +30.24 percentage points (95% interval +22.69 to +36.60).
PaddleOCR scored higher on 18 of 20 pages by exact-word F1.
Exact-word F1 measures word overlap with the reference. Name-search recall
remains unmeasured.
[Aggregate data](ext-l77-paddle-mlx-20261222.json).

## Measurement card

- **Truth and selection.** All 20 pages in the frozen L77 draw. The University
  of Nottingham AHRC Civil War Petitions project published transcriptions
  made by project staff and checked by its project manager. Neither reader
  nor ABBYY selected the pages or edited the references. No new owner
  adjudication was performed. Both passes over the scan and reference files
  matched the frozen hashes and the earlier Vision draw digest.
  [Ground-truth registry](../../scripts/segbench/corpus/gt_review.json).
- **Comparison.** Both readers took the same whole scans. PaddleOCR used the
  pinned bf16 weights from the offline cache with MLX-VLM 0.7.4, `OCR:`,
  temperature 0 and an 8,192-token cap. The earlier Vision run used accurate
  recognition, automatic languages and language correction on macOS 27.2.1.
  Both averages use page scores from the same `extension-v1` scorer, with
  zeros for the two capped PaddleOCR requests. The PaddleOCR median was 4.31 s/page and peak MLX allocation
  was 2.61 GiB under the shared Mac heavy lock.
  The image library warned of a truncated metadata read during decoding.
  [Apple Vision measurement](ext-apple-vision-hands-20261222.md).
- **Noise and scope.** The intervals use 10,000 bootstrap samples of the
  20 pages with seed 52. The reader comparison resamples the page pairs.
  Two offline scoring passes produced byte-identical aggregates and page
  scores. Each reader ran once, so inference rerun noise remains unmeasured.
  These results cover the frozen petition draw. Owner96 and public895 are
  outside the scope of this extension slice.
