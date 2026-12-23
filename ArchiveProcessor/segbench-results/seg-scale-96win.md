# 96-window segmenter scale diagnostic (2B vs 9B vs 27B-FP8)

One-shot scale-ceiling diagnostic (`W46.seg-scale-96win-probe` / 1C-3) comparing both fine-tuned 2B arms (`shipped-c1` and `strict-all`) against untrained `Qwen3.5-9B` and `Qwen3.6-27B-FP8` on the exact same 96 frozen development windows (`freeze_sha256` `7fdb0b18d26b`) on Sherlock. Colab refused G4 and A100 allocations and used **0.00 CU** for this probe.

## Accuracy on flagged and unflagged gaps

| Model | Flagged gaps | Flagged acc | False splits / missed starts | Unflagged gaps | Unflagged acc | All covered acc | Failed wins |
|---|---:|---:|---|---:|---:|---:|---:|
| 2B shipped-c1 (bf16 vLLM) | 54/54 | 37.04% | 33 / 1 | 304/304 | 92.11% | 83.80% | 0 |
| 2B strict-all (bf16 vLLM) | 54/54 | 68.52% | 14 / 3 | 304/304 | 90.46% | 87.15% | 0 |
| Qwen3.5-9B base (bf16 vLLM) | 54/54 | 24.07% | 41 / 0 | 301/304 | 45.18% | 41.97% | 4 |
| Qwen3.6-27B-FP8 base (vLLM) | 54/54 | 62.96% | 18 / 2 | 304/304 | 91.45% | 87.15% | 0 |

The 14 deliberately selected control windows covered 48 known gaps. Shipped-c1 answered 46/48 correctly, strict-all 45/48, and 27B-FP8 45/48. The 9B answered 45 of these gaps and got 16 right. The unflagged column above also includes unflagged gaps that happened to fall inside flagged windows.

## Paired comparisons (fixes vs regressions on common answered gaps)

| Comparison | Slice | Common gaps | Fixed | Regressed | Net | Delta (pp) |
|---|---|---:|---:|---:|---:|---:|
| 2B strict-all vs 2B shipped-c1 | flagged | 54 | 20 | 3 | +17 | +31.48 |
| 2B strict-all vs 2B shipped-c1 | unflagged | 304 | 2 | 7 | -5 | -1.64 |
| 2B strict-all vs 2B shipped-c1 | all | 358 | 22 | 10 | +12 | +3.35 |
| 9B base vs 2B shipped-c1 | flagged | 54 | 1 | 8 | -7 | -12.96 |
| 9B base vs 2B shipped-c1 | unflagged | 301 | 5 | 146 | -141 | -46.84 |
| 9B base vs 2B shipped-c1 | all | 355 | 6 | 154 | -148 | -41.69 |
| 9B base vs 2B strict-all | flagged | 54 | 3 | 27 | -24 | -44.44 |
| 9B base vs 2B strict-all | unflagged | 301 | 8 | 144 | -136 | -45.18 |
| 9B base vs 2B strict-all | all | 355 | 11 | 171 | -160 | -45.07 |
| 27B-FP8 vs 2B shipped-c1 | flagged | 54 | 19 | 5 | +14 | +25.93 |
| 27B-FP8 vs 2B shipped-c1 | unflagged | 304 | 14 | 16 | -2 | -0.66 |
| 27B-FP8 vs 2B shipped-c1 | all | 358 | 33 | 21 | +12 | +3.35 |
| 27B-FP8 vs 2B strict-all | flagged | 54 | 10 | 13 | -3 | -5.56 |
| 27B-FP8 vs 2B strict-all | unflagged | 304 | 17 | 14 | +3 | +0.99 |
| 27B-FP8 vs 2B strict-all | all | 358 | 27 | 27 | +0 | +0.00 |

## Per-box breakdown (all covered known gaps / flagged known gaps)

| Box | Flagged known | 2B shipped-c1 | 2B strict-all | 9B base | 27B-FP8 |
|---|---:|---:|---:|---:|---:|
| Stanton | 16 | 82.7% (50.0%) | 88.8% (93.8%) | 48.0% (25.0%) | 86.7% (75.0%) |
| RG165 | 1 | 93.3% (0.0%) | 93.3% (0.0%) | 8.3% (0.0%) | 100.0% (100.0%) |
| Sasha | 18 | 87.9% (44.4%) | 86.9% (61.1%) | 17.2% (22.2%) | 85.9% (66.7%) |
| CREST | 3 | 94.1% (66.7%) | 91.2% (66.7%) | 85.3% (66.7%) | 97.1% (100.0%) |
| Lincoln | 16 | 76.8% (12.5%) | 83.9% (56.2%) | 49.1% (18.8%) | 83.9% (37.5%) |

## 2B-only overlap-disagreement flag rule audit (full 5 boxes)

Across all 5 development boxes (868 known gaps), the 2B-only overlap-disagreement rule flagged **54** known gaps (6.2% of known gaps) across **82** windows. It caught **38/92** (41.3%) of cached 2B errors and missed **54** errors.

| Box | Known gaps | Flagged known | 2B errors | Caught by flag | Missed by flag |
|---|---:|---:|---:|---:|---:|
| Stanton | 238 | 16 | 24 | 11 | 13 |
| RG165 | 75 | 1 | 1 | 1 | 0 |
| Sasha | 175 | 18 | 18 | 13 | 5 |
| CREST | 123 | 3 | 4 | 1 | 3 |
| Lincoln | 257 | 16 | 45 | 12 | 33 |

## Runtime on Sherlock

| Model | GPU | Slurm job | Server load | Run incl. warmup | GPU memory at model load | Valid windows |
|---|---|---:|---:|---:|---:|---:|
| 2B shipped-c1 | NVIDIA L40S | 56722489 | 186 s | 50 s | 4.25 GiB | 96/96 |
| 2B strict-all | NVIDIA L40S | 56722489 | 151 s | 43 s | 4.25 GiB | 96/96 |
| 9B base | NVIDIA L40S | 56722489 | 165 s | 243 s | 17.66 GiB | 92/96 |
| 27B-FP8 | NVIDIA H100 80 GB | 56772605 | 305 s | 114 s | 28.51 GiB | 96/96 |

The first Slurm job allocated 17m 49s including the failed 27B startup. The L40S held 164 model-state
cache blocks, fewer than the server's 256 concurrent sequence slots. The H100 retry lowered that server
limit to 64, kept client concurrency at 16, and reused all earlier answers. The memory figures are model-load
allocations from vLLM. Peak memory, queue wait, and total retry allocation time were unavailable in the
collected receipts. The two GPU types make the 27B timing unsuitable for a same-hardware speed comparison.
The run returned all 384 expected answer records. The 9B retried six parse failures, recovered two,
and ended with three malformed JSON replies and one missing boundary decision.

## Interpretation

- **9B base.** It was 44.44 percentage points behind strict-all 2B on the 54 flagged gaps and 45.07 points
  behind on the 355 known gaps both answered. It fell short of the +8-point 9B training threshold in
  [the Colab plan](../../execution-plans/colab-dec27-finetune-plan.md#54-experiment-1c-3-optional-96-window-scale-diagnostic-probe-cap-80-cu).
- **27B-FP8 base.** It improved on shipped-c1 by 14 net correct flagged gaps out of 54 and scored three
  below strict-all there. Strict-all and 27B-FP8 both got 312/358 across all covered gaps, with 27 fixes
  and 27 regressions in the paired comparison.
- **Overlap disagreement.** It caught 38/92 of the cached 2B mistakes on the five boxes. A review policy
  based on this flag alone would have missed 54 mistakes.

## Measurement card

- **Truth.** Same audited ground truth and unsure-gap exclusions as `seg-general-train.md` / `seg-general-scale.md` for the five available development screen boxes (`Stanton`, `RG165`, `Sasha`, `CREST`, `Lincoln`). `Lincoln II` was not present in the local or Archive Test offloads; the sealed test shelf (`box-01`..`box-03`) was not touched.
- **Selection.** Strictly 2B-only (`select_windows_2b_only`, zero ground-truth access): all 82 windows covering any gap where overlapping stride-3 cached `shipped-c1` 2B windows disagreed on `new`/`cont`, plus 14 evenly-spaced unflagged adjacent control windows across all five boxes (96 windows total, frozen in `freeze.json` before GPU execution).
- **Comparison.** All four arms received identical prompts, 398 hash-matched 1,024 px JPEGs and cached
  Apple Vision OCR. vLLM 0.31.0+cu129 used the c1 prompt, greedy decoding, thinking disabled, a 1,500-token
  limit with one retry at 3,000, and client concurrency 16. The two LoRA adapters were merged in bf16 onto
  Qwen3.5-2B at revision 15852e8c during Sherlock staging. The scorer combined overlapping votes by their
  confidence-weighted average (a probability at least 0.5 marks a new document). Paired comparisons use
  known gaps answered by both arms.
- **Noise.** Single greedy pass (`temperature=0`) on 96 fixed windows; no rerun variance estimate.
- **Scope.** Diagnostic scale-ceiling comparator on development boxes only — compares fine-tuned 2B against untrained 9B and 27B-FP8 bases on `c1`. Does not test a fine-tuned 9B/27B, 4-bit Mac quantization loss, or reviewer time.
