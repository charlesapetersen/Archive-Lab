# MiniCPM-OCR 1.0 on the 96 owner photographs

The standalone Mac MLX runner delivered text on **95 of 96** pages. It reached
**90.50% normalized edit similarity** (NES) and **91.72% word F1**. A typescript
loop counted as an empty reading. The same frozen photographs scored 83.22%
NES with Apple Vision and 89.19–92.48% with the three larger managed OCR models.

| Page kind | Pages | With text | Strict NES | Word F1 | Median |
|---|---:|---:|---:|---:|---:|
| Printed | 28 | 28 | 87.25% | 90.62% | 10.61 s |
| Typewritten | 50 | 49 | 94.72% | 95.83% | 8.33 s |
| Handwritten | 16 | 16 | 84.57% | 81.53% | 5.26 s |
| Mixed | 2 | 2 | 77.95% | 85.57% | 5.13 s |
| All | 96 | 95 | 90.50% | 91.72% | 8.29 s |

| Mac comparator, same 96 pages | Strict NES | MiniCPM difference | 95% page bootstrap interval |
|---|---:|---:|---:|
| Apple Vision 27.2 | 83.22% | +7.29 pp | +2.95 to +11.73 pp |
| LightOnOCR 4B 8-bit | 89.79% | +0.71 pp | −2.42 to +3.67 pp |
| Qwen3-VL 8B 4-bit | 89.19% | +1.31 pp | −2.75 to +5.93 pp |
| Qwen3.5 9B 4-bit | 92.48% | −1.98 pp | −4.97 to +1.45 pp |

MiniCPM trailed LightOnOCR by 5.53 points on the 16 handwriting pages (−8.32
to −2.56 pp). On 28 printed pages it trailed Qwen3.5 9B by 7.13 points (−13.68
to −1.67 pp). Both intervals resample pages. The results support further
testing as a compact choice for individual pages.

The existing OvisOCR3 download is about 1.73 GB. Its earlier standalone Mac
comparison on the same 96 photographs reported 92.07% NES and a 10.98 s
median. That comparison used an earlier reference and a different model
runtime and prompt. It puts the MiniCPM result in context alongside the
within-reference comparisons above. [OvisOCR3 Mac measurements](bench-corpus/ovisocr3-full-20261129.md#mac-photographs)

On 12 generated sparse pages MiniCPM read `Box 17` exactly every time. Of
12 generated blanks, three returned no text and six hit the loop guard.
The three blanks with a thick border produced characters without words.
Each background and noise pattern was generated in three shades. This
checks specific failure modes on synthetic inputs and leaves the error rate
on real blank scans unknown.

## Speed and memory: minicpm-ocr-1.0-mlx-bf16

Measured on an Apple M3 Pro with 18 GiB RAM. Inference excludes snapshot
validation, model load, JPEG decoding and resizing. One page ran at a time.
MLX allocator memory and process resident size describe different measurements.

| measure | median | 90th percentile | max |
|---|---:|---:|---:|
| seconds a page (prompt + generation) | 8.295 | 14.021 | 21.006 |
| MLX peak memory, GB | 3.712 | 3.712 | 3.713 |

The pinned BF16 snapshot contains 2,621,146,275 bytes of inference files
(2.621146275 decimal GB). OpenBMB licenses the source weights under Apache 2.0.
The Nativ conversion card points back to the source terms and records the
source archive digest. [Upstream license](https://huggingface.co/openbmb/MiniCPM-OCR-1.0#license) · [Pinned conversion](https://huggingface.co/nativ-community/MiniCPM-OCR-1.0-bf16/tree/e25a68a1434d6696b2ed98b4c6ef6746e1c7b405)

## Processor smoke test

A development build on the same 18 GiB M3 Pro read all four lines of a
synthetic printed page. The first read took 15 seconds including model load,
and the worker peaked at 4.19 GiB. Installation took 16 seconds with the
runtime dependencies available and all weight files staged. The test also
exercised the existing managed readers after the runtime upgrade and restored
the earlier runtime by removing MiniCPM. A separate scratch batch used the
Retry OCR model choice to create a searchable PDF. Improve OCR recorded
MiniCPM in the replacement text-page header and restored the original PDF byte
for byte. These are app measurements on synthetic fixtures.

## Matched Kraken transfer

Kraken BLLA with the PP-OCRv6 medium recognizer read all 96 owner JPEGs on a
Colab Tesla T4. The matched strict NES was 84.41%, and word F1 was 84.10%.
MiniCPM scored 6.09 NES points higher over these pages, with a 95% paired
page-bootstrap interval of +2.13 to +10.04 points.

| Page kind | Pages | Kraken strict NES | Kraken word F1 | MiniCPM strict NES |
|---|---:|---:|---:|---:|
| Printed | 28 | 79.19% | 86.58% | 87.25% |
| Typewritten | 50 | 92.61% | 93.74% | 94.72% |
| Handwritten | 16 | 71.71% | 51.29% | 84.57% |
| Mixed | 2 | 53.86% | 70.86% | 77.95% |
| All | 96 | 84.41% | 84.10% | 90.50% |

Kraken took 22.61 seconds per page at the median and 44.86 seconds at the
95th percentile after image decoding. Median segmentation took 18.85 seconds,
and median line recognition took 4.04 seconds. The detector's 4,257 proposed
lines yielded 4,257 transcriptions. A second T4 session continued from 45
checksum-matched receipts after the first connection dropped. The measured
runtime used Kraken `3e6893a`, torch 2.13.0 with CUDA 13.0, and the pinned
63,779,644-byte recognizer. This comparison evaluates transfer to photographs.
The separate historical-print comparison tracked diplomatic fidelity, including
long s and ligatures. [Kraken runner](../scripts/segbench/colab/kraken_ocr_run.py) · [Historical print comparison](external-benchmark-survey.md#december-16-2026--compact-bhl-ocr-routes)

## Measurement card

- **Truth** uses the December 5 corrected owner references. Claude Opus 5.5
  and Gemini 3.8 Flash drafted the readings. The owner adjudicated disagreements
  and checked samples of shared answers, including disputed handwriting.
  Shared answers outside those checks may still contain mistakes. [Truth record](ocr-truth.md)
- **Selection** uses 96 of the 99 settled photographs. It excludes three
  agreement-only letters. The original draw replaced candidates where Apple
  Vision read fewer than 20 words, including 15 sparse images. [Unfiltered draw](ocr-vision-unfiltered.md)
- **Comparison** uses the frozen owner JPEGs, MLX-VLM 0.8.5, MLX 0.33.0,
  a 2,048 px longest-side limit, temperature 0 and a 4,096-token budget.
  The runner asks for Markdown and converts the result to plain text for scoring.
  The four saved comparators use the same page IDs and current references.
  Their resizing, prompts and runtimes can differ. The public-895 companion on
  the matched cluster JPEGs is in progress. [Runner](../scripts/segbench/ocr_compact_panels.py) · [Paired scorer](../scripts/segbench/ocr_compact_compare.py)
- **Noise** uses a 1,600-resample page bootstrap and the owner's 0.49-point
  rerun floor. Intervals across zero leave the overall differences against the
  three managed models unresolved. Two mixed pages are descriptive.
  [Rerun noise](ocr-rerun-noise.md)
- **Scope** covers the matched Mac and T4 owner readings and a separate
  Processor smoke test, all with $0 in API fees. Multilingual performance and
  structure extraction need separate evidence.

[Per-kind aggregate data](ocr-compact-minicpm-owners-groups.csv)
