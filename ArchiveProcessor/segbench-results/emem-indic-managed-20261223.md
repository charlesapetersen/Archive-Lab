# emem Indic OCR for Kannada and Gurmukhi print

On the frozen extension panels, emem Indic OCR reached **90.14%** normalized
edit similarity (NES) on 40 Kannada book pages and **89.36%** on 40
Gurmukhi-script Hindustani book pages. The tested Indic parent scored 83.80%
and 86.79% on the same pages. The paired Kannada gain was +6.34 points
(95% page bootstrap +2.38 to +12.28). The Gurmukhi difference was +2.57
points (−1.31 to +8.10), leaving the ordering uncertain. These are two
books. The parent model used
Wikisource material in training and exact edition overlap is unknown.
Treat these results as likely in-domain performance. Broader transfer is
unverified. [Matched Colab panel](bench-corpus/ext-mc25-emem-indic-n29-n33-20261220.md) · [Upstream training and license](https://huggingface.co/ememdev/emem-indic-ocr-v1#training-data)

Tamil–English vocabulary scored 33.09% NES with five caps in 36 attempts.
Odia print scored 53.84% with three caps in 40 attempts. Marathi scored
90.65% on 40 pages, where LightOnOCR 4B scored 91.44%. These results support
a narrow manual recommendation for Kannada and Gurmukhi print.
[Tamil and Marathi panel](bench-corpus/ext-mc22-emem-indic-n20-n89-20261220.md)

## Offline Mac worker check

The Processor worker loaded the exact BF16 checkpoint via native MLX-VLM
0.7.4 on an 18 GiB M3 Pro, using local files and networking disabled for
Hub resolution. It sent the publisher's `OCR:` prompt with one image,
a 2,048 px long-side limit, temperature zero and a 4,096-token cap. Inputs
and UTF-8 references matched the frozen hashes. The sample used the
first and middle leaves in manifest order for each stratum. Similarity
uses NFC and collapsed whitespace. These checks measure page reading
through this worker and use a different preflight from the Colab panel.

| Input | Pages | Page NES | Warm inference |
|---|---:|---:|---:|
| Kannada book print N31 | 2 | 92.07%, 80.29% | 10.92 s, 9.07 s |
| Gurmukhi-script book print N33 | 2 | 93.75%, 92.38% | 7.45 s, 7.60 s |
| Mixed Tamil–English N20 | 2 | 20.36%, 77.70% | 4.99 s, 5.51 s |
| Synthetic Latin sparse | 1 | Exact text | 1.92 s |
| Synthetic plain blank | 1 | Empty output | 1.88 s |

All eight requests stopped before the cap. The six frozen-image scores were
within 0.42 NES points of their saved Colab results against the same
references. The receipts shared the original image hashes. The Mac used a
JPEG re-encode and the Colab reader received the original PNG. The launch
took 2.02 seconds.
Maximum resident size was 2,122,874,880 bytes and peak process footprint
was 3,346,991,648 bytes, measured separately by the host's `time -l`.
With MLX-VLM 0.8.5, the version used when MiniCPM updates Processor's
shared runtime, all eight inputs gave the same normalized similarity,
character counts, token counts and stop reasons. The four target pages
took 7.13–9.00 seconds each. Load took 3.05 seconds and peak process
footprint was 3,256,584,616 bytes.

The full-page adapter sends the original page after the app's resize.
The upstream model was trained for text blocks and especially dense or
mixed-layout pages may need a different reader. The Mac sample leaves
other scripts, damaged pages and handwriting unverified.

## Download and use

The app verifies eleven runtime files from the pinned `merged` directory.
The hashes match the upstream `SHA256SUMS` at the same revision. The files total **1,930,277,314 bytes** (1.930277314 decimal GB). The shared runtime
uses separate space on the startup disk. The snapshot excludes upstream
Python files and loads with remote code disabled. The model is an Apache
2.0 derivative by Vortx AI Private Limited (emem.dev) of altslate Indic OCR
and PaddleOCR-VL.
[Pinned checkpoint](https://huggingface.co/ememdev/emem-indic-ocr-v1/tree/9d5592ce6e4abfd0537504f4caa942824fe08e3f/merged) · [License](https://huggingface.co/ememdev/emem-indic-ocr-v1/blob/9d5592ce6e4abfd0537504f4caa942824fe08e3f/LICENSE) · [Attribution notice](https://huggingface.co/ememdev/emem-indic-ocr-v1/blob/9d5592ce6e4abfd0537504f4caa942824fe08e3f/NOTICE)

Processor offers an explicit download on the measured 18 GiB Apple silicon
class in Setup or Settings. Use **Retry OCR** or select the reader for
printed pages in **Improve OCR** and review the reading before accepting it.

A scratch Processor install with the verified files staged took 22 seconds
on the same Mac. The cold application read took five seconds and the worker
peaked at 3.10 GiB. A one-page Process Files batch used the manual Retry OCR
selection and wrote searchable text. Improve OCR kept the original PDF bytes
through review, recorded the selected reader in the accepted replacement's
text-page header, and restored the original bytes. The upgraded-runtime
application proof also installed and used emem alongside MiniCPM, CHURRO-3B,
and the other managed readers. The standard two-image pipeline smoke and
the Improve OCR job contract passed.

## Measurement card

- **Truth.** The Kannada and Gurmukhi-script references are Wikisource
  transcriptions validated by two contributors. The mixed Tamil–English
  references include both validated and single-proofreader leaves. The
  owner did not adjudicate these public references. Synthetic references
  are the generated text and an empty string.
- **Selection.** The Colab results use all frozen leaves in the named
  strata. The Mac probe chose the first and middle leaves in manifest
  order before reading them. It includes two generated controls.
- **Comparison.** The frozen source image and text hashes match the
  saved Colab receipts. Native Mac MLX re-encodes the image for the
  local worker. The frozen main panels have no matching Kannada or
  Gurmukhi-script material. They were used separately for MiniCPM
  and Kraken.
- **Noise.** Forty pages per target stratum on Colab, two on Mac.
  The parent comparisons used 10,000 paired bootstrap samples of
  pages within each book (seed 52). The six deployment checks describe observed agreement
  within 0.42 points, without establishing statistical equivalence.
- **Scope.** Two target books and one wrong-domain vocabulary.
  Exact training exposure and transfer to other editions, handwriting,
  newspapers and heavily damaged text remain unverified. No API fees.
